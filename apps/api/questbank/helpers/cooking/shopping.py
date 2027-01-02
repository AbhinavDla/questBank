"""The shopping list: what the recipes need, and what you add yourself."""

from collections.abc import Sequence
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from questbank.errors import Conflict
from questbank.helpers.cooking.models import ShoppingRow
from questbank.identity.domain import User
from questbank.ownership import owned_or_404

MOST_ITEMS = 200
Item = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class ListFull(Conflict):
    code = "list_full"
    message = "Your shopping list is full. Clear what you bought first"


class ItemsIn(BaseModel):
    items: list[Item] = Field(min_length=1, max_length=30)


class BoughtIn(BaseModel):
    bought: bool


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    item: str
    bought: bool


class ShoppingList:
    def __init__(self, db: Session) -> None:
        self._db = db

    def all(self, user: User) -> Sequence[ShoppingRow]:
        """What is still missing comes first."""
        return self._db.scalars(
            select(ShoppingRow)
            .where(ShoppingRow.user_id == user.id)
            .order_by(ShoppingRow.bought, func.lower(ShoppingRow.item))
        ).all()

    def add(self, user: User, items: Sequence[str]) -> Sequence[ShoppingRow]:
        """Something you bought last week is missing again now."""
        new = dict.fromkeys(items)
        if len(self.all(user)) + len(new) > MOST_ITEMS:
            raise ListFull()
        rows = insert(ShoppingRow).values(
            [{"user_id": user.id, "item": item} for item in new]
        )
        again = {"bought": False}
        self._db.execute(
            rows.on_conflict_do_update(index_elements=["user_id", "item"], set_=again)
        )
        self._db.commit()
        return self.all(user)

    def tick(self, user: User, item_id: UUID, bought: bool) -> ShoppingRow:
        row = owned_or_404(self._db.get(ShoppingRow, item_id), user.id)
        row.bought = bought
        self._db.commit()
        return row

    def clear_bought(self, user: User) -> None:
        self._db.execute(
            delete(ShoppingRow).where(
                ShoppingRow.user_id == user.id, ShoppingRow.bought
            )
        )
        self._db.commit()
