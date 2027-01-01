# questbank/identity/router.py
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.errors import Conflict
from questbank.identity.dependencies import (
    SESSION_COOKIE,
    CurrentUser,
    Service,
)
from questbank.identity.domain import SESSION_LIFETIME, User
from questbank.identity.schemas import LoginIn, ProfilePatch, RegisterIn, UserOut
from questbank.ledger.service import has_active_pledge
from questbank.settings import get_settings

router = APIRouter(tags=["auth"])


class ActivePledge(Conflict):
    code = "active_pledge"
    message = "Finish or unlock your active pledge first"


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,  # JavaScript can't read it, so XSS can't steal it
        secure=get_settings().session_cookie_secure,  # only sent over HTTPS
        samesite="lax",  # not sent on cross-site POSTs (CSRF)
        path="/",
    )


def _out(user: User) -> UserOut:
    return UserOut.model_validate(user, from_attributes=True)


@router.post("/auth/signup", status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, response: Response, service: Service) -> UserOut:
    user, token = service.register(
        body.email, body.password, body.display_name, body.timezone
    )
    _set_session_cookie(response, token)
    return _out(user)


@router.post("/auth/login")
def login(body: LoginIn, response: Response, service: Service) -> UserOut:
    user, token = service.login(body.email, body.password)
    _set_session_cookie(response, token)
    return _out(user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    service: Service,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> None:
    service.logout(token)
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return _out(user)


@router.patch("/me")
def update_me(
    body: ProfilePatch,
    user: CurrentUser,
    service: Service,
    db: Annotated[Session, Depends(get_session)],
) -> UserOut:
    changes = body.model_dump(exclude_none=True)
    softer = body.money_stake_enabled is False or (
        body.hardcore_mode is False and user.hardcore_mode
    )
    if softer and has_active_pledge(db, user.id):
        raise ActivePledge()
    return _out(service.update_profile(user, changes))


@router.post("/me/practice-week/end")
def end_practice_week(user: CurrentUser, service: Service) -> UserOut:
    return _out(service.end_practice_week(user))
