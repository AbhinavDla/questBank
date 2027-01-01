"""What the helpers share: who may ask Claude, and how often."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from questbank.ai import Claude, get_quick_client
from questbank.cache import get_redis
from questbank.errors import AppError, TooManyAttempts
from questbank.identity.domain import User
from questbank.rate_limit import RateLimiter
from questbank.settings import get_settings


class AiUnavailable(AppError):
    status_code = 503
    code = "ai_unavailable"
    message = "The AI isn't answering right now. Try again later"


class AiLimitReached(TooManyAttempts):
    code = "ai_limit"
    message = "That's all the AI help for today. Your earlier answers stay here"


def helper_claude() -> Claude | None:
    """None when AI is turned off. Then every helper uses its plan B."""
    settings = get_settings()
    if not settings.ai_enabled:
        return None
    # A person is waiting, but a web search needs more than a few seconds
    client = get_quick_client().with_options(timeout=40)
    return Claude(client, settings.helper_model)


MaybeClaude = Annotated[Claude | None, Depends(helper_claude)]


@lru_cache
def _per_day() -> RateLimiter:
    return RateLimiter(get_redis(), "ai", limit=10, window_seconds=24 * 3600)


def count_ai_use(user: User) -> None:
    """Call it just before asking. Answers that we have already are free."""
    try:
        _per_day().enforce(str(user.id))
    except TooManyAttempts as error:
        raise AiLimitReached(headers=error.headers) from None
