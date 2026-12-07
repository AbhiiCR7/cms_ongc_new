"""Every error leaves the API in the same shape:
{"error": {"code", "message", "details"?, "request_id"}}.

request_id is also sent as the X-Request-ID header and written to the server log,
so a report from a user can be matched with what the server saw."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.exceptions import HTTPException

log = logging.getLogger("smartdesk")


class ApiError(Exception):
    def __init__(
        self, status: int, code: str, message: str, details: list[dict[str, str]] | None = None
    ):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.details = details


def request_id_of(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def error_response(
    request: Request, status: int, code: str, message: str, **extra
) -> JSONResponse:
    body = {"code": code, "message": message, **extra, "request_id": request_id_of(request)}
    headers = {"X-Request-ID": body["request_id"]} if body["request_id"] else None
    return JSONResponse(status_code=status, content={"error": body}, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    def api_error(request: Request, error: ApiError):
        extra = {"details": error.details} if error.details else {}
        return error_response(request, error.status, error.code, error.message, **extra)

    @app.exception_handler(HTTPException)
    def http_error(request: Request, error: HTTPException):
        code = "not_found" if error.status_code == 404 else "request_error"
        return error_response(request, error.status_code, code, str(error.detail))

    @app.exception_handler(RequestValidationError)
    def invalid_input(request: Request, error: RequestValidationError):
        # Only field names and messages: never echo what was typed (passwords).
        details = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]}
            for e in error.errors()
        ]
        return error_response(
            request, 422, "invalid_input", "Check the highlighted fields.", details=details
        )

    @app.exception_handler(OperationalError)
    def database_down(request: Request, error: OperationalError):
        log.error("[%s] database error: %s", request_id_of(request), type(error.orig).__name__)
        return error_response(
            request, 503, "database_unavailable", "The database is not reachable."
        )

    @app.exception_handler(PoolTimeout)
    def server_busy(request: Request, error: PoolTimeout):
        # Every database connection is in use: say so quickly instead of hanging.
        log.warning("[%s] no free database connection", request_id_of(request))
        response = error_response(
            request, 503, "server_busy", "The server is busy. Please try again in a moment."
        )
        response.headers["Retry-After"] = "5"
        return response

    @app.exception_handler(Exception)
    def unexpected(request: Request, error: Exception):
        # Details stay in the log; the user only gets the request id to quote.
        log.error("[%s] unexpected error", request_id_of(request), exc_info=error)
        return error_response(request, 500, "server_error", "Something went wrong on the server.")
