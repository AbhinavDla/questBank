from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.identity.dependencies import CurrentUser
from questbank.identity.domain import User
from questbank.identity.service import utc_now
from questbank.pagination import Page, Paging
from questbank.quests.check_in import CheckInService
from questbank.quests.domain import local_day
from questbank.quests.models import OccurrenceRow
from questbank.quests.repository import QuestRepository
from questbank.quests.schemas import (
    GuessOut,
    HonorIn,
    NoteIn,
    OccurrenceOut,
    OrderIn,
    ProgressOut,
    QuestDetailOut,
    QuestIn,
    QuestOut,
    QuestPatch,
    StatsOut,
    TimerOut,
    TodayOut,
)
from questbank.quests.service import QuestService
from questbank.quests.stats import Stats, days_without_log, history
from questbank.quests.task_types import detect_task_type
from questbank.verification.domain import verifiers
from questbank.wiring import build_bus

router = APIRouter(tags=["quests"])
Db = Annotated[Session, Depends(get_session)]


def _today(user: User) -> date:
    return local_day(utc_now(), user.timezone)


def get_quest_service(db: Annotated[Session, Depends(get_session)]) -> QuestService:
    return QuestService(db, QuestRepository(db), utc_now)


Service = Annotated[QuestService, Depends(get_quest_service)]


def get_check_in(db: Annotated[Session, Depends(get_session)]) -> CheckInService:
    return CheckInService(db, verifiers, build_bus(db), utc_now)


CheckIn = Annotated[CheckInService, Depends(get_check_in)]


def card(service: QuestService, row: OccurrenceRow) -> OccurrenceOut:
    return OccurrenceOut.build(*service.with_makeup(row))


@router.post("/quests", status_code=status.HTTP_201_CREATED)
def create_quest(body: QuestIn, user: CurrentUser, service: Service) -> QuestOut:
    return QuestOut.model_validate(service.create(user, **dict(body)))


@router.get("/quests")
def list_quests(
    user: CurrentUser,
    db: Db,
    query: Paging,
    include_archived: bool = False,
) -> Page[QuestOut]:
    rows = QuestRepository(db).page(user.id, include_archived, query)
    return Page[QuestOut].build(rows, query, QuestOut.model_validate)


@router.put("/quests/order", status_code=status.HTTP_204_NO_CONTENT)
def order_quests(body: OrderIn, user: CurrentUser, service: Service) -> None:
    """The whole list each time, so doing it twice changes nothing."""
    service.reorder(user, body.quest_ids)


@router.get("/task-types/detect")
def detect(
    user: CurrentUser, title: Annotated[str, Query(min_length=1, max_length=80)]
) -> GuessOut:
    return GuessOut.model_validate(detect_task_type(title))


@router.get("/quests/{quest_id}")
def get_quest(
    quest_id: UUID, user: CurrentUser, service: Service, db: Db
) -> QuestDetailOut:
    quest = QuestOut.model_validate(service.get(user, quest_id))
    days = history(db, user.id, date.min, _today(user), quest_id)
    stats = StatsOut.model_validate(Stats.of([d.status for d in days]))
    return QuestDetailOut(
        **quest.model_dump(),
        stats=stats,
        days_without_log=days_without_log(db, quest_id, _today(user)),
    )


@router.patch("/quests/{quest_id}")
def edit_quest(
    quest_id: UUID, body: QuestPatch, user: CurrentUser, service: Service
) -> QuestOut:
    changes = body.model_dump(exclude_none=True)
    return QuestOut.model_validate(service.edit(user, quest_id, changes))


@router.post("/quests/{quest_id}/archive")
def archive_quest(quest_id: UUID, user: CurrentUser, service: Service) -> QuestOut:
    return QuestOut.model_validate(service.archive(user, quest_id))


@router.get("/today")
def today(user: CurrentUser, service: Service) -> TodayOut:
    day, rows = service.today(user)
    cards = [OccurrenceOut.build(row, makeup) for row, makeup in rows]
    return TodayOut(
        local_date=day,
        progress=ProgressOut.build([card.status for card in cards]),
        occurrences=cards,
    )


@router.get("/occurrences/{occurrence_id}")
def get_occurrence(
    occurrence_id: UUID, user: CurrentUser, service: Service
) -> OccurrenceOut:
    return card(service, service.occurrence(user, occurrence_id))


@router.patch("/occurrences/{occurrence_id}")
def set_note(
    occurrence_id: UUID, body: NoteIn, user: CurrentUser, service: Service
) -> OccurrenceOut:
    return card(service, service.set_note(user, occurrence_id, body.focus_note))


@router.get("/makeups")
def makeups(user: CurrentUser, service: Service) -> list[OccurrenceOut]:
    """Everything still to make up today, merged or not."""
    _, rows = service.today(user)
    cards = [OccurrenceOut.build(row, makeup) for row, makeup in rows]
    return [c for c in cards if c.makeup and c.makeup.status == "pending"]


@router.post("/occurrences/{occurrence_id}/honor")
def honor(
    occurrence_id: UUID,
    body: HonorIn,
    user: CurrentUser,
    service: Service,
    check_in: CheckIn,
) -> OccurrenceOut:
    return card(service, check_in.honor(user, occurrence_id, body.sentence))


@router.post("/occurrences/{occurrence_id}/timer")
def keep_timing(occurrence_id: UUID, user: CurrentUser, check_in: CheckIn) -> TimerOut:
    """Starts the timer. Then every 15 seconds: "I'm still here"."""
    return TimerOut.build(check_in.keep_timing(user, occurrence_id), utc_now())


@router.post("/occurrences/{occurrence_id}/timer/finish")
def finish_timer(
    occurrence_id: UUID, user: CurrentUser, service: Service, check_in: CheckIn
) -> OccurrenceOut:
    return card(service, check_in.finish_timer(user, occurrence_id))
