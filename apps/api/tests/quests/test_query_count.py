from collections.abc import Iterator
from contextlib import contextmanager

from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session

EVERY_DAY = [*range(1, 8)]


@contextmanager
def count_queries(engine: Engine) -> Iterator[list[str]]:
    statements: list[str] = []

    def record(conn, cursor, statement, *rest) -> None:  # type: ignore[no-untyped-def]
        if statement.startswith("SELECT"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


def test_today_costs_the_same_for_2_quests_and_20(
    alice: TestClient, session: Session, engine: Engine
) -> None:
    def selects_for_today() -> int:
        session.expunge_all()  # forget loaded rows, like a fresh request would
        with count_queries(engine) as statements:
            alice.get("/today")
        return len(statements)

    def add_quests(count: int) -> None:
        for n in range(count):
            body = {"title": f"Read {n}", "days_of_week": EVERY_DAY}
            alice.post("/quests", json=body)

    add_quests(2)
    with_two = selects_for_today()
    add_quests(18)
    assert selects_for_today() == with_two
