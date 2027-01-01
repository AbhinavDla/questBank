"""QuestBank tools for an AI app. Runs on your own machine, as you. Read-only."""

import os

import httpx2
from mcp.server import MCPServer

mcp = MCPServer("QuestBank")


def api() -> httpx2.Client:
    return httpx2.Client(
        base_url=os.environ["QUESTBANK_URL"],
        cookies={"session": os.environ["QUESTBANK_SESSION"]},
        timeout=10,
    )


@mcp.tool()
def get_today_quests() -> list[str]:
    """What is due today and whether it's done. Read-only."""
    with api() as client:
        response = client.get("/today")
        response.raise_for_status()
    return [f"{o['title']}: {o['status']}" for o in response.json()["occurrences"]]


if __name__ == "__main__":
    mcp.run()
