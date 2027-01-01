"""The worker's side of a photo check: ask Claude, then decide and pay."""

import logging
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from questbank.ai import ClaudeUnavailable
from questbank.events import BusFactory
from questbank.identity.repository import UserRepository, lock_user
from questbank.jobs.queue import enqueue
from questbank.quests.check_in import CheckInService
from questbank.quests.task_types import VerificationMethod
from questbank.verification.domain import Status, VerificationResult, verifiers
from questbank.verification.models import (
    CalibrationRow,
    ChallengeRow,
    VerificationRow,
)
from questbank.verification.photo import PhotoVerifier
from questbank.verification.photo_service import to_challenge
from questbank.verification.storage import FileStorage

log = logging.getLogger("questbank.photos")
OPEN = (Status.CHECKING, Status.PENDING_REVIEW)
TRY_AGAIN = timedelta(minutes=5)
GIVE_UP = timedelta(hours=1)
KEEP_PHOTOS = timedelta(days=30)


def check_photo(
    sessions: sessionmaker[Session],
    storage: FileStorage,
    verifier: PhotoVerifier,
    build_bus: BusFactory,
    verification_id: UUID,
    now: datetime,
) -> None:
    with sessions() as db:  # read, and give the connection back: Claude is slow
        row = db.get(VerificationRow, verification_id)
        if row is None or row.status not in OPEN:
            return  # ran before, or the account is gone: nothing to do
        assert row.photo_key is not None
        challenge = to_challenge(db.get_one(ChallengeRow, row.challenge_id))
        calibration = (
            db.get_one(CalibrationRow, row.calibration_id)
            if row.calibration_id
            else None
        )
        sent_at, method = row.created_at, VerificationMethod(row.method)

    reference = storage.load(calibration.photo_key) if calibration else None
    photo = storage.load(row.photo_key)
    try:
        result = verifier.verify(reference, photo, challenge)
    except ClaudeUnavailable as error:
        log.warning("no verdict", exc_info=error)
        if now - sent_at < GIVE_UP:
            _wait(sessions, verification_id, now)
            return
        # Our outage is never the user's loss. Code and place were right.
        result = VerificationResult(
            Status.ACCEPTED, ("Nobody could look at the photo, so it counts",)
        )

    with sessions.begin() as db:
        lock_user(db, challenge.user_id)
        row = db.get(VerificationRow, verification_id, with_for_update=True)
        if row is None or row.status not in OPEN:
            return  # a second worker was faster
        row.status, row.reasons = result.status, list(result.reasons)
        row.can_appeal = result.status is Status.REJECTED
        if result.status is Status.ACCEPTED:
            user = UserRepository(db).get(challenge.user_id)
            assert user is not None
            # It counts for the moment it was sent, not for the moment we looked.
            CheckInService(db, verifiers, build_bus(db), lambda: sent_at).complete(
                user, row.occurrence_id, method
            )


def _wait(
    sessions: sessionmaker[Session], verification_id: UUID, now: datetime
) -> None:
    with sessions.begin() as db:
        row = db.get(VerificationRow, verification_id)
        if row is None:
            return
        row.status = Status.PENDING_REVIEW
        row.reasons = ["The photo check isn't answering. We'll keep trying"]
        payload = {"verification_id": str(verification_id)}
        enqueue(db, "check_photo", payload, run_at=now + TRY_AGAIN)


def delete_photos(storage: FileStorage, keys: list[str]) -> None:
    """Of an account that is gone. Twice is fine: a missing file is no error."""
    for key in keys:
        storage.delete(key)


def tidy_photos(
    sessions: sessionmaker[Session], storage: FileStorage, now: datetime
) -> None:
    """Delete old photos, and wake up checks whose job got lost."""
    with sessions.begin() as db:
        lost = db.scalars(
            select(VerificationRow.id).where(
                VerificationRow.status.in_(OPEN),
                VerificationRow.created_at < now - GIVE_UP - TRY_AGAIN,
            )
        ).all()
        for verification_id in lost:
            enqueue(db, "check_photo", {"verification_id": str(verification_id)})
        old = db.execute(
            select(VerificationRow.id, VerificationRow.photo_key).where(
                VerificationRow.photo_key.is_not(None),
                VerificationRow.created_at < now - KEEP_PHOTOS,
            )
        ).all()
    for verification_id, key in old:
        assert key is not None
        storage.delete(key)  # first the file: a row without one is easy to repair
        with sessions.begin() as db:
            db.execute(
                update(VerificationRow)
                .where(VerificationRow.id == verification_id)
                .values(photo_key=None)
            )
