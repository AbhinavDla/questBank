# questbank/ownership.py
from typing import Protocol
from uuid import UUID

from questbank.errors import NotFound


class Owned(Protocol):
    @property
    def user_id(self) -> UUID: ...


def owned_or_404[T: Owned](resource: T | None, user_id: UUID) -> T:
    """Return the resource only if it exists AND belongs to this user.

    Someone else's resource gets the same 404 as a missing one, so the API
    never confirms that another user's ID exists.
    """
    if resource is None or resource.user_id != user_id:
        raise NotFound()
    return resource
