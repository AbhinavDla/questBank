from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from questbank.identity.domain import User
from questbank.identity.repository import UserRepository


def make_user(email: str = "maya@example.com") -> User:
    return User(
        email=email,
        password_hash="not-a-real-hash",
        display_name="Maya",
        timezone="America/Los_Angeles",
    )


def test_add_then_get_returns_the_same_user(session: Session) -> None:
    repo = UserRepository(session)
    user = make_user()

    repo.add(user)

    found = repo.get(user.id)
    assert found is not None
    assert found.email == "maya@example.com"
    assert found.timezone == "America/Los_Angeles"


def test_get_unknown_id_returns_none(session: Session) -> None:
    assert UserRepository(session).get(uuid4()) is None


def test_get_by_email_ignores_case_and_spaces(session: Session) -> None:
    repo = UserRepository(session)
    repo.add(make_user("Maya@Example.com"))

    found = repo.get_by_email("  MAYA@example.COM ")

    assert found is not None
    assert found.email == "maya@example.com"


def test_get_by_unknown_email_returns_none(session: Session) -> None:
    assert UserRepository(session).get_by_email("nobody@example.com") is None


def test_two_users_cannot_share_an_email(session: Session) -> None:
    repo = UserRepository(session)
    repo.add(make_user("maya@example.com"))

    with pytest.raises(IntegrityError):
        repo.add(make_user("MAYA@example.com"))


def test_defaults_come_back_from_the_database(session: Session) -> None:
    repo = UserRepository(session)
    user = make_user()
    repo.add(user)
    session.expire_all()  # force a real SELECT instead of the cached object

    found = repo.get(user.id)

    assert found is not None
    assert found.money_stake_enabled is True
    assert found.equipment == []
