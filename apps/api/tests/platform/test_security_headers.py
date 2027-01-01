import pytest
from fastapi.testclient import TestClient

GOOD = "http://localhost:5173"


@pytest.mark.parametrize(
    ("method", "origin", "allowed"),
    [
        ("POST", GOOD, True),
        ("POST", "https://evil.example", False),
        ("POST", "null", False),  # what a sandboxed frame sends
        ("POST", None, True),  # curl, which carries nobody's cookie
        ("GET", "https://evil.example", True),  # reads change nothing
    ],
)
def test_only_our_site_may_write(
    client: TestClient, method: str, origin: str | None, allowed: bool
) -> None:
    headers = {"Origin": origin} if origin else {}
    path = "/auth/logout" if method == "POST" else "/health"
    response = client.request(method, path, headers=headers)
    assert (response.status_code != 403) is allowed


def test_every_answer_has_the_headers(client: TestClient) -> None:
    for path in ("/health", "/no-such-page"):
        headers = client.get(path).headers
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["Cache-Control"] == "no-store"
        assert "max-age=31536000" in headers["Strict-Transport-Security"]


def test_a_refused_origin_still_gets_a_request_id(client: TestClient) -> None:
    response = client.post("/auth/logout", headers={"Origin": "https://evil.example"})
    error = response.json()["error"]
    assert error["code"] == "bad_origin"
    assert error["request_id"] == response.headers["X-Request-ID"]
