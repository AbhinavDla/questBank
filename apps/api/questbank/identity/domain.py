from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from uuid import UUID, uuid4


@dataclass
class User:
    email: str
    password_hash: str
    display_name: str
    timezone: str
    id: UUID = field(default_factory=uuid4)
    avatar_url: str | None = None
    units: str = "kg"
    week_start: int = 1
    money_stake_enabled: bool = True
    hardcore_mode: bool = False
    practice_week_ends_on: date | None = None
    equipment: list[str] = field(default_factory=list)
    diet_prefs: list[str] = field(default_factory=list)
    theme_preset: str = "default"
    theme_mode: str = "system"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
