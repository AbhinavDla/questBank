"""Download an address that a user typed, without letting it reach our own network.

The danger is called SSRF: a link to http://169.254.169.254 would make our server
read its own cloud passwords for a stranger.
"""

import socket
from collections.abc import Callable
from ipaddress import ip_address

import httpx2

from questbank.calendars.events import BadCalendar

MAX_BYTES = 1024 * 1024
Resolve = Callable[[str], list[str]]


class BadLink(BadCalendar):
    message = "We couldn't read that calendar link"


def resolve(host: str) -> list[str]:
    return [str(info[4][0]) for info in socket.getaddrinfo(host, 443)]


def fetch_calendar(link: str, http: httpx2.Client, resolve: Resolve = resolve) -> bytes:
    try:
        url = httpx2.URL(link.strip().replace("webcal://", "https://", 1))
        if url.scheme != "https" or url.port not in (None, 443) or not url.host:
            raise BadLink()
        addresses = resolve(url.host)
        if not addresses or not all(ip_address(a).is_global for a in addresses):
            raise BadLink()
        # Connect to the address we checked. Asking DNS again could give another one.
        request = http.build_request(
            "GET",
            url.copy_with(host=addresses[0]),
            headers={"Host": url.host},
            extensions={"sni_hostname": url.host},
            timeout=5,
        )
        response = http.send(request, stream=True, follow_redirects=False)
        try:
            response.raise_for_status()
            body = b""
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    raise BadLink("That calendar is too large")
            return body
        finally:
            response.close()
    except (httpx2.HTTPError, httpx2.InvalidURL, OSError, ValueError) as error:
        raise BadLink() from error
