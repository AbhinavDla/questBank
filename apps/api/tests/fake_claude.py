"""The real SDK, with a made-up server behind it that reads from a script."""

import json
from collections.abc import Iterator
from typing import Any

import anthropic
import httpx2
import pytest

from questbank.ai import AiCallRow, Claude
from questbank.helpers.claude import helper_claude
from questbank.main import app


class FakeClaude:
    def __init__(self) -> None:
        self.script: list[Any] = []  # a dict: an answer. An int: an HTTP error
        self.requests: list[dict[str, Any]] = []
        self.calls: list[AiCallRow] = []
        transport = httpx2.MockTransport(self._answer)
        client = anthropic.Anthropic(
            api_key="fake",
            max_retries=0,
            http_client=httpx2.Client(transport=transport),
        )
        self.door = Claude(client, "claude-sonnet-5-6", self.calls.append)

    def will_say(self, shape: dict[str, Any]) -> None:
        """A structured answer."""
        self.will_send([{"type": "text", "text": json.dumps(shape)}])

    def will_send(self, content: list[Any], stop: str = "end_turn") -> None:
        self.script.append({"content": content, "stop_reason": stop})

    def will_fail(self) -> None:
        self.script.append(529)

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        answer = self.script.pop(0)
        if isinstance(answer, int):
            return httpx2.Response(answer, json={"type": "error", "error": {}})
        body = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-sonnet-5-6",
            "stop_sequence": None,
            "usage": {"input_tokens": 100, "output_tokens": 100},
            **answer,
        }
        return httpx2.Response(200, json=body)


@pytest.fixture
def claude() -> Iterator[FakeClaude]:
    fake = FakeClaude()
    app.dependency_overrides[helper_claude] = lambda: fake.door
    yield fake
    app.dependency_overrides.pop(helper_claude, None)
    assert fake.script == [], "the code asked less often than expected"
