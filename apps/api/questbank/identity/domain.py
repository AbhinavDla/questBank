from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4


@dataclass
class User:
    email: str
    password_hash: str | None  # None: logs in with Google only
    display_name: str
    timezone: str
    id: UUID = field(default_factory=uuid4)
    # Set once we know that this person reads this address
    email_verified_at: datetime | None = None
    avatar_key: str | None = None  # the photo's name in storage
    units: str = "kg"
    week_start: int = 1
    money_stake_enabled: bool = True
    hardcore_mode: bool = False
    screen_time_stake_enabled: bool = False
    practice_week_ends_on: date | None = None
    equipment: list[str] = field(default_factory=list)
    diet_prefs: list[str] = field(default_factory=list)
    leetcode_username: str = ""
    remind_at: time = time(20)
    theme_preset: str = "default"
    theme_mode: str = "system"
    density: str = "comfortable"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def avatar_url(self) -> str | None:
        """Another photo has another address, so a browser never shows the old one."""
        return f"/me/avatar?v={self.avatar_key[-12:-4]}" if self.avatar_key else None

    @property
    def has_password(self) -> bool:
        return self.password_hash is not None

    def in_practice_week(self, today: date) -> bool:
        ends_on = self.practice_week_ends_on
        return ends_on is not None and today <= ends_on


PRACTICE_DAYS = 7
SESSION_LIFETIME = timedelta(days=30)


@dataclass
class Session:
    user_id: UUID
    token_hash: str
    expires_at: datetime
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @classmethod
    def start(cls, user_id: UUID, token_hash: str, now: datetime) -> "Session":
        return cls(
            user_id=user_id, token_hash=token_hash, expires_at=now + SESSION_LIFETIME
        )

    def is_expired(self, now: datetime) -> bool:
        return now >= self.expires_at

    def slide(self, now: datetime) -> None:
        """Sliding expiry: every use pushes the end 30 days past now."""
        self.expires_at = now + SESSION_LIFETIME
