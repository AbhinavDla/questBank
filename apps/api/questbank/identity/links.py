"""Links that we email: a forgotten password, and a new address.

The link is as good as a password, so we treat it like one: only a hash is stored,
it lasts 30 minutes, and it works once.
"""

from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from questbank.identity.domain import User
from questbank.identity.errors import EmailTaken, LinkExpired
from questbank.identity.login_limiter import LoginLimiter
from questbank.identity.models import AccountTokenRow
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.security import hash_password, hash_token, new_session_token
from questbank.jobs.queue import enqueue
from questbank.mail import Email, Mailer

LIFETIME = timedelta(minutes=30)
RESET, CHANGE = "reset_password", "change_email"


class AccountLinks:
    """The API's side. Nothing here sends an email: that's the worker's job."""

    def __init__(self, db: Session, now: Callable[[], datetime]) -> None:
        self._db = db
        self._users = UserRepository(db)
        self._sessions = SessionRepository(db)
        self._now = now

    def ask_for_reset(self, email: str) -> None:
        """The same work for a known and an unknown email, so time tells nothing."""
        user = self._users.get_by_email(email)
        user_id = str(user.id) if user else None
        enqueue(self._db, "email_reset_link", {"user_id": user_id})
        self._db.commit()

    def reset_password(self, token: str, password: str) -> None:
        link = self._use(RESET, token)
        user = self._users.get(link.user_id)
        assert user is not None
        self._users.set_password(user.id, hash_password(password))
        # Whoever opened the link reads this inbox
        self._users.set_email(user.id, user.email, self._now())
        self._sessions.delete_all(user.id)  # a thief is logged out too
        LoginLimiter(self._db, self._now).clear(user.email)
        self._db.commit()

    def ask_for_new_email(self, user: User, new_email: str) -> None:
        payload = {"user_id": str(user.id), "new_email": new_email.strip().lower()}
        enqueue(self._db, "email_change_link", payload)
        self._db.commit()

    def change_email(self, token: str) -> None:
        link = self._use(CHANGE, token)
        assert link.new_email is not None
        user = self._users.get(link.user_id)
        assert user is not None
        try:
            self._users.set_email(user.id, link.new_email, self._now())
        except IntegrityError:  # somebody took it in the last half hour
            self._db.rollback()
            raise EmailTaken() from None
        # The old inbox should hear about it, in case it wasn't you
        enqueue(self._db, "email_changed", {"old_email": user.email})
        self._db.commit()

    def _use(self, kind: str, token: str) -> AccountTokenRow:
        """Find it and delete it in one step, so two clicks can't both win."""
        link = self._db.scalars(
            delete(AccountTokenRow)
            .where(
                AccountTokenRow.token_hash == hash_token(token),
                AccountTokenRow.kind == kind,
            )
            .returning(AccountTokenRow)
        ).one_or_none()
        if link is None or link.expires_at <= self._now():
            self._db.commit()
            raise LinkExpired()
        return link


# --- The worker's side ------------------------------------------------------


def email_reset_link(
    db: Session, mailer: Mailer, web_url: str, user_id: str | None, now: datetime
) -> None:
    """Made here and not in the API, so the link is never in the job table."""
    user = UserRepository(db).get(UUID(user_id)) if user_id else None
    if user is None:
        return
    link = _new_link(db, web_url, user.id, RESET, now)
    mailer.send(
        Email(
            user.email,
            "Set a new QuestBank password",
            f"Open this link within 30 minutes to set a new password:\n\n{link}\n\n"
            "You didn't ask for it? Then ignore this email. Nothing has changed.",
        )
    )


def email_change_link(
    db: Session, mailer: Mailer, web_url: str, user_id: str, new: str, now: datetime
) -> None:
    users = UserRepository(db)
    if users.get(UUID(user_id)) is None or users.get_by_email(new) is not None:
        return  # taken: say nothing, or this form would tell who has an account
    link = _new_link(db, web_url, UUID(user_id), CHANGE, now, new)
    mailer.send(
        Email(
            new,
            "Confirm your new email for QuestBank",
            f"Open this link within 30 minutes to use this address:\n\n{link}",
        )
    )


def email_changed(mailer: Mailer, old_email: str) -> None:
    mailer.send(
        Email(
            old_email,
            "Your QuestBank email has changed",
            "Your account now uses another address. If that wasn't you, answer this "
            "email at once.",
        )
    )


def _new_link(
    db: Session,
    web_url: str,
    user_id: UUID,
    kind: str,
    now: datetime,
    new_email: str | None = None,
) -> str:
    """Only the newest link works."""
    db.execute(
        delete(AccountTokenRow).where(
            AccountTokenRow.user_id == user_id, AccountTokenRow.kind == kind
        )
    )
    token = new_session_token()
    db.add(
        AccountTokenRow(
            user_id=user_id,
            kind=kind,
            token_hash=hash_token(token),
            new_email=new_email,
            expires_at=now + LIFETIME,
        )
    )
    db.flush()
    page = "reset-password" if kind == RESET else "confirm-email"
    # After "#": browsers don't send that part to servers, so it's in no log
    return f"{web_url}/{page}#{token}"
