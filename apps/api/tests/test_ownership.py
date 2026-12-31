# tests/test_ownership.py
from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest

from questbank.errors import NotFound
from questbank.ownership import owned_or_404


@dataclass
class Thing:
    user_id: UUID


def test_owner_gets_the_resource() -> None:
    me = uuid4()
    thing = Thing(user_id=me)

    assert owned_or_404(thing, me) is thing


def test_someone_elses_resource_is_404() -> None:
    with pytest.raises(NotFound):
        owned_or_404(Thing(user_id=uuid4()), uuid4())


def test_missing_resource_is_the_same_404() -> None:
    with pytest.raises(NotFound):
        owned_or_404(None, uuid4())
