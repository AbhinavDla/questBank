"""The only file that talks to Google. Three plain HTTPS calls, no Google library."""

import base64
import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from typing import Any, Protocol
from urllib.parse import urlencode

import httpx2

from questbank.calendars.events import CalendarEvent, instant
from questbank.errors import AppError, NotFound
from questbank.settings import get_settings

AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
EVENTS = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events.readonly"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")


class GoogleUnavailable(AppError):
    status_code = 503
    code = "google_unavailable"
    message = "Google isn't answering. Try again in a minute"


class GoogleSaidNo(AppError):
    """The code or the token is no longer good: start again."""

    status_code = 409
    code = "google_reconnect"
    message = "Google needs your permission again. Connect once more"


class NotSetUp(NotFound):
    message = "Google isn't set up on this server"


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str | None
    id_token: str | None
    scopes: frozenset[str]


@dataclass(frozen=True)
class GoogleUser:
    subject: str  # never changes, unlike the email
    email: str
    name: str
    email_verified: bool
    owns_email: bool  # Google itself runs this mailbox, so nobody else can read it


class Google(Protocol):
    def exchange(self, code: str, verifier: str) -> Tokens: ...
    def refresh(self, refresh_token: str) -> str: ...
    def revoke(self, refresh_token: str) -> None: ...
    def events(
        self, access_token: str, timezone: str, start: datetime, end: datetime
    ) -> list[CalendarEvent]: ...


class HttpGoogle:
    def __init__(
        self, http: httpx2.Client, client_id: str, secret: str, redirect_uri: str
    ) -> None:
        self._http = http
        self._client_id = client_id
        self._secret = secret
        self._redirect_uri = redirect_uri

    def exchange(self, code: str, verifier: str) -> Tokens:
        """Swap the one-time code for tokens, and prove that we are the app."""
        body = self._token(
            grant_type="authorization_code",
            code=code,
            code_verifier=verifier,
            redirect_uri=self._redirect_uri,
        )
        return Tokens(
            access_token=body["access_token"],
            refresh_token=body.get("refresh_token"),
            id_token=body.get("id_token"),
            scopes=frozenset(body.get("scope", "").split()),
        )

    def refresh(self, refresh_token: str) -> str:
        """An access token lives an hour. The refresh token gets a new one."""
        body = self._token(grant_type="refresh_token", refresh_token=refresh_token)
        return str(body["access_token"])

    def revoke(self, refresh_token: str) -> None:
        response = self._call("POST", REVOKE, data={"token": refresh_token})
        if response.status_code >= 500:
            raise GoogleUnavailable()  # the job tries again. A 400: already gone

    def events(
        self, access_token: str, timezone: str, start: datetime, end: datetime
    ) -> list[CalendarEvent]:
        response = self._call(
            "GET",
            EVENTS,
            params={
                "timeMin": start.isoformat(),
                "timeMax": end.isoformat(),
                "singleEvents": "true",  # each repeat of an event by itself
                "maxResults": "500",
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if response.status_code in (401, 403):
            raise GoogleSaidNo()
        if response.status_code != 200:
            raise GoogleUnavailable()
        return [
            CalendarEvent(item["summary"].strip()[:80], _start(item, timezone))
            for item in response.json().get("items", [])
            # Not birthdays, holidays or "working from home"
            if item.get("eventType", "default") == "default"
            and item.get("summary", "").strip()
        ]

    def _token(self, **form: str) -> dict[str, Any]:
        keys = {"client_id": self._client_id, "client_secret": self._secret}
        response = self._call("POST", TOKEN, data={**form, **keys})
        if response.status_code == 400:  # "invalid_grant": used, old or taken back
            raise GoogleSaidNo()
        if response.status_code != 200:
            raise GoogleUnavailable()
        return dict(response.json())

    def _call(self, method: str, url: str, **kwargs: Any) -> httpx2.Response:
        try:
            return self._http.request(method, url, timeout=5, **kwargs)
        except httpx2.HTTPError as error:
            raise GoogleUnavailable() from error


def _start(item: dict[str, Any], timezone: str) -> datetime:
    start = item["start"]
    if "dateTime" in start:
        return instant(datetime.fromisoformat(start["dateTime"]), timezone)
    return instant(date.fromisoformat(start["date"]), timezone)


def authorize_url(scopes: str, state: str, nonce: str, verifier: str) -> str:
    """Where we send the browser. Google shows who is asking, and for what."""
    settings = get_settings()
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    query = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": scopes,
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    if CALENDAR_SCOPE in scopes:
        # A refresh token, so that we can read the calendar next week too
        query |= {"access_type": "offline", "prompt": "consent"}
    return f"{AUTHORIZE}?{urlencode(query)}"


def read_id_token(
    id_token: str | None, client_id: str, nonce: str, now: datetime
) -> GoogleUser:
    """Google's signed statement about who this is.

    We got it straight from Google over HTTPS, so the signature tells us nothing
    new. Who it is meant for, and that it's fresh, still has to be checked.
    """
    try:
        payload = (id_token or "").split(".")[1]
        padded = payload + "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(padded))
        good = (
            claims["iss"] in ISSUERS
            and claims["aud"] == client_id
            and claims["exp"] > now.timestamp()
            and claims["nonce"] == nonce
        )
        email = str(claims["email"]).lower()
        subject = str(claims["sub"])
    except (IndexError, KeyError, TypeError, ValueError) as error:
        raise GoogleSaidNo() from error
    if not good:
        raise GoogleSaidNo()
    verified = claims.get("email_verified") is True
    return GoogleUser(
        subject=subject,
        email=email,
        name=str(claims.get("name") or email.split("@")[0])[:40],
        email_verified=verified,
        owns_email=verified and (email.endswith("@gmail.com") or "hd" in claims),
    )


@lru_cache
def get_google() -> Google:
    settings = get_settings()
    client_id, secret = settings.google_client_id, settings.google_client_secret
    if not client_id or not secret or not settings.google_redirect_uri:
        raise NotSetUp()
    return HttpGoogle(
        httpx2.Client(),
        client_id,
        secret.get_secret_value(),
        settings.google_redirect_uri,
    )
