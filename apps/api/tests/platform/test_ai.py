"""The real SDK, talking to a fake server: everything but the network is real."""

import json
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import BaseModel

from questbank.ai import AiCallRow, Claude, ClaudeUnavailable, cost_millionths, text


class Answer(BaseModel):
    word: str


def claude(
    words: str, stop: str = "end_turn", status: int = 200
) -> tuple[Claude, list[AiCallRow], list[dict[str, Any]]]:
    saved: list[AiCallRow] = []
    requests: list[dict[str, Any]] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        body = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-sonnet-5-6",
            "content": [{"type": "text", "text": words}] if words else [],
            "stop_reason": stop,
            "stop_sequence": None,
            "usage": {"input_tokens": 3500, "output_tokens": 400},
        }
        return httpx2.Response(status, json=body)

    client = anthropic.Anthropic(
        api_key="fake",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(answer)),
    )
    return Claude(client, "claude-sonnet-5-6", saved.append), saved, requests


def ask(claude: Claude) -> Answer:
    return claude.ask("test", None, "Be brief.", [text("Hello")], Answer)


def test_an_answer_in_our_shape_and_its_price() -> None:
    door, saved, requests = claude('{"word": "hi"}')
    assert ask(door) == Answer(word="hi")
    assert requests[0]["output_config"]["format"]["type"] == "json_schema"
    assert saved[0].cost_millionths == 11_000  # 1.1 cents


@pytest.mark.parametrize(
    ("words", "stop", "status"),
    [
        ("", "refusal", 200),
        ('{"word": "h', "max_tokens", 200),
        ('{"word": "h', "schema_enforcement_failed", 200),
        ("", "end_turn", 529),
    ],
)
def test_every_failure_is_one_error(words: str, stop: str, status: int) -> None:
    door, _, _ = claude(words, stop, status)
    with pytest.raises(ClaudeUnavailable):
        ask(door)


def test_prices() -> None:
    assert cost_millionths("claude-haiku-5-5", 1_000_000, 0) == 100_000
