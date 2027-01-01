import pytest

from questbank.helpers.internships.rules import (
    SOURCES,
    BadLink,
    clean_url,
    target_reached,
)


def test_one_posting_has_one_address() -> None:
    same = (
        "https://Jobs.Example.com/42/?utm_source=x&b=2&a=1#apply",
        " https://jobs.example.com/42?a=1&b=2 ",
    )
    assert {clean_url(link) for link in same} == {"https://jobs.example.com/42?a=1&b=2"}


@pytest.mark.parametrize("text", ["stripe", "", "javascript:alert(1)", "http://[x"])
def test_not_a_link(text: str) -> None:
    with pytest.raises(BadLink):
        clean_url(text)


@pytest.mark.parametrize(
    ("total", "today_done", "reached"),
    [(9, False, False), (10, False, True), (11, True, False), (20, True, True)],
)
def test_a_makeup_needs_as_many_again(
    total: int, today_done: bool, reached: bool
) -> None:
    assert target_reached(total, 10, today_done) is reached


def test_enough_places_to_look() -> None:
    assert len([s for s in SOURCES if not s.roles]) >= 3
    assert all(s.url.startswith("https://") for s in SOURCES)
