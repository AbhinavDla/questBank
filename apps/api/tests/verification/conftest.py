import io
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image

from questbank.main import app
from questbank.verification.storage import LocalDiskStorage, get_storage

GYM = {"latitude": "37.7749", "longitude": "-122.4194"}
FAR_AWAY = {"latitude": "37.7929", "longitude": "-122.4194"}  # 2 km north


def jpeg(color: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (64, 48), color).save(out, "JPEG")
    return out.getvalue()


@pytest.fixture
def storage(client: TestClient, tmp_path: Path) -> Iterator[LocalDiskStorage]:
    disk = LocalDiskStorage(tmp_path)
    app.dependency_overrides[get_storage] = lambda: disk
    yield disk


class Gym:
    """A gym quest with money on it, used through the API like a phone would."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        gym = {"title": "Gym", "days_of_week": [*range(1, 8)]}
        self.quest_id = client.post("/quests", json=gym).json()["id"]

    @property
    def occurrence_id(self) -> str:
        cards = self.client.get("/today").json()["occurrences"]
        return str(cards[0]["id"])

    @property
    def status(self) -> str:
        cards = self.client.get("/today").json()["occurrences"]
        return str(cards[0]["status"])

    def calibrate(self, raw: bytes | None = None) -> Response:
        return self.client.post(
            f"/quests/{self.quest_id}/calibration",
            data=GYM,
            files={"photo": raw or jpeg()},
        )

    def ask(self) -> Response:
        return self.client.post(
            "/verifications/challenges", json={"occurrence_id": self.occurrence_id}
        )

    def send(
        self, challenge: dict[str, str], place: dict[str, str] = GYM, **change: str
    ) -> Response:
        form = {"challenge_id": challenge["id"], "code": challenge["code"], **place}
        return self.client.post(
            "/verifications", data={**form, **change}, files={"photo": jpeg("blue")}
        )


@pytest.fixture
def gym(alice: TestClient, storage: LocalDiskStorage) -> Gym:
    return Gym(alice)
