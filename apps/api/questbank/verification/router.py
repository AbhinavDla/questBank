from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.cache import get_redis
from questbank.db import get_session
from questbank.errors import NotFound
from questbank.identity.dependencies import CurrentUser
from questbank.identity.domain import User
from questbank.identity.service import utc_now
from questbank.ownership import owned_or_404
from questbank.quests.models import OccurrenceRow
from questbank.quests.router import CheckIn, Service, card
from questbank.quests.schemas import OccurrenceOut, TimerOut
from questbank.rate_limit import RateLimiter
from questbank.settings import get_settings
from questbank.verification.appeals import appeal
from questbank.verification.leetcode import LeetCodeClient, get_leetcode
from questbank.verification.leetcode_check import verify_now
from questbank.verification.models import VerificationRow
from questbank.verification.photo import MAX_BYTES, Place
from questbank.verification.photo_service import PhotoService, save_photo
from questbank.verification.schemas import (
    AppealOut,
    CalibrationOut,
    ChallengeIn,
    ChallengeOut,
    VerificationOut,
)
from questbank.verification.storage import LocalDiskStorage, Storage
from questbank.wiring import build_bus

router = APIRouter(tags=["verification"])
Db = Annotated[Session, Depends(get_session)]


def ask_claude() -> bool:
    return get_settings().ai_enabled


def get_photo_service(
    db: Db,
    storage: Storage,
    check_in: CheckIn,
    ai: Annotated[bool, Depends(ask_claude)],
) -> PhotoService:
    return PhotoService(db, storage, check_in, utc_now, ai)


Photos = Annotated[PhotoService, Depends(get_photo_service)]
Accuracy = Annotated[float, Form(ge=0)]


def place(
    latitude: Annotated[float, Form(ge=-90, le=90)],
    longitude: Annotated[float, Form(ge=-180, le=180)],
    accuracy: Accuracy = 0,
) -> Place:
    return Place(latitude, longitude, accuracy)


def photo_bytes(photo: Annotated[UploadFile, File()]) -> bytes:
    """One byte more than allowed is enough to know that it's too much."""
    return photo.file.read(MAX_BYTES + 1)


def maybe_place(
    latitude: Annotated[float | None, Form(ge=-90, le=90)] = None,
    longitude: Annotated[float | None, Form(ge=-180, le=180)] = None,
    accuracy: Accuracy = 0,
) -> Place | None:
    """A meal photo has no place, and then we don't ask for one."""
    if latitude is None or longitude is None:
        return None
    return Place(latitude, longitude, accuracy)


Here = Annotated[Place, Depends(place)]
MaybeHere = Annotated[Place | None, Depends(maybe_place)]
Photo = Annotated[bytes, Depends(photo_bytes)]


@router.get("/quests/{quest_id}/calibration")
def get_calibration(
    quest_id: UUID, user: CurrentUser, photos: Photos
) -> CalibrationOut:
    return _calibration(photos, user, quest_id)


@router.post("/quests/{quest_id}/calibration", status_code=status.HTTP_201_CREATED)
def calibrate(
    quest_id: UUID, user: CurrentUser, photos: Photos, photo: Photo, here: Here
) -> CalibrationOut:
    photos.calibrate(user, quest_id, photo, here)
    return _calibration(photos, user, quest_id)


def _calibration(photos: PhotoService, user: User, quest_id: UUID) -> CalibrationOut:
    now, later = (
        photos.calibration(user, quest_id),
        photos.next_calibration(user, quest_id),
    )
    return CalibrationOut(
        calibrated_at=now.created_at if now else None,
        next_from=later.active_from if later else None,
    )


@router.post("/verifications/challenges", status_code=status.HTTP_201_CREATED)
def get_code(body: ChallengeIn, user: CurrentUser, photos: Photos) -> ChallengeOut:
    row = photos.challenge(user, body.occurrence_id)
    left = row.expires_at - utc_now()
    return ChallengeOut(
        id=row.id,
        code=row.code,
        instruction=row.instruction,
        expires_in_seconds=int(left.total_seconds()),
    )


@lru_cache
def photo_limit() -> RateLimiter:
    """Checking a photo will cost money, so a person gets five an hour."""
    return RateLimiter(get_redis(), "photos", limit=5, window_seconds=3600)


@router.post("/verifications", status_code=status.HTTP_202_ACCEPTED)
def send_photo(
    user: CurrentUser,
    limit: Annotated[RateLimiter, Depends(photo_limit)],
    photos: Photos,
    challenge_id: Annotated[UUID, Form()],
    code: Annotated[str, Form(max_length=10)],
    photo: Photo,
    here: MaybeHere,
) -> VerificationOut:
    """202: the answer may come later. Ask GET /verifications/{id} for it."""
    limit.enforce(str(user.id))
    return _out(photos.submit(user, challenge_id, code, photo, here))


@router.get("/occurrences/{occurrence_id}/verifications")
def attempts(occurrence_id: UUID, user: CurrentUser, db: Db) -> list[VerificationOut]:
    """Every attempt and its reasons, newest first."""
    occurrence = db.get(OccurrenceRow, occurrence_id)
    owned_or_404(occurrence.quest if occurrence else None, user.id)
    rows = db.scalars(
        select(VerificationRow)
        .where(VerificationRow.occurrence_id == occurrence_id)
        .order_by(VerificationRow.created_at.desc())
    )
    return [_out(row) for row in rows]


@router.get("/verifications/{verification_id}")
def get_verification(
    verification_id: UUID, user: CurrentUser, db: Db
) -> VerificationOut:
    return _out(_mine(db, user, verification_id))


@router.get("/verifications/{verification_id}/photo", status_code=307)
def see_photo(
    verification_id: UUID, user: CurrentUser, db: Db, storage: Storage
) -> RedirectResponse:
    """To a link that works for five minutes."""
    row = _mine(db, user, verification_id)
    if row.photo_key is None:
        raise NotFound()
    return RedirectResponse(storage.link(row.photo_key))


@router.get("/dev/photos/{key:path}", include_in_schema=False)
def photo_from_disk(key: str, user: CurrentUser, storage: Storage) -> Response:
    """Stands in for S3 on a laptop. With a bucket, this is always a 404."""
    if not isinstance(storage, LocalDiskStorage) or f"/{user.id}/" not in f"/{key}":
        raise NotFound()
    return Response(storage.load(key), media_type="image/jpeg")


def _mine(db: Session, user: User, verification_id: UUID) -> VerificationRow:
    row = db.get(VerificationRow, verification_id)
    occurrence = db.get(OccurrenceRow, row.occurrence_id) if row else None
    owned_or_404(occurrence.quest if occurrence else None, user.id)
    assert row is not None
    return row


def _out(row: VerificationRow) -> VerificationOut:
    return VerificationOut(
        id=row.id,
        method=row.method,
        status=row.status,
        reasons=row.reasons,
        created_at=row.created_at,
        has_photo=row.photo_key is not None,
        can_appeal=row.can_appeal,
    )


@router.post("/occurrences/{occurrence_id}/timer/photo")
def answer_photo(
    occurrence_id: UUID,
    user: CurrentUser,
    check_in: CheckIn,
    storage: Storage,
    photo: Photo,
) -> TimerOut:
    timing = check_in.answer_photo(
        user, occurrence_id, lambda: save_photo(storage, "checks", user.id, photo)
    )
    return TimerOut.build(timing, utc_now())


@router.post("/verifications/{verification_id}/appeal")
def appeal_verification(verification_id: UUID, user: CurrentUser, db: Db) -> AppealOut:
    return AppealOut(
        left_this_month=appeal(db, user, verification_id, build_bus, utc_now)
    )


@router.post("/occurrences/{occurrence_id}/leetcode")
def check_leetcode(
    occurrence_id: UUID,
    user: CurrentUser,
    check_in: CheckIn,
    service: Service,
    client: Annotated[LeetCodeClient, Depends(get_leetcode)],
) -> OccurrenceOut:
    return card(service, verify_now(user, occurrence_id, client, check_in, utc_now))
