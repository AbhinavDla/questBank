from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from questbank.error_handlers import error_response

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
HEADERS = {
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Cache-Control": "no-store",
}


def security_middleware(
    allowed_origins: set[str],
) -> Callable[[Request, Callable[[Request], Awaitable[Response]]], Awaitable[Response]]:
    async def middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        origin = request.headers.get("origin")
        # Browsers always send Origin on cross-site writes. curl and our tests
        # send none, and they carry no victim's cookie, so a missing one is fine.
        if (
            request.method not in SAFE_METHODS
            and origin is not None
            and origin not in allowed_origins
        ):
            response: Response = error_response(
                403, "bad_origin", "This request came from another site"
            )
        else:
            response = await call_next(request)
        for name, value in HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    return middleware
