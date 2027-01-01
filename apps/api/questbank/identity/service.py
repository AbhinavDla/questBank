from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from questbank.errors import NotAuthenticated
from questbank.identity.domain import Session, User
from questbank.identity.errors import BadCredentials, EmailTaken
from questbank.identity.login_limiter import LoginLimiter
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.security import (
    hash_password,
    hash_token,
    new_session_token,
    verify_password,
)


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
        self, email: str, password: str, display_name: str, timezone: str
    ) -> tuple[User, str]:
        if self._users.get_by_email(email) is not None:
            raise EmailTaken()
        user = User(
            email=email,
            password_hash=hash_password(password),
            display_name=display_name,
            timezone=timezone,
        )
        try:
            self._users.add(user)
        except IntegrityError:  # two sign-ups for one email at the same moment
            self._db.rollback()
            raise EmailTaken() from None
        token = self._start_session(user)
        self._db.commit()
        return user, token

    def login(self, email: str, password: str) -> tuple[User, str]:
        self._limiter.check(email)
        user = self._users.get_by_email(email)
        # Always run the slow hash check, even for an unknown email (timing).
        if not verify_password(password, user.password_hash if user else None):
            self._limiter.record_failure(email)
            raise BadCredentials()
        assert user is not None
        self._limiter.clear(email)
        token = self._start_session(user)
        self._db.commit()
        return user, token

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

    def update_profile(
        self, user: User, display_name: str | None, timezone: str | None
    ) -> User:
        if display_name is not None:
            user.display_name = display_name
        if timezone is not None:
            user.timezone = timezone
        self._users.update_profile(user)
        self._db.commit()
        return user

    def _start_session(self, user: User) -> str:
        token = new_session_token()
        self._sessions.add(Session.start(user.id, hash_token(token), self._now()))
        return token
