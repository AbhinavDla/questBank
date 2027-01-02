"""Google, in two trips: we send the browser there, and it comes back with a code."""

import json
import secrets
from base64 import urlsafe_b64decode, urlsafe_b64encode
from dataclasses import asdict, dataclass
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Depends, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from questbank.calendars.router import ImportLimit, SuggestionOut, suggestions
from questbank.db import get_session
from questbank.errors import AppError
from questbank.google.client import (
    CALENDAR_SCOPE,
    Google,
    GoogleSaidNo,
    NotSetUp,
    authorize_url,
    get_google,
    read_id_token,
)
from questbank.google.service import GoogleService
from questbank.identity.dependencies import SESSION_COOKIE, CurrentUser, Service
from questbank.identity.router import set_session_cookie
from questbank.identity.schemas import TimeZone
from questbank.identity.service import utc_now
from questbank.settings import get_settings

router = APIRouter(tags=["google"])
TRIP_COOKIE = "google_trip"
TWO_WEEKS = timedelta(days=14)


class CalendarRefused(AppError):
    code = "calendar_refused"


@dataclass(frozen=True)
class Trip:
    """What we must remember until the browser is back. It waits in a cookie, so a
    link that an attacker sends you can't finish a trip that you never started."""

    purpose: Literal["login", "calendar"]
    state: str
    nonce: str
    verifier: str
    timezone: str = "UTC"
    units: str = "kg"

    def pack(self) -> str:
        return urlsafe_b64encode(json.dumps(asdict(self)).encode()).decode()

    @classmethod
    def unpack(cls, cookie: str | None) -> "Trip":
        try:
            return cls(**json.loads(urlsafe_b64decode(cookie or "")))
        except (ValueError, TypeError) as error:
            raise GoogleSaidNo() from error


GoogleClient = Annotated[Google, Depends(get_google)]


def get_google_service(
    db: Annotated[Session, Depends(get_session)], identity: Service
) -> GoogleService:
    return GoogleService(db, identity, utc_now)


Accounts = Annotated[GoogleService, Depends(get_google_service)]


class AuthOptionsOut(BaseModel):
    google: bool


@router.get("/auth/options")
def auth_options() -> AuthOptionsOut:
    """So the page shows a button only when it works."""
    return AuthOptionsOut(google=bool(get_settings().google_client_id))


@router.get("/auth/google/start", status_code=307)
def start_login(
    timezone: TimeZone = "UTC", units: Literal["kg", "lb"] = "kg"
) -> RedirectResponse:
    return _leave("login", "openid email profile", timezone, units)


@router.get("/me/google-calendar/start", status_code=307)
def start_calendar(user: CurrentUser) -> RedirectResponse:
    """One question at a time: the calendar is asked for when it's needed."""
    return _leave("calendar", f"openid email {CALENDAR_SCOPE}")


def _leave(
    purpose: Literal["login", "calendar"],
    scopes: str,
    timezone: str = "UTC",
    units: str = "kg",
) -> RedirectResponse:
    if not get_settings().google_client_id:
        raise NotSetUp()
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    trip = Trip(purpose, state, nonce, verifier, timezone, units)
    response = RedirectResponse(authorize_url(scopes, state, nonce, verifier))
    response.set_cookie(
        TRIP_COOKIE,
        trip.pack(),
        max_age=600,
        httponly=True,
        secure=get_settings().session_cookie_secure,
        samesite="lax",  # sent when Google sends the browser back to us
        path="/",
    )
    return response


@router.get("/auth/google/callback", status_code=303)
def come_back(
    google: GoogleClient,
    accounts: Accounts,
    identity: Service,
    state: Annotated[str, Query(max_length=200)] = "",
    code: Annotated[str, Query(max_length=2000)] = "",
    trip_cookie: Annotated[str | None, Cookie(alias=TRIP_COOKIE)] = None,
    session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> RedirectResponse:
    """A person looks at this address, so a problem is a page and not JSON."""
    page, problem, token = "/login", None, None
    try:
        trip = Trip.unpack(trip_cookie)
        if trip.purpose == "calendar":
            page = "/quests/import"
        if not code or not secrets.compare_digest(trip.state, state):
            raise GoogleSaidNo()
        tokens = google.exchange(code, trip.verifier)
        client_id = get_settings().google_client_id or ""
        who = read_id_token(tokens.id_token, client_id, trip.nonce, utc_now())
        if trip.purpose == "calendar":
            user = identity.authenticate(session)
            if not tokens.refresh_token or CALENDAR_SCOPE not in tokens.scopes:
                raise CalendarRefused()
            accounts.connect_calendar(user, who, tokens.refresh_token)
        else:
            _, token, is_new = accounts.log_in(who, trip.timezone, trip.units)
            page = "/welcome" if is_new else "/today"
    except AppError as error:
        problem = error.code
    url = f"{get_settings().web_url}{page}"
    response = RedirectResponse(
        f"{url}?problem={problem}" if problem else url, status.HTTP_303_SEE_OTHER
    )
    response.delete_cookie(TRIP_COOKIE, path="/")
    if token:
        set_session_cookie(response, token)
    return response


class ConnectionsOut(BaseModel):
    google_available: bool
    google_email: str | None
    calendar_connected: bool


@router.get("/me/connections")
def connections(user: CurrentUser, accounts: Accounts) -> ConnectionsOut:
    row = accounts.connection(user)
    return ConnectionsOut(
        google_available=bool(get_settings().google_client_id),
        google_email=row.email if row else None,
        calendar_connected=bool(row and row.calendar_token),
    )


@router.post("/me/google-calendar/suggestions")
def suggest_from_google(
    user: CurrentUser,
    accounts: Accounts,
    google: GoogleClient,
    db: Annotated[Session, Depends(get_session)],
    limit: ImportLimit,
) -> list[SuggestionOut]:
    limit.enforce(str(user.id))
    now = utc_now()
    return suggestions(
        db, user, lambda: accounts.events(user, google, now, now + TWO_WEEKS)
    )


@router.delete("/me/google-calendar", status_code=status.HTTP_204_NO_CONTENT)
def disconnect(user: CurrentUser, accounts: Accounts) -> None:
    """The quests stay. Only our way into the calendar is gone."""
    accounts.disconnect_calendar(user)
