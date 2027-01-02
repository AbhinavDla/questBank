from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from questbank.helpers.internships.schemas import (
    ApplicationIn,
    ApplicationOut,
    ApplicationPatch,
    InternshipsView,
)
from questbank.helpers.internships.service import InternshipHelper
from questbank.identity.dependencies import CurrentUser
from questbank.identity.service import utc_now
from questbank.quests.router import CheckIn, Db, Service

router = APIRouter(tags=["internships"])


def get_internships(db: Db, check_in: CheckIn) -> InternshipHelper:
    return InternshipHelper(db, check_in, utc_now)


Internships = Annotated[InternshipHelper, Depends(get_internships)]


@router.post(
    "/occurrences/{occurrence_id}/applications", status_code=status.HTTP_201_CREATED
)
def log_application(
    occurrence_id: UUID,
    body: ApplicationIn,
    user: CurrentUser,
    quests: Service,
    internships: Internships,
) -> InternshipsView:
    return internships.add(user, quests.occurrence(user, occurrence_id), body)


@router.get("/me/applications")
def applications(user: CurrentUser, internships: Internships) -> list[ApplicationOut]:
    return [ApplicationOut.model_validate(r) for r in internships.everything(user)]


@router.patch("/applications/{application_id}")
def change_application(
    application_id: UUID,
    body: ApplicationPatch,
    user: CurrentUser,
    internships: Internships,
) -> ApplicationOut:
    row = internships.change(user, application_id, body.model_dump(exclude_unset=True))
    return ApplicationOut.model_validate(row)


@router.delete("/applications/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    application_id: UUID, user: CurrentUser, internships: Internships
) -> None:
    internships.remove(user, application_id)
