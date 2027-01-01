"""Where to look, and when two links are the same link."""

from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


@dataclass(frozen=True)
class Source:
    name: str
    about: str
    url: str
    roles: tuple[str, ...] = ()  # empty: good for everybody


SOURCES = (
    Source(
        "LinkedIn Jobs",
        "The biggest list. Filter by Internship",
        "https://www.linkedin.com/jobs/",
    ),
    Source(
        "Handshake", "Only students, through your school", "https://joinhandshake.com/"
    ),
    Source("Indeed", "Many small and local companies", "https://www.indeed.com/"),
    Source(
        "Simplify",
        "Tech internships, with the same form filled in for you",
        "https://simplify.jobs/",
        ("software", "data"),
    ),
    Source(
        "Work at a Startup",
        "Young companies backed by Y Combinator",
        "https://www.workatastartup.com/",
        ("software", "data", "design"),
    ),
    Source(
        "Wellfound",
        "Startups that show the pay",
        "https://wellfound.com/jobs",
        ("software", "data", "design"),
    ),
    Source("USAJOBS", "Internships in the US government", "https://www.usajobs.gov/"),
    Source(
        "Dribbble Jobs",
        "Design roles, where your portfolio counts",
        "https://dribbble.com/jobs",
        ("design",),
    ),
)

_TRACKING = ("utm_", "ref", "source", "gclid", "fbclid", "trk")


class BadLink(ValueError):
    pass


def clean_url(text: str) -> str:
    """The same posting, written one way, so a double is really a double."""
    try:
        parts = urlsplit(text.strip())
        host = parts.hostname  # lower case already, and without a password
        port = parts.port
    except ValueError as error:
        raise BadLink() from error
    if parts.scheme not in ("http", "https") or not host or "." not in host:
        raise BadLink()
    kept = [
        (name, value)
        for name, value in parse_qsl(parts.query)
        if not name.lower().startswith(_TRACKING)
    ]
    place = f"{host}:{port}" if port else host
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme, place, path, urlencode(sorted(kept)), ""))


def target_reached(total: int, target: int, today_done: bool) -> bool:
    """Once today's task is done, a makeup needs as many again."""
    return total >= target * (2 if today_done else 1)
