"""A small agent: Claude picks the tools, our code runs them."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from anthropic.types import MessageParam, ToolResultBlockParam, ToolUnionParam

from questbank.ai import Claude, ClaudeUnavailable

MAX_ROUNDS = 6


@dataclass(frozen=True)
class Tool:
    """`run` already knows whose data it reads. The model never names a user."""

    description: str
    run: Callable[..., str]
    parameters: Mapping[str, str]  # name: what it means. All of them are text


def run_agent(
    claude: Claude,
    purpose: str,
    user_id: UUID,
    system: str,
    question: str,
    tools: Mapping[str, Tool],
) -> str:
    described = [_describe(name, tool) for name, tool in tools.items()]
    messages: list[MessageParam] = [{"role": "user", "content": question}]
    for _ in range(MAX_ROUNDS):  # a ceiling on cost, and on endless loops
        answer = claude.talk(purpose, user_id, system, messages, described)
        if answer.stop_reason == "end_turn":
            return "".join(b.text for b in answer.content if b.type == "text")
        if answer.stop_reason != "tool_use":
            raise ClaudeUnavailable(f"stopped: {answer.stop_reason}")

        # The whole answer goes back, and every request gets a result
        messages.append({"role": "assistant", "content": answer.content})
        results = [
            _run(tools, block.id, block.name, block.input)
            for block in answer.content
            if block.type == "tool_use"
        ]
        messages.append({"role": "user", "content": results})
    raise ClaudeUnavailable("too many rounds")


def _run(
    tools: Mapping[str, Tool], call_id: str, name: str, arguments: Any
) -> ToolResultBlockParam:
    try:
        content, failed = tools[name].run(**arguments), False
    except Exception as error:  # tell the model, so it can try something else
        content, failed = f"Error: {error!r}", True
    return {
        "type": "tool_result",
        "tool_use_id": call_id,
        "content": content,
        "is_error": failed,
    }


def _describe(name: str, tool: Tool) -> ToolUnionParam:
    return {
        "name": name,
        "description": tool.description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                key: {"type": "string", "description": meaning}
                for key, meaning in tool.parameters.items()
            },
            "required": list(tool.parameters),
            "additionalProperties": False,
        },
    }
