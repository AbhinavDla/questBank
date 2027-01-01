from pathlib import Path

from questbank.export_openapi import contract

SAVED = Path(__file__).parents[3] / "web" / "openapi.json"


def test_the_web_app_has_the_current_contract() -> None:
    """Red? Run the two commands under "Changing the API" in the README."""
    assert SAVED.read_text() == contract()
