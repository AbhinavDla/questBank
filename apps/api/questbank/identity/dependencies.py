# questbank/identity/dependencies.py
from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.identity.domain import User
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.service import IdentityService

SESSION_COOKIE = "session"


def get_identity_service(
    db: Annotated[Session, Depends(get_session)],
) -> IdentityService:
    return IdentityService(db, UserRepository(db), SessionRepository(db))


def current_user(
    service: Annotated[IdentityService, Depends(get_identity_service)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    return service.authenticate(token)


CurrentUser = Annotated[User, Depends(current_user)]
Service = Annotated[IdentityService, Depends(get_identity_service)]
