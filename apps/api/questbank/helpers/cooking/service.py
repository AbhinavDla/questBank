"""Three ideas for tonight: from Claude when we can, from our own list when not."""

import logging
from collections.abc import Sequence
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from questbank.ai import Claude, ClaudeUnavailable
from questbank.errors import NotFound
from questbank.helpers.claude import count_ai_use
from questbank.helpers.cooking.models import SavedRecipeRow
from questbank.helpers.cooking.recipes import (
    Question,
    Quiz,
    Recipe,
    ask_for_recipes,
    quick_picks,
)
from questbank.helpers.suggestions import SuggestionRow, Suggestions, fingerprint
from questbank.identity.domain import User
from questbank.quests.models import OccurrenceRow

log = logging.getLogger("questbank.cooking")


class SavedRecipe(BaseModel):
    id: UUID
    recipe: Recipe


class CookingView(BaseModel):
    kind: Literal["cooking"] = "cooking"
    diet: list[str]
    quiz: Quiz | None  # your last answers
    ideas: list[Recipe]  # empty until you ask
    sorry: bool = False  # you asked for ideas, and Claude couldn't help
    quick_picks: list[Recipe]
    saved: list[SavedRecipe]


class CookingHelper:
    def __init__(self, db: Session, claude: Claude | None) -> None:
        self._db = db
        self._claude = claude

    def view(self, user: User, occurrence: OccurrenceRow) -> CookingView:
        rows = self._answers(occurrence).all()
        return self._show(user, rows[0] if rows else None)

    def suggest(
        self, user: User, occurrence: OccurrenceRow, quiz: Quiz, again: bool
    ) -> CookingView:
        answers = self._answers(occurrence)
        diet = sorted(user.diet_prefs)
        question = Question(**quiz.model_dump(), diet=diet)
        key = fingerprint(question)
        same = [row for row in answers.all() if row.input_hash == key]
        if same and not again:
            return self._show(user, same[0])
        if self._claude is None:
            return self._show(user, None, sorry=True)

        earlier = answers.room_for_one_more()
        question.not_again = [
            recipe["title"] for row in earlier for recipe in row.payload["ideas"]
        ]
        count_ai_use(user)
        self._db.commit()  # give the connection back: Claude needs some seconds
        try:
            ideas = ask_for_recipes(self._claude, user.id, question)
        except ClaudeUnavailable as error:
            log.warning("no recipes", exc_info=error)
            return self._show(user, None, sorry=True)
        payload = {
            "quiz": quiz.model_dump(),
            "ideas": [recipe.model_dump() for recipe in ideas],
        }
        question.not_again = []  # saved under the question that a person asks
        return self._show(user, answers.save(question, payload))

    def _answers(self, occurrence: OccurrenceRow) -> Suggestions:
        return Suggestions(self._db, occurrence.id, "recipes")

    def _show(
        self, user: User, answer: SuggestionRow | None, sorry: bool = False
    ) -> CookingView:
        payload = answer.payload if answer else {"quiz": None, "ideas": []}
        return CookingView(
            diet=user.diet_prefs,
            sorry=sorry,
            quick_picks=quick_picks(user.diet_prefs),
            saved=self.saved(user),
            **payload,
        )

    # --- Saved recipes ---

    def saved(self, user: User) -> list[SavedRecipe]:
        rows: Sequence[SavedRecipeRow] = self._db.scalars(
            select(SavedRecipeRow)
            .where(SavedRecipeRow.user_id == user.id)
            .order_by(SavedRecipeRow.title)
        ).all()
        return [SavedRecipe(id=r.id, recipe=Recipe(**r.recipe)) for r in rows]

    def save(self, user: User, recipe: Recipe) -> list[SavedRecipe]:
        """Twice is fine: the second time changes nothing."""
        values = {"title": recipe.title, "recipe": recipe.model_dump()}
        row = insert(SavedRecipeRow).values(user_id=user.id, **values)
        self._db.execute(row.on_conflict_do_nothing())
        self._db.commit()
        return self.saved(user)

    def forget(self, user: User, recipe_id: UUID) -> None:
        mine = delete(SavedRecipeRow).where(
            SavedRecipeRow.id == recipe_id, SavedRecipeRow.user_id == user.id
        )
        if self._db.execute(mine.returning(SavedRecipeRow.id)).first() is None:
            raise NotFound()
        self._db.commit()
