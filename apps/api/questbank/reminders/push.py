"""Web push: a message that reaches a phone while the app is closed.

We can't reach the phone ourselves. Its browser's maker (Google, Apple, Mozilla or
Microsoft) can, so we hand the message to them. They must not read it, so it's
encrypted for this one device. And they want to know who sends it, so we sign.
"""

import base64
import json
import os
from datetime import timedelta
from functools import lru_cache
from typing import Protocol
from urllib.parse import urlsplit

import http_ece
import httpx2
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from py_vapid import Vapid02

from questbank.errors import AppError, NotFound
from questbank.settings import get_settings

TTL = timedelta(hours=4)  # a phone that's off longer doesn't need it any more

# The endpoint comes from the browser, so from a stranger. Without this list our
# server would send a request to any address somebody types in.
PUSH_HOSTS = (
    "fcm.googleapis.com",
    "web.push.apple.com",
    "updates.push.services.mozilla.com",
    ".notify.windows.com",
    ".push.apple.com",
)


class PushNotSetUp(NotFound):
    message = "Reminders aren't set up on this server"


class UnknownPushService(AppError):
    status_code = 422
    code = "unknown_push_service"
    message = "We can't send reminders to this browser"


class DeviceGone(Exception):
    """The person took the permission back, or removed the app."""


class Push(Protocol):
    def send(
        self, endpoint: str, p256dh: str, auth: str, message: dict[str, str]
    ) -> None: ...


def check_endpoint(endpoint: str) -> None:
    url = urlsplit(endpoint)
    host = url.hostname or ""
    known = any(
        host.endswith(name) if name.startswith(".") else host == name
        for name in PUSH_HOSTS
    )
    if url.scheme != "https" or url.port not in (None, 443) or not known:
        raise UnknownPushService()


class WebPush:
    def __init__(self, http: httpx2.Client, key: Vapid02, contact: str) -> None:
        self._http = http
        self._key = key
        self._contact = contact

    def send(
        self, endpoint: str, p256dh: str, auth: str, message: dict[str, str]
    ) -> None:
        check_endpoint(endpoint)
        url = urlsplit(endpoint)
        signed = self._key.sign(
            {"aud": f"{url.scheme}://{url.netloc}", "sub": self._contact}
        )
        response = self._http.post(
            endpoint,
            content=encrypt(json.dumps(message).encode(), p256dh, auth),
            headers={
                **signed,
                "Content-Encoding": "aes128gcm",
                "Content-Type": "application/octet-stream",
                "TTL": str(int(TTL.total_seconds())),
                "Urgency": "normal",
            },
            timeout=10,
            follow_redirects=False,
        )
        if response.status_code in (404, 410):
            raise DeviceGone()
        response.raise_for_status()


def encrypt(message: bytes, p256dh: str, auth: str) -> bytes:
    """A new key pair for each message, mixed with the device's own key."""
    return bytes(
        http_ece.encrypt(
            message,
            salt=os.urandom(16),
            private_key=ec.generate_private_key(ec.SECP256R1()),
            dh=from_base64(p256dh),
            auth_secret=from_base64(auth),
            version="aes128gcm",
        )
    )


def from_base64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _key() -> Vapid02:
    key = get_settings().vapid_private_key
    if key is None:
        raise PushNotSetUp()
    return Vapid02.from_string(key.get_secret_value())


def public_key() -> str | None:
    """The browser gets this one, and then accepts messages from nobody else."""
    if get_settings().vapid_private_key is None:
        return None
    point = _key().public_key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return base64.urlsafe_b64encode(point).rstrip(b"=").decode()


@lru_cache
def get_push() -> Push:
    return WebPush(httpx2.Client(), _key(), get_settings().web_url)
