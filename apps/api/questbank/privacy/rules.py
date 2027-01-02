"""One line for every table: whose rows are these, and what happens when they leave?

A test fails when a new table isn't listed, so nobody can forget it.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, select

import questbank.models  # noqa: F401  (loads every table)
from questbank.db import Base

TABLES = Base.metadata.tables
Mine = Callable[[UUID], ColumnElement[bool]]


class Erase(Enum):
    DELETE = "delete"
    KEEP = "keep"  # amounts, dates and IDs that lead to nobody


@dataclass(frozen=True)
class Rule:
    mine: Mine
    erase: Erase | dict[str, Any] = Erase.DELETE  # a dict: overwrite these columns
    secret: frozenset[str] = frozenset()  # never in the export


def column(table: str, name: str = "user_id") -> Mine:
    return lambda user_id: TABLES[table].c[name] == user_id


def through(table: str, name: str, parent: str) -> Mine:
    """The row belongs to whoever owns the row it points to."""

    def mine(user_id: UUID) -> ColumnElement[bool]:
        owned = select(TABLES[parent].c.id).where(RULES[parent].mine(user_id))
        return TABLES[table].c[name].in_(owned)

    return mine


def _by_email(user_id: UUID) -> ColumnElement[bool]:
    users = TABLES["users"]
    email = select(users.c.email).where(users.c.id == user_id).scalar_subquery()
    return TABLES["login_failures"].c.email == email


def _of_quest(table: str, name: str = "quest_id") -> Mine:
    return through(table, name, "quests")


def _of_task(table: str, name: str = "occurrence_id") -> Mine:
    return through(table, name, "quest_occurrences")


NOBODYS = {"jobs"}  # gone after a week, a new address included

RULES: dict[str, Rule] = {
    # Stays, with the personal words taken out, because the ledger points to it
    "users": Rule(column("users", "id"), Erase.KEEP, frozenset({"password_hash"})),
    "quests": Rule(column("quests"), {"title": "Deleted"}),
    "quest_occurrences": Rule(_of_quest("quest_occurrences"), {"focus_note": None}),
    "unlock_requests": Rule(
        through("unlock_requests", "pledge_id", "pledges"), {"reason": ""}
    ),
    # Stays as it is
    "pledges": Rule(column("pledges"), Erase.KEEP, frozenset({"idempotency_key"})),
    "pledge_quests": Rule(through("pledge_quests", "pledge_id", "pledges"), Erase.KEEP),
    "makeups": Rule(_of_task("makeups", "missed_occurrence_id"), Erase.KEEP),
    "ledger_transactions": Rule(
        column("ledger_transactions"), Erase.KEEP, frozenset({"idempotency_key"})
    ),
    "ledger_entries": Rule(
        through("ledger_entries", "transaction_id", "ledger_transactions"), Erase.KEEP
    ),
    "ai_calls": Rule(column("ai_calls"), Erase.KEEP),  # what they cost us
    # Goes
    "sessions": Rule(column("sessions"), secret=frozenset({"token_hash"})),
    "account_tokens": Rule(column("account_tokens"), secret=frozenset({"token_hash"})),
    "google_accounts": Rule(
        column("google_accounts"), secret=frozenset({"calendar_token"})
    ),
    "login_failures": Rule(_by_email),
    "push_devices": Rule(
        column("push_devices"), secret=frozenset({"endpoint", "auth"})
    ),
    "reminders": Rule(column("reminders")),
    "freeze_days": Rule(column("freeze_days")),
    "screen_time_confirmations": Rule(column("screen_time_confirmations")),
    "calibrations": Rule(_of_quest("calibrations")),
    "verifications": Rule(_of_task("verifications")),
    "verification_challenges": Rule(column("verification_challenges")),
    "appeals": Rule(through("appeals", "verification_id", "verifications")),
    "timer_runs": Rule(_of_task("timer_runs")),
    "helper_suggestions": Rule(_of_task("helper_suggestions")),
    "workouts": Rule(column("workouts")),
    "workout_sets": Rule(through("workout_sets", "workout_id", "workouts")),
    "workout_templates": Rule(column("workout_templates")),
    "exercises": Rule(column("exercises", "owner_id")),
    "applications": Rule(column("applications")),
    "saved_recipes": Rule(column("saved_recipes")),
    "shopping_items": Rule(column("shopping_items")),
    "groups": Rule(column("groups", "owner_id"), secret=frozenset({"invite_code"})),
    "memberships": Rule(column("memberships")),
    "feed_entries": Rule(column("feed_entries")),
}
