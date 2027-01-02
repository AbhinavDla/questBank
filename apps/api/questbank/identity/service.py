from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from questbank.errors import NotAuthenticated
from questbank.identity.domain import PRACTICE_DAYS, Session, User
from questbank.identity.errors import BadCredentials, EmailTaken, WrongPassword
from questbank.identity.login_limiter import LoginLimiter
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.security import (
    hash_password,
    hash_token,
    new_session_token,
    verify_password,
)
from questbank.quests.domain import local_day


def utc_now() -> datetime:
    return datetime.now(UTC)


class IdentityService:
    def __init__(
        self,
        db: DbSession,
        users: UserRepository,
        sessions: SessionRepository,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self._db = db
        self._users = users
        self._sessions = sessions
        self._now = now
        self._limiter = LoginLimiter(db, now)

    def register(
        self,
        email: str,
        password: str,
        display_name: str,
        timezone: str,
        units: str = "kg",
    ) -> tuple[User, str]:
        user = self.add_user(
            email, hash_password(password), display_name, timezone, units
        )
        return user, self.start_session(user)

    def add_user(
        self,
        email: str,
        password_hash: str | None,
        display_name: str,
        timezone: str,
        units: str = "kg",
    ) -> User:
        """No commit here: the account and its first login are saved together."""
        if self._users.get_by_email(email) is not None:
            raise EmailTaken()
        user = User(
            email=email,
            password_hash=password_hash,
            display_name=display_name,
            timezone=timezone,
            units=units,
            practice_week_ends_on=local_day(self._now(), timezone)
            + timedelta(days=PRACTICE_DAYS - 1),
        )
        try:
            self._users.add(user)
        except IntegrityError:  # two sign-ups for one email at the same moment
            self._db.rollback()
            raise EmailTaken() from None
        return user

    def login(self, email: str, password: str) -> tuple[User, str]:
        self._limiter.check(email)
        user = self._users.get_by_email(email)
        # Always run the slow hash check, even for an unknown email (timing).
        if not verify_password(password, user.password_hash if user else None):
            self._limiter.record_failure(email)
            raise BadCredentials()
        assert user is not None
        self._limiter.clear(email)
        return user, self.start_session(user)

    def confirm_password(self, user: User, password: str) -> None:
        """Once more, before something that can't be undone. Guesses count."""
        self._limiter.check(user.email)
        if not verify_password(password, user.password_hash):
            self._limiter.record_failure(user.email)
            raise WrongPassword()

    def change_password(
        self, user: User, current: str, new: str, token: str | None
    ) -> None:
        """Every other device has to log in again. This one stays."""
        self.confirm_password(user, current)
        self._users.set_password(user.id, hash_password(new))
        self._sessions.delete_all(
            user.id, except_hash=hash_token(token) if token else None
        )
        self._db.commit()

    def authenticate(self, token: str | None) -> User:
        """The user behind a session cookie, or NotAuthenticated (401)."""
        if not token:
            raise NotAuthenticated()
        user_session = self._sessions.get_by_token_hash(hash_token(token))
        now = self._now()
        if user_session is None or user_session.is_expired(now):
            raise NotAuthenticated()
        user = self._users.get(user_session.user_id)
        if user is None:
            raise NotAuthenticated()
        user_session.slide(now)
        self._sessions.save_expiry(user_session)
        self._db.commit()
        return user

    def logout(self, token: str | None) -> None:
        if not token:
            raise NotAuthenticated()
        user_session = self._sessions.get_by_token_hash(hash_token(token))
        if user_session is None:
            raise NotAuthenticated()
        self._sessions.delete(user_session.id)
        self._db.commit()

    def update_profile(self, user: User, changes: dict[str, Any]) -> User:
        """`changes` holds only fields that ProfilePatch lists, already checked."""
        updated = replace(user, **changes)
        self._users.update_profile(updated)
        self._db.commit()
        return updated

    def end_practice_week(self, user: User) -> User:
        return self.update_profile(user, {"practice_week_ends_on": None})

    def start_session(self, user: User) -> str:
        """Commits, together with whatever came before it."""
        token = new_session_token()
        self._sessions.add(Session.start(user.id, hash_token(token), self._now()))
        self._db.commit()
        return token
