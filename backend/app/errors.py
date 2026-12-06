"""Every error leaves the API in the same shape: {"error": {"code", "message"}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

log = logging.getLogger("smartdesk")


class ApiError(Exception):
    def __init__(
        self, status: int, code: str, message: str, details: list[dict[str, str]] | None = None
    ):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.details = details


def error_response(status: int, code: str, message: str, **extra) -> JSONResponse:
    return JSONResponse(
        status_code=status, content={"error": {"code": code, "message": message, **extra}}
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    def api_error(_: Request, error: ApiError):
        extra = {"details": error.details} if error.details else {}
        return error_response(error.status, error.code, error.message, **extra)

    @app.exception_handler(HTTPException)
    def http_error(_: Request, error: HTTPException):
        code = "not_found" if error.status_code == 404 else "request_error"
        return error_response(error.status_code, code, str(error.detail))

    @app.exception_handler(RequestValidationError)
    def invalid_input(_: Request, error: RequestValidationError):
        # Only field names and messages: never echo what was typed (passwords).
        details = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]}
            for e in error.errors()
        ]
        return error_response(422, "invalid_input", "Check the highlighted fields.", details=details)

    @app.exception_handler(OperationalError)
    def database_down(_: Request, error: OperationalError):
        log.error("database error: %s", type(error.orig).__name__)
        return error_response(503, "database_unavailable", "The database is not reachable.")
