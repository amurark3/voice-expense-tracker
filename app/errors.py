"""Every failure becomes the same reply shape, with a code the page translates."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.interpret import NotUnderstood
from app.metered import CallsUsedUp
from app.rules import InvalidAction
from app.sarvam import SarvamUnavailable
from app.store import Gone, Unavailable, UndoConflict

log = logging.getLogger("expenses")

STATUS = {"no_visitor": 401, "bad_login": 401, "forbidden": 403, "confirm_email": 403, "not_found": 404,
          "undo_conflict": 409, "busy": 409, "email_taken": 409, "too_large": 413, "bad_audio": 415,
          "not_heard": 422, "not_understood": 422, "invalid": 422, "weak_password": 422, "goal_too_big": 422, "limit": 429,
          "unavailable": 503}
CODES = {Gone: "not_found", UndoConflict: "undo_conflict", InvalidAction: "invalid",
         RequestValidationError: "invalid", NotUnderstood: "not_understood",
         CallsUsedUp: "limit", SarvamUnavailable: "unavailable",
         Unavailable: "unavailable"}


class ApiError(HTTPException):
    """An HTTPException, because FastAPI replaces any other error raised while it reads a body."""

    def __init__(self, code: str):
        super().__init__(STATUS[code])
        self.code = code


def failure(code: str, status: int | None = None) -> JSONResponse:
    return JSONResponse({"success": False, "data": None, "error": {"code": code}}, status or STATUS[code])


def log_failure(scope, error: Exception) -> None:
    """Type and route only: the message may hold what someone said."""
    route = getattr(scope.get("route"), "path", "unknown route")
    log.error("%s on %s", type(error).__name__, route)


def _http(request: Request, error: HTTPException) -> JSONResponse:
    if isinstance(error, ApiError):
        return failure(error.code)
    if error.status_code == 404:
        return failure("not_found")
    return failure("invalid", 422 if error.status_code == 400 else error.status_code)


def _known(request: Request, error: Exception) -> JSONResponse:
    if isinstance(error, (SarvamUnavailable, Unavailable)):
        log_failure(request.scope, error)
    return failure(next(code for kind, code in CODES.items() if isinstance(error, kind)))


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, _http)
    for kind in CODES:
        app.add_exception_handler(kind, _known)
