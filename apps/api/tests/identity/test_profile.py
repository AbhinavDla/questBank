import io
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.jobs.queue import JobRow
from questbank.ledger.models import PledgeRow
from questbank.ledger.unlock import UnlockRow
from questbank.main import app
from questbank.verification.storage import LocalDiskStorage, get_storage


@pytest.fixture(autouse=True)
def storage(client: TestClient, tmp_path: Path) -> LocalDiskStorage:
    disk = LocalDiskStorage(tmp_path)
    app.dependency_overrides[get_storage] = lambda: disk
    return disk


def photo() -> dict[str, bytes]:
    out = io.BytesIO()
    Image.new("RGB", (64, 48), "red").save(out, "JPEG")
    return {"photo": out.getvalue()}


def test_a_photo_of_yourself(alice: TestClient, session: Session) -> None:
    assert alice.get("/me").json()["avatar_url"] is None
    assert alice.get("/me/avatar").status_code == 404
    first = alice.put("/me/avatar", files=photo()).json()["avatar_url"]
    assert alice.get(first).headers["content-type"] == "image/jpeg"

    second = alice.put("/me/avatar", files=photo()).json()["avatar_url"]
    assert second != first
    assert alice.delete("/me/avatar").json()["avatar_url"] is None
    jobs = session.scalars(select(JobRow).where(JobRow.kind == "delete_photos")).all()
    assert len(jobs) == 2  # no old photo stays behind


def test_not_a_photo_and_too_large(alice: TestClient) -> None:
    for raw, reason in (
        (b"%PDF-1.7", "isn't a photo"),
        (b"x" * (5 * 1024 * 1024 + 1), "too large"),
    ):
        refused = alice.put("/me/avatar", files={"photo": raw})
        assert refused.status_code == 422
        assert reason in refused.json()["error"]["message"]


def test_what_is_left(alice: TestClient, session: Session) -> None:
    assert alice.get("/me/overview").json() == {
        "freezes_left": 2,
        "appeals_left": 3,
        "unlimited_days": None,
        "unlocks": [],
    }
    now = datetime.now(UTC)
    pledge = PledgeRow(
        user_id=UUID(alice.get("/me").json()["id"]),
        money_cents=7000,
        starts_on=now.date(),
        ends_on=now.date() + timedelta(days=6),
        status="unlocked_early",
    )
    session.add(pledge)
    session.flush()
    times = {"cooldown_ends_at": now, "completed_at": now}
    session.add(
        UnlockRow(pledge_id=pledge.id, reason="Ill", state="completed", **times)
    )
    session.commit()
    alice.patch("/me", json={"screen_time_stake_enabled": True})
    seen = alice.get("/me/overview").json()
    assert seen["unlimited_days"] == 0
    assert [u["ends_on"] for u in seen["unlocks"]] == [str(pledge.ends_on)]


def test_logged_out(client: TestClient) -> None:
    assert client.get("/me/overview").status_code == 401
    assert client.get("/me/avatar").status_code == 401
    assert client.put("/me/avatar", files=photo()).status_code == 401
    assert client.delete("/me/avatar").status_code == 401
