"""Print the API contract as JSON. The web app's types are made from it."""

import json

from questbank.main import app


def contract() -> str:
    return json.dumps(app.openapi(), indent=2) + "\n"


if __name__ == "__main__":
    print(contract(), end="")
