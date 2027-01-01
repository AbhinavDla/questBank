class AppError(Exception):
    """An error the API turns into {"error": {"code": ..., "message": ...}}."""

    status_code = 400
    code = "bad_request"
    message = "Something went wrong"

    def __init__(
        self, message: str | None = None, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(message or self.message)
        if message is not None:
            self.message = message
        self.headers = headers


class NotAuthenticated(AppError):
    status_code = 401
    code = "not_authenticated"
    message = "Log in to continue"


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"
    message = "You can't do that"


class NotFound(AppError):
    status_code = 404
    code = "not_found"
    message = "Not found"


class Conflict(AppError):
    status_code = 409
    code = "conflict"
    message = "That conflicts with the current state"


class TooManyAttempts(AppError):
    status_code = 429
    code = "too_many_attempts"
    message = "Too many attempts. Try again later"
