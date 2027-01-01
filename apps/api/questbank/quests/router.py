from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.identity.dependencies import CurrentUser
from questbank.identity.service import utc_now
from questbank.quests.repository import QuestRepository
from questbank.quests.schemas import (
    GuessOut,
    NoteIn,
    OccurrenceOut,
    ProgressOut,
    QuestIn,
    QuestOut,
    QuestPatch,
    TodayOut,
)
from questbank.quests.service import QuestService
from questbank.quests.task_types import detect_task_type

router = APIRouter(tags=["quests"])


def get_quest_service(db: Annotated[Session, Depends(get_session)]) -> QuestService:
    return QuestService(db, QuestRepository(db), utc_now)


Service = Annotated[QuestService, Depends(get_quest_service)]


@router.post("/quests", status_code=status.HTTP_201_CREATED)
def create_quest(body: QuestIn, user: CurrentUser, service: Service) -> QuestOut:
    return QuestOut.model_validate(service.create(user, **dict(body)))


@router.get("/quests")
def list_quests(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_session)],
    include_archived: bool = False,
) -> list[QuestOut]:
    rows = QuestRepository(db).list_for(user.id, include_archived)
    return [QuestOut.model_validate(row) for row in rows]


@router.get("/task-types/detect")
def detect(
    user: CurrentUser, title: Annotated[str, Query(min_length=1, max_length=80)]
) -> GuessOut:
    return GuessOut.model_validate(detect_task_type(title))


@router.get("/quests/{quest_id}")
def get_quest(quest_id: UUID, user: CurrentUser, service: Service) -> QuestOut:
    return QuestOut.model_validate(service.get(user, quest_id))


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
    return TodayOut(
        local_date=day,
        progress=ProgressOut.build([row.status for row in rows]),
        occurrences=[OccurrenceOut.build(row) for row in rows],
    )


@router.get("/occurrences/{occurrence_id}")
def get_occurrence(
    occurrence_id: UUID, user: CurrentUser, service: Service
) -> OccurrenceOut:
    return OccurrenceOut.build(service.occurrence(user, occurrence_id))


@router.patch("/occurrences/{occurrence_id}")
def set_note(
    occurrence_id: UUID, body: NoteIn, user: CurrentUser, service: Service
) -> OccurrenceOut:
    row = service.set_note(user, occurrence_id, body.focus_note)
    return OccurrenceOut.build(row)
