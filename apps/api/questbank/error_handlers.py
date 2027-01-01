import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from questbank.errors import AppError
from questbank.observability import request_id_var

log = logging.getLogger("questbank.errors")


def error_response(
    status: int,
    code: str,
    message: str,
    fields: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = request_id_var.get()
    error: dict[str, object] = {
        "code": code,
        "message": message,
        "request_id": request_id,
    }
    if fields:
        error["fields"] = fields
    return JSONResponse(
        {"error": error},
        status_code=status,
        headers={"X-Request-ID": request_id, **(headers or {})},
    )


def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message, headers=exc.headers)


def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
    # loc looks like ("body", "days_of_week", 0): drop "body", keep the field
    fields = {".".join(str(p) for p in e["loc"][1:]): e["msg"] for e in exc.errors()}
    return error_response(422, "validation_failed", "Check the fields below", fields)


def handle_http(request: Request, exc: HTTPException) -> JSONResponse:
    code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http")
    return error_response(exc.status_code, code, str(exc.detail))


def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    log.error("unhandled error", exc_info=exc)  # the stack trace stays in our logs
    return error_response(500, "internal_error", "Something broke on our side")


def install(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, handle_validation)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, handle_http)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, handle_unexpected)
