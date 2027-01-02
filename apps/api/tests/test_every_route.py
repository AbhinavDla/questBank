"""One test for all routes, so a new one can't forget to ask who you are."""

import re
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from questbank.main import app

# Open on purpose. Adding a line here should make a reviewer ask why.
PUBLIC = {
    ("post", "/auth/signup"),
    ("post", "/auth/login"),
    ("post", "/auth/logout"),  # without a session it answers 401 by itself
    ("post", "/auth/password-reset"),
    ("post", "/auth/password-reset/confirm"),  # the link is the proof
    ("post", "/auth/email/confirm"),
    ("get", "/auth/options"),
    ("get", "/auth/google/start"),
    ("get", "/auth/google/callback"),  # checks its own cookie and state
    ("get", "/health"),
    ("get", "/health/live"),
    ("get", "/health/ready"),
}
ROUTES = [
    (method, path)
    for path, methods in app.openapi()["paths"].items()
    for method in methods
]


@pytest.mark.parametrize(("method", "path"), sorted(set(ROUTES) - PUBLIC), ids=" ".join)
def test_logged_out_means_401(client: TestClient, method: str, path: str) -> None:
    url = re.sub(r"\{\w+\}", str(uuid4()), path)
    assert client.request(method, url).status_code == 401


def test_the_list_of_open_routes_is_up_to_date() -> None:
    assert set(ROUTES) >= PUBLIC
