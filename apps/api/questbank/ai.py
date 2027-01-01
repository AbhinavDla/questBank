"""The only door to Claude: one way to ask, one way to fail, one cost log."""

import base64
import logging
from collections.abc import Callable
from datetime import datetime
from functools import lru_cache
from math import ceil
from uuid import UUID, uuid4

import anthropic
from anthropic.types import Message, MessageParam, TextBlockParam, ToolUnionParam
from anthropic.types.image_block_param import ImageBlockParam
from pydantic import BaseModel
from sqlalchemy import DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from questbank.db import Base, SessionLocal
from questbank.settings import get_settings

log = logging.getLogger("questbank.ai")

# Dollars per million tokens (in, out), which is also millionths per token
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-opus-5-6": (4.00, 20.00),
}
SEARCH_MILLIONTHS = 10_000  # a web search costs one cent


class ClaudeUnavailable(Exception):
    """Worth a retry: a timeout, an overload, or an answer we can't use."""


class AiCallRow(Base):
    """What every call cost, and what it was for."""

    __tablename__ = "ai_calls"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    purpose: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cost_millionths: Mapped[int]  # of a dollar: most calls cost under a cent
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


def cost_millionths(model: str, input_tokens: int, output_tokens: int) -> int:
    price_in, price_out = PRICES.get(model, PRICES["claude-opus-5-6"])
    return ceil(input_tokens * price_in + output_tokens * price_out)


def save_call(call: AiCallRow) -> None:
    """In its own transaction: the money is spent, even if our work fails."""
    with SessionLocal.begin() as db:
        db.add(call)


type Part = TextBlockParam | ImageBlockParam


def text(words: str) -> TextBlockParam:
    return {"type": "text", "text": words}


def image(jpeg: bytes) -> ImageBlockParam:
    data = base64.standard_b64encode(jpeg).decode()
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": data},
    }


class Claude:
    def __init__(
        self,
        client: anthropic.Anthropic,
        model: str,
        save: Callable[[AiCallRow], None] = save_call,
    ) -> None:
        self._client = client
        self._model = model
        self._save = save

    def ask[Answer: BaseModel](
        self,
        purpose: str,
        user_id: UUID | None,
        system: str,
        content: list[Part],
        shape: type[Answer],
    ) -> Answer:
        """An answer in exactly this shape, or ClaudeUnavailable."""
        message: MessageParam = {"role": "user", "content": content}
        response = self._paid(
            purpose,
            user_id,
            lambda: self._client.messages.parse(
                model=self._model,
                max_tokens=16000,
                system=system,
                messages=[message],
                output_config={"effort": "medium"},
                output_format=shape,
            ),
        )
        # A refusal or a cut-off answer is a 200, so check before reading it.
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise ClaudeUnavailable(f"stopped: {response.stop_reason}")
        return response.parsed_output

    def talk(
        self,
        purpose: str,
        user_id: UUID | None,
        system: str,
        messages: list[MessageParam],
        tools: list[ToolUnionParam],
    ) -> Message:
        """One round of a conversation with tools. The caller runs the loop."""
        return self._paid(
            purpose,
            user_id,
            lambda: self._client.messages.create(
                model=self._model,
                max_tokens=16000,
                system=system,
                messages=messages,
                tools=tools,
                output_config={"effort": "medium"},
            ),
        )

    def _paid[Answer: Message](
        self, purpose: str, user_id: UUID | None, call: Callable[[], Answer]
    ) -> Answer:
        """Every call goes through here: one kind of error, one line of cost."""
        try:
            response = call()
        except (anthropic.APIError, ValueError) as exc:
            raise ClaudeUnavailable("no usable answer") from exc
        used = response.usage
        searches = (
            used.server_tool_use.web_search_requests if used.server_tool_use else 0
        )
        self._save(
            AiCallRow(
                user_id=user_id,
                purpose=purpose,
                model=self._model,
                input_tokens=used.input_tokens,
                output_tokens=used.output_tokens,
                cost_millionths=cost_millionths(
                    self._model, used.input_tokens, used.output_tokens
                )
                + searches * SEARCH_MILLIONTHS,
            )
        )
        return response


@lru_cache
def get_client() -> anthropic.Anthropic:
    key = get_settings().anthropic_api_key.get_secret_value()
    return anthropic.Anthropic(api_key=key, timeout=60)  # a job can wait a minute


@lru_cache
def get_quick_client() -> anthropic.Anthropic:
    """For when a person is waiting. Everything that uses it has a plan B."""
    return get_client().with_options(timeout=15, max_retries=0)
