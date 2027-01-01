from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from questbank.identity.dependencies import SESSION_COOKIE, CurrentUser, Service
from questbank.identity.service import utc_now
from questbank.privacy.service import PrivacyService
from questbank.quests.router import Db
from questbank.social.router import Groups

router = APIRouter(tags=["privacy"])


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=128)


def get_privacy(db: Db, groups: Groups) -> PrivacyService:
    return PrivacyService(db, groups, utc_now)


Privacy = Annotated[PrivacyService, Depends(get_privacy)]


@router.get("/me/export")
def export_my_data(user: CurrentUser, privacy: Privacy) -> JSONResponse:
    return JSONResponse(
        jsonable_encoder(privacy.export(user.id)),
        headers={"Content-Disposition": 'attachment; filename="questbank-export.json"'},
    )


@router.post("/me/delete", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(
    body: DeleteAccountIn,
    user: CurrentUser,
    identity: Service,
    privacy: Privacy,
    response: Response,
) -> None:
    """A POST, because it needs the password: an unlocked phone isn't enough."""
    identity.confirm_password(user, body.password)
    privacy.erase(user)
    response.delete_cookie(SESSION_COOKIE, path="/")
