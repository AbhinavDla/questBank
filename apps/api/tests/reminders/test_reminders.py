import base64
import json
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import http_ece
import httpx2
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from py_vapid import Vapid02
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from questbank.identity.models import UserRow
from questbank.jobs.queue import JobRow
from questbank.ledger.money import Money
from questbank.ledger.service import PledgeTerms
from questbank.push_keys import new_key
from questbank.reminders.models import PushDeviceRow
from questbank.reminders.push import (
    DeviceGone,
    UnknownPushService,
    WebPush,
    check_endpoint,
    public_key,
)
from questbank.reminders.service import evening_text, remind, send_push
from questbank.settings import get_settings
from tests.world import World

PHONE = "https://fcm.googleapis.com/fcm/send/abc"
DEVICE = {"endpoint": PHONE, "p256dh": "p" * 87, "auth": "a" * 22}


@pytest.fixture
def world(session: Session) -> World:
    world = World(session)
    session.add(PushDeviceRow(user_id=world.user.id, **DEVICE))
    return world


def messages(world: World) -> list[str]:
    """What the reminder job has put in the queue by now."""
    remind(world.sessions(), world.time)
    jobs = world.db.scalars(select(JobRow).where(JobRow.kind == "push"))
    return [job.payload["body"] for job in jobs]


def test_one_evening_reminder_at_my_own_time(world: World) -> None:
    world.quest("Meditate")
    world.quest("Read")
    world.go_to(0, 19)
    assert messages(world) == []
    world.go_to(0, 20)
    assert messages(world) == ["2 quests left today."]
    world.go_to(0, 21)
    assert messages(world) == ["2 quests left today."]  # still only one


def test_a_makeup_is_counted_and_a_finished_day_is_quiet(world: World) -> None:
    world.quest("Meditate")
    world.quest("Read", frozenset({1}))  # Mondays only
    world.go_to(0, 20)
    world.honor(0)
    world.honor(1)
    assert messages(world) == []
    world.go_to(7, 12)
    world.settle()
    world.go_to(8, 12)
    world.settle()
    world.go_to(8, 20)
    assert messages(world) == ["1 quest and 2 makeups left today."]


def test_eight_in_the_evening_is_different_in_tokyo(world: World) -> None:
    world.quest("Meditate")
    world.db.get_one(UserRow, world.user.id).timezone = "Asia/Tokyo"
    world.db.flush()
    world.go_to(1, 11)  # 20:00 in Tokyo
    assert len(messages(world)) == 1


def test_the_limit_comes_in_the_morning(world: World) -> None:
    world.user.practice_week_ends_on = None
    world.quest("Meditate")
    first = world.time.date()
    week = PledgeTerms(
        Money(0), first, first + timedelta(days=6), screen_time=True, honor_ok=True
    )
    world.pledges.lock(world.user, week, "screen-only")
    world.go_to(1, 4)
    world.settle()
    world.go_to(1, 7)
    assert messages(world) == []
    world.go_to(1, 8)
    assert messages(world) == ["Entertainment limit today: 30 min."]


@pytest.mark.parametrize(
    ("quests", "makeups", "text"),
    [
        (0, 0, None),
        (1, 0, "1 quest left today."),
        (0, 1, "1 makeup left today."),
        (2, 1, "2 quests and 1 makeup left today."),
    ],
)
def test_the_words(quests: int, makeups: int, text: str | None) -> None:
    assert evening_text(quests, makeups) == text


# --- Sending ---


def phone() -> tuple[ec.EllipticCurvePrivateKey, str]:
    key = ec.generate_private_key(ec.SECP256R1())
    point = key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return key, base64.urlsafe_b64encode(point).rstrip(b"=").decode()


def sender(answer: Callable[[httpx2.Request], httpx2.Response]) -> WebPush:
    http = httpx2.Client(transport=httpx2.MockTransport(answer))
    return WebPush(http, Vapid02.from_string(new_key()), "https://q.example")


def test_only_the_phone_can_read_it() -> None:
    seen: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(201)

    key, p256dh = phone()
    message = {"title": "QuestBank", "body": "1 quest left today."}
    sender(answer).send(PHONE, p256dh, "a" * 22, message)
    request = seen[0]
    assert b"quest" not in request.content
    assert request.headers["Authorization"].startswith("vapid t=")
    secret = base64.urlsafe_b64decode("a" * 22 + "==")
    opened = http_ece.decrypt(request.content, private_key=key, auth_secret=secret)
    assert json.loads(opened) == message


def test_a_device_that_is_gone_is_forgotten(world: World) -> None:
    class Gone:
        def send(self, *args: Any) -> None:
            raise DeviceGone()

    device = world.db.scalars(select(PushDeviceRow)).one()
    send_push(world.db, Gone(), device.id, "Hello")
    world.db.flush()
    assert world.db.scalars(select(PushDeviceRow)).all() == []
    send_push(world.db, Gone(), device.id, "Hello")  # a retry finds nothing to do


def test_what_the_push_service_answers() -> None:
    _, p256dh = phone()
    for status, error in ((410, DeviceGone), (500, httpx2.HTTPStatusError)):
        push = sender(lambda _, status=status: httpx2.Response(status))  # type: ignore[misc]
        with pytest.raises(error):
            push.send(PHONE, p256dh, "a" * 22, {})


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://fcm.googleapis.com/x",
        "https://169.254.169.254/x",
        "https://fcm.googleapis.com.evil.example/x",
        "https://fcm.googleapis.com:8080/x",
        "https://evilnotify.windows.com/x",
    ],
)
def test_we_only_send_to_known_push_services(endpoint: str) -> None:
    with pytest.raises(UnknownPushService):
        check_endpoint(endpoint)


# --- The API ---


def test_turning_it_on_and_off(
    alice: TestClient, bob: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert alice.get("/me/reminders").json()["public_key"] is None
    monkeypatch.setattr(get_settings(), "vapid_private_key", SecretStr(new_key()))
    assert len(public_key() or "") == 87

    url = "/me/reminders/devices"
    assert alice.post(url, json=DEVICE).status_code == 204
    assert alice.post(url, json=DEVICE).status_code == 204
    found = alice.get("/me/reminders").json()
    assert (found["devices"], found["remind_at"]) == (1, "20:00:00")
    gone = {"endpoint": PHONE}
    assert bob.post(f"{url}/remove", json=gone).status_code == 204
    assert alice.get("/me/reminders").json()["devices"] == 1  # not Bob's to remove
    assert alice.post("/me/reminders/test").status_code == 202
    assert alice.post(f"{url}/remove", json=gone).status_code == 204
    assert alice.get("/me/reminders").json()["devices"] == 0


def test_a_shared_browser_follows_the_login(alice: TestClient, bob: TestClient) -> None:
    for client in (alice, bob):
        client.post("/me/reminders/devices", json=DEVICE)
    counts = [c.get("/me/reminders").json()["devices"] for c in (alice, bob)]
    assert counts == [0, 1]


def test_a_strange_address_or_time_is_422(alice: TestClient) -> None:
    bad = {**DEVICE, "endpoint": "https://evil.example/x"}
    assert alice.post("/me/reminders/devices", json=bad).status_code == 422
    assert alice.patch("/me", json={"remind_at": "23:45"}).status_code == 422
    assert alice.patch("/me", json={"remind_at": "19:30"}).status_code == 200
