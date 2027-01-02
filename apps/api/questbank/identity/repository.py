from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from questbank.identity.domain import Session as UserSession
from questbank.identity.domain import User
from questbank.identity.models import SessionRow, UserRow


def lock_user(session: Session, user_id: UUID) -> None:
    """Wait for our turn: one change at a time for this user, until we commit."""
    session.execute(select(UserRow.id).where(UserRow.id == user_id).with_for_update())


class UserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: User) -> None:
        self._session.add(_to_row(user))
        self._session.flush()  # send the INSERT now, so a duplicate email fails here

    def get(self, user_id: UUID) -> User | None:
        row = self._session.get(UserRow, user_id)
        return _to_domain(row) if row else None

    def get_by_email(self, email: str) -> User | None:
        stmt = select(UserRow).where(UserRow.email == email.strip().lower())
        row = self._session.scalars(stmt).one_or_none()
        return _to_domain(row) if row else None

    def update_profile(self, user: User) -> None:
        row = self._session.get_one(UserRow, user.id)
        row.display_name = user.display_name
        row.avatar_key = user.avatar_key
        row.timezone = user.timezone
        row.units = user.units
        row.week_start = user.week_start
        row.equipment = user.equipment
        row.diet_prefs = user.diet_prefs
        row.hardcore_mode = user.hardcore_mode
        row.practice_week_ends_on = user.practice_week_ends_on
        row.leetcode_username = user.leetcode_username
        row.remind_at = user.remind_at
        row.theme_preset = user.theme_preset
        row.theme_mode = user.theme_mode
        row.density = user.density
        row.money_stake_enabled = user.money_stake_enabled
        row.screen_time_stake_enabled = user.screen_time_stake_enabled
        self._session.flush()

    def set_password(self, user_id: UUID, password_hash: str | None) -> None:
        self._session.get_one(UserRow, user_id).password_hash = password_hash
        self._session.flush()

    def set_email(self, user_id: UUID, email: str, verified_at: datetime) -> None:
        row = self._session.get_one(UserRow, user_id)
        row.email, row.email_verified_at = email.strip().lower(), verified_at
        self._session.flush()  # a taken email fails here


class SessionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user_session: UserSession) -> None:
        self._session.add(
            SessionRow(
                id=user_session.id,
                user_id=user_session.user_id,
                token_hash=user_session.token_hash,
                expires_at=user_session.expires_at,
                created_at=user_session.created_at,
            )
        )
        self._session.flush()

    def get_by_token_hash(self, token_hash: str) -> UserSession | None:
        stmt = select(SessionRow).where(SessionRow.token_hash == token_hash)
        row = self._session.scalars(stmt).one_or_none()
        if row is None:
            return None
        return UserSession(
            id=row.id,
            user_id=row.user_id,
            token_hash=row.token_hash,
            expires_at=row.expires_at,
            created_at=row.created_at,
        )

    def save_expiry(self, user_session: UserSession) -> None:
        row = self._session.get_one(SessionRow, user_session.id)
        row.expires_at = user_session.expires_at
        self._session.flush()

    def delete_all(self, user_id: UUID, except_hash: str | None = None) -> None:
        """Log this user out everywhere, or everywhere but here."""
        stmt = delete(SessionRow).where(SessionRow.user_id == user_id)
        if except_hash is not None:
            stmt = stmt.where(SessionRow.token_hash != except_hash)
        self._session.execute(stmt)

    def delete(self, session_id: UUID) -> None:
        self._session.execute(delete(SessionRow).where(SessionRow.id == session_id))
        self._session.flush()


def _to_row(user: User) -> UserRow:
    return UserRow(
        id=user.id,
        email=user.email.strip().lower(),
        password_hash=user.password_hash,
        email_verified_at=user.email_verified_at,
        display_name=user.display_name,
        avatar_key=user.avatar_key,
        timezone=user.timezone,
        units=user.units,
        week_start=user.week_start,
        leetcode_username=user.leetcode_username,
        remind_at=user.remind_at,
        money_stake_enabled=user.money_stake_enabled,
        hardcore_mode=user.hardcore_mode,
        screen_time_stake_enabled=user.screen_time_stake_enabled,
        practice_week_ends_on=user.practice_week_ends_on,
        equipment=user.equipment,
        diet_prefs=user.diet_prefs,
        theme_preset=user.theme_preset,
        theme_mode=user.theme_mode,
        density=user.density,
        created_at=user.created_at,
    )


def _to_domain(row: UserRow) -> User:
    return User(
        id=row.id,
        email=row.email,
        password_hash=row.password_hash,
        email_verified_at=row.email_verified_at,
        display_name=row.display_name,
        avatar_key=row.avatar_key,
        timezone=row.timezone,
        units=row.units,
        week_start=row.week_start,
        leetcode_username=row.leetcode_username,
        remind_at=row.remind_at,
        money_stake_enabled=row.money_stake_enabled,
        hardcore_mode=row.hardcore_mode,
        screen_time_stake_enabled=row.screen_time_stake_enabled,
        practice_week_ends_on=row.practice_week_ends_on,
        equipment=list(row.equipment),
        diet_prefs=list(row.diet_prefs),
        theme_preset=row.theme_preset,
        theme_mode=row.theme_mode,
        density=row.density,
        created_at=row.created_at,
    )
