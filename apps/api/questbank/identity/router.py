# questbank/identity/router.py
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.orm import Session

from questbank.cache import get_redis
from questbank.db import get_session
from questbank.errors import AppError, Conflict
from questbank.identity.dependencies import (
    SESSION_COOKIE,
    CurrentUser,
    Service,
)
from questbank.identity.domain import SESSION_LIFETIME, User
from questbank.identity.links import AccountLinks
from questbank.identity.schemas import (
    ForgotIn,
    LoginIn,
    NewEmailIn,
    NewPasswordIn,
    ProfilePatch,
    RegisterIn,
    ResetIn,
    TokenIn,
    UserOut,
)
from questbank.identity.service import utc_now
from questbank.ledger.service import has_active_pledge
from questbank.rate_limit import RateLimiter
from questbank.settings import get_settings
from questbank.verification.leetcode import (
    LeetCodeClient,
    LeetCodeUnavailable,
    get_leetcode,
)

router = APIRouter(tags=["auth"])


class NoSuchLeetCodeUser(AppError):
    status_code = 422
    code = "no_such_leetcode_user"
    message = "We couldn't find that LeetCode user"


class ActivePledge(Conflict):
    code = "active_pledge"
    message = "Finish or unlock your active pledge first"


def set_session_cookie(response: Response, token: str) -> None:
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
        body.email, body.password, body.display_name, body.timezone, body.units
    )
    set_session_cookie(response, token)
    return _out(user)


@router.post("/auth/login")
def login(body: LoginIn, response: Response, service: Service) -> UserOut:
    user, token = service.login(body.email, body.password)
    set_session_cookie(response, token)
    return _out(user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    service: Service,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> None:
    service.logout(token)
    response.delete_cookie(SESSION_COOKIE, path="/")


@lru_cache
def email_limit() -> RateLimiter:
    """Three an hour per address, or we could be used to flood an inbox."""
    return RateLimiter(get_redis(), "emails", limit=3, window_seconds=3600)


EmailLimit = Annotated[RateLimiter, Depends(email_limit)]


def get_links(db: Annotated[Session, Depends(get_session)]) -> AccountLinks:
    return AccountLinks(db, utc_now)


Links = Annotated[AccountLinks, Depends(get_links)]


@router.post("/auth/password-reset", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(body: ForgotIn, links: Links, limit: EmailLimit) -> None:
    """Always 202. It must not say whether the email has an account."""
    limit.enforce(body.email.lower())
    links.ask_for_reset(body.email)


@router.post("/auth/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(body: ResetIn, links: Links) -> None:
    links.reset_password(body.token, body.password)


@router.post("/auth/email/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_email(body: TokenIn, links: Links) -> None:
    """The link is the proof, so it also works on a phone that isn't logged in."""
    links.change_email(body.token)


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: NewPasswordIn,
    user: CurrentUser,
    service: Service,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> None:
    service.change_password(user, body.current_password, body.new_password, token)


@router.post("/me/email", status_code=status.HTTP_202_ACCEPTED)
def change_email(
    body: NewEmailIn,
    user: CurrentUser,
    service: Service,
    links: Links,
    limit: EmailLimit,
) -> None:
    """Nothing changes until the link in the new inbox is opened."""
    service.confirm_password(user, body.password)
    limit.enforce(body.new_email.lower())
    links.ask_for_new_email(user, body.new_email)


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return _out(user)


@router.patch("/me")
def update_me(
    body: ProfilePatch,
    user: CurrentUser,
    service: Service,
    db: Annotated[Session, Depends(get_session)],
    leetcode: Annotated[LeetCodeClient, Depends(get_leetcode)],
) -> UserOut:
    changes = body.model_dump(exclude_none=True)
    name = changes.get("leetcode_username")
    if name and name != user.leetcode_username:
        _check_leetcode(leetcode, name)
    softer = body.money_stake_enabled is False or (
        body.hardcore_mode is False and user.hardcore_mode
    )
    if softer and has_active_pledge(db, user.id):
        raise ActivePledge()
    return _out(service.update_profile(user, changes))


def _check_leetcode(client: LeetCodeClient, name: str) -> None:
    """A typo would only show up tomorrow, as a missed day."""
    try:
        if not client.exists(name):
            raise NoSuchLeetCodeUser()
    except LeetCodeUnavailable:
        pass  # their outage is no reason to refuse a name


@router.post("/me/practice-week/end")
def end_practice_week(user: CurrentUser, service: Service) -> UserOut:
    return _out(service.end_practice_week(user))
