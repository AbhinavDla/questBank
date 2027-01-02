"""Who logs in when Google says "this is Maya", and whose calendar we may read."""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from questbank.calendars.events import CalendarEvent
from questbank.errors import Conflict
from questbank.google.client import Google, GoogleSaidNo, GoogleUser
from questbank.google.models import GoogleAccountRow
from questbank.google.token_box import lock, unlock
from questbank.identity.domain import User
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.service import IdentityService
from questbank.jobs.queue import enqueue


class UsePassword(Conflict):
    code = "google_use_password"
    message = "This email already has an account. Log in with your password"


class GoogleTaken(Conflict):
    code = "google_taken"
    message = "That Google account belongs to another QuestBank user"


class GoogleService:
    def __init__(
        self, db: Session, identity: IdentityService, now: Callable[[], datetime]
    ) -> None:
        self._db = db
        self._identity = identity
        self._users = UserRepository(db)
        self._now = now

    def log_in(
        self, google: GoogleUser, timezone: str, units: str
    ) -> tuple[User, str, bool]:
        """The user, a session token, and whether the account is new."""
        known = self._db.scalar(
            select(GoogleAccountRow).where(GoogleAccountRow.subject == google.subject)
        )
        if known:
            user = self._users.get(known.user_id)
            assert user is not None
            return user, self._identity.start_session(user), False

        user = self._users.get_by_email(google.email)
        is_new = user is None
        if user is None:
            user = self._identity.add_user(
                google.email, None, google.name, timezone, units
            )
        elif not google.owns_email or self._row(user):
            # Google checked this address once. Somebody else may read it today.
            raise UsePassword()
        elif user.email_verified_at is None:
            # Whoever made this account never showed that the inbox is theirs, and
            # now its owner is here. So the old password and logins stop working.
            self._users.set_password(user.id, None)
            SessionRepository(self._db).delete_all(user.id)
        if google.owns_email:
            self._users.set_email(user.id, user.email, self._now())
        self._db.add(
            GoogleAccountRow(
                user_id=user.id, subject=google.subject, email=google.email
            )
        )
        return user, self._identity.start_session(user), is_new

    def connect_calendar(
        self, user: User, google: GoogleUser, refresh_token: str
    ) -> None:
        row = self._row(user) or GoogleAccountRow(user_id=user.id)
        row.subject, row.email = google.subject, google.email
        row.calendar_token = lock(refresh_token)
        self._db.add(row)
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise GoogleTaken() from None

    def connection(self, user: User) -> GoogleAccountRow | None:
        return self._row(user)

    def disconnect_calendar(self, user: User) -> None:
        """Ours is gone now. Telling Google can wait for the worker."""
        row = self._row(user)
        if row and row.calendar_token:
            enqueue(self._db, "revoke_google", {"locked": row.calendar_token})
            row.calendar_token = None
        self._db.commit()

    def events(
        self, user: User, google: Google, start: datetime, end: datetime
    ) -> list[CalendarEvent]:
        row = self._row(user)
        if row is None or row.calendar_token is None:
            raise GoogleSaidNo()
        token = unlock(row.calendar_token)
        self._db.commit()  # gives the connection back before the slow part
        return google.events(google.refresh(token), user.timezone, start, end)

    def _row(self, user: User) -> GoogleAccountRow | None:
        return self._db.get(GoogleAccountRow, user.id)


def revoke_google(google: Google, locked: str) -> None:
    google.revoke(unlock(locked))
