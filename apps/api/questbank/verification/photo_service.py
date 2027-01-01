"""A photo check-in, step by step: calibrate, get a code, send the photo."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from questbank.errors import AppError, Conflict, NotFound
from questbank.identity.domain import User
from questbank.jobs.queue import enqueue
from questbank.ownership import owned_or_404
from questbank.quests.check_in import CheckInService, WrongMethod
from questbank.quests.models import QuestRow
from questbank.quests.task_types import VerificationMethod
from questbank.verification.domain import Status
from questbank.verification.models import (
    CalibrationRow,
    ChallengeRow,
    VerificationRow,
)
from questbank.verification.photo import (
    BadPhoto,
    Challenge,
    Place,
    clean_photo,
    storage_key,
    too_far,
)
from questbank.verification.storage import FileStorage


class NotCalibrated(Conflict):
    code = "not_calibrated"
    message = "First take a reference photo of your place"


class UnreadablePhoto(AppError):
    status_code = 422
    code = "bad_photo"


class CodeExpired(AppError):
    status_code = 410
    code = "code_expired"
    message = "Code expired. Get a new one"


class CodeWrong(AppError):
    status_code = 422
    code = "code_wrong"
    message = "That isn't the code we gave you"


PROBLEMS: dict[str, type[AppError]] = {
    "not_found": NotFound,
    "code_used": CodeExpired,
    "code_expired": CodeExpired,
    "code_wrong": CodeWrong,
}


class PhotoService:
    def __init__(
        self,
        db: Session,
        storage: FileStorage,
        check_in: CheckInService,
        now: Callable[[], datetime],
        ask_claude: bool,
    ) -> None:
        self._db = db
        self._storage = storage
        self._check_in = check_in
        self._now = now
        self._ask_claude = ask_claude

    def calibrate(
        self, user: User, quest_id: UUID, raw: bytes, place: Place
    ) -> CalibrationRow:
        quest = owned_or_404(self._db.get(QuestRow, quest_id), user.id)
        if quest.verification_method != VerificationMethod.PHOTO:
            raise WrongMethod()
        row = CalibrationRow(
            id=uuid4(),
            quest_id=quest.id,
            photo_key=self._save(user, raw),
            latitude=place.latitude,
            longitude=place.longitude,
        )
        self._db.add(row)
        self._db.commit()
        return row

    def calibration(self, user: User, quest_id: UUID) -> CalibrationRow | None:
        owned_or_404(self._db.get(QuestRow, quest_id), user.id)
        return self._db.scalar(
            select(CalibrationRow)
            .where(CalibrationRow.quest_id == quest_id)
            .order_by(CalibrationRow.created_at.desc())
            .limit(1)
        )

    def challenge(self, user: User, occurrence_id: UUID) -> ChallengeRow:
        occurrence = self._check_in.ensure_open(
            user, occurrence_id, VerificationMethod.PHOTO
        )
        if self.calibration(user, occurrence.quest_id) is None:
            raise NotCalibrated()
        issued = Challenge.issue(user.id, occurrence_id, self._now())
        row = ChallengeRow(
            id=uuid4(),
            user_id=issued.user_id,
            occurrence_id=issued.occurrence_id,
            code=issued.code,
            instruction=issued.instruction,
            expires_at=issued.expires_at,
        )
        self._db.add(row)
        self._db.commit()
        return row

    def submit(
        self, user: User, challenge_id: UUID, code: str, raw: bytes, place: Place
    ) -> VerificationRow:
        """Cheap checks first. Claude looks at the picture later, in the worker."""
        challenge = self._use_code(user, challenge_id, code)
        occurrence = self._check_in.ensure_open(
            user, challenge.occurrence_id, VerificationMethod.PHOTO
        )
        calibration = self.calibration(user, occurrence.quest_id)
        if calibration is None:
            raise NotCalibrated()
        photo_key = self._save(user, raw)
        far = too_far(Place(calibration.latitude, calibration.longitude), place)
        row = VerificationRow(
            id=uuid4(),
            occurrence_id=occurrence.id,
            method=VerificationMethod.PHOTO,
            status=Status.REJECTED if far else Status.CHECKING,
            reasons=[far] if far else [],
            photo_key=photo_key,
            challenge_id=challenge.id,
            calibration_id=calibration.id,
        )
        self._db.add(row)
        if not far and self._ask_claude:
            enqueue(self._db, "check_photo", {"verification_id": str(row.id)})
        elif not far:
            row.status = Status.ACCEPTED
            self._check_in.complete(user, occurrence.id, VerificationMethod.PHOTO)
        self._db.commit()  # the photo's row and its job: both, or neither
        return row

    def _use_code(self, user: User, challenge_id: UUID, code: str) -> ChallengeRow:
        row = self._db.get(ChallengeRow, challenge_id)
        if row is None:
            raise NotFound()
        now = self._now()
        if problem := to_challenge(row).problem(user.id, row.occurrence_id, code, now):
            raise PROBLEMS[problem]()
        # Two requests with one code: the database lets only one of them through.
        used = self._db.execute(
            update(ChallengeRow)
            .where(ChallengeRow.id == row.id, ChallengeRow.used_at.is_(None))
            .values(used_at=now)
            .returning(ChallengeRow.id)
        ).first()
        if used is None:
            raise CodeExpired()
        return row

    def _save(self, user: User, raw: bytes) -> str:
        try:
            photo = clean_photo(raw)
        except BadPhoto as error:
            raise UnreadablePhoto(str(error)) from error
        key = storage_key(user.id)
        self._storage.save(key, photo)
        return key


def to_challenge(row: ChallengeRow) -> Challenge:
    return Challenge(
        user_id=row.user_id,
        occurrence_id=row.occurrence_id,
        expires_at=row.expires_at,
        code=row.code,
        instruction=row.instruction,
        used_at=row.used_at,
    )
