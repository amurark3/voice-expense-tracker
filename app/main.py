"""Puts the app together: the API, the page and the checks around both."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings
from app.errors import add_error_handlers
from app.guard import Guard
from app.routes import router
from app.turns import Turns

STATIC = Path(__file__).parent / "static"
# FastAPI's own telemetry would record error messages and request bodies.
NO_TELEMETRY = {"tracing": False, "metrics": False, "logs": False, "operation_spans": False, "auto_configure": False}


def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


def create_app(settings: Settings, store, sarvam) -> FastAPI:
    app = FastAPI(openapi_url=None, telemetry=NO_TELEMETRY)
    app.state.settings, app.state.store, app.state.sarvam = settings, store, sarvam
    app.state.turns = Turns()
    add_error_handlers(app)
    app.add_middleware(Guard)
    app.include_router(router)
    app.add_api_route("/", page, methods=["GET"])
    app.mount("/static", StaticFiles(directory=STATIC))
    return app
