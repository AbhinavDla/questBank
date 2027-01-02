from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from questbank.helpers.claude import MaybeClaude
from questbank.helpers.cooking.recipes import Quiz, Recipe
from questbank.helpers.cooking.service import CookingHelper, CookingView, SavedRecipe
from questbank.helpers.cooking.shopping import (
    BoughtIn,
    ItemOut,
    ItemsIn,
    ShoppingList,
)
from questbank.identity.dependencies import CurrentUser
from questbank.quests.router import Db, Service

router = APIRouter(tags=["cooking"])


def get_cooking(db: Db, claude: MaybeClaude) -> CookingHelper:
    return CookingHelper(db, claude)


Cooking = Annotated[CookingHelper, Depends(get_cooking)]


def get_shopping(db: Db) -> ShoppingList:
    return ShoppingList(db)


Shopping = Annotated[ShoppingList, Depends(get_shopping)]


class RecipesIn(Quiz):
    again: bool = False  # other ideas, for the same answers


@router.post("/occurrences/{occurrence_id}/recipes")
def suggest_recipes(
    occurrence_id: UUID,
    body: RecipesIn,
    user: CurrentUser,
    quests: Service,
    cooking: Cooking,
) -> CookingView:
    occurrence = quests.occurrence(user, occurrence_id)
    quiz = Quiz(**body.model_dump(exclude={"again"}))
    return cooking.suggest(user, occurrence, quiz, body.again)


@router.post("/me/recipes", status_code=status.HTTP_201_CREATED)
def save_recipe(body: Recipe, user: CurrentUser, cooking: Cooking) -> list[SavedRecipe]:
    return cooking.save(user, body)


@router.get("/me/recipes")
def recipes(user: CurrentUser, cooking: Cooking) -> list[SavedRecipe]:
    return cooking.saved(user)


@router.delete("/me/recipes/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
def forget_recipe(recipe_id: UUID, user: CurrentUser, cooking: Cooking) -> None:
    cooking.forget(user, recipe_id)


@router.get("/me/shopping-list")
def shopping_list(user: CurrentUser, shopping: Shopping) -> list[ItemOut]:
    return [ItemOut.model_validate(row) for row in shopping.all(user)]


@router.post("/me/shopping-list")
def add_items(body: ItemsIn, user: CurrentUser, shopping: Shopping) -> list[ItemOut]:
    return [ItemOut.model_validate(row) for row in shopping.add(user, body.items)]


@router.patch("/me/shopping-list/{item_id}")
def tick_item(
    item_id: UUID, body: BoughtIn, user: CurrentUser, shopping: Shopping
) -> ItemOut:
    return ItemOut.model_validate(shopping.tick(user, item_id, body.bought))


@router.delete("/me/shopping-list/bought", status_code=status.HTTP_204_NO_CONTENT)
def clear_bought(user: CurrentUser, shopping: Shopping) -> None:
    shopping.clear_bought(user)
