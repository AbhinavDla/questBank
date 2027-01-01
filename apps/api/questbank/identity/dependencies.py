# questbank/identity/dependencies.py
from functools import lru_cache
from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from questbank.cache import get_redis
from questbank.db import get_session
from questbank.identity.domain import User
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.service import IdentityService
from questbank.rate_limit import RateLimiter

SESSION_COOKIE = "session"


def get_identity_service(
    db: Annotated[Session, Depends(get_session)],
) -> IdentityService:
    return IdentityService(db, UserRepository(db), SessionRepository(db))


@lru_cache
def request_limit() -> RateLimiter:
    """More than anyone needs, and far less than a runaway script sends."""
    return RateLimiter(get_redis(), "requests", limit=240, window_seconds=60)


def current_user(
    service: Annotated[IdentityService, Depends(get_identity_service)],
    limit: Annotated[RateLimiter, Depends(request_limit)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    user = service.authenticate(token)
    limit.enforce(str(user.id))
    return user


CurrentUser = Annotated[User, Depends(current_user)]
Service = Annotated[IdentityService, Depends(get_identity_service)]
