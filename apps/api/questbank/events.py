from collections import defaultdict
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session


class EventBus:
    """Synchronous on purpose: handlers run inside the caller's transaction."""

    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe[E](self, event_type: type[E], handler: Callable[[E], None]) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: object) -> None:
        for handler in self._handlers[type(event)]:
            handler(event)


BusFactory = Callable[[Session], EventBus]
