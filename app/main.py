"""Puts the app together: the API, the page and the checks around both."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from app.bill_routes import router as bills
from app.caller import renew_token
from app.chat import router as chat
from app.config import Settings
from app.errors import add_error_handlers
from app.guard import Guard
from app.habit_routes import router as habits
from app.metered import Metered
from app.money_save import router as money
from app.routes import router
from app.phone_files import router as phone_files
from app.pot_routes import router as pots
from app.signing_in import router as signing_in
from app.speaking import router as speaking
from app.statement_routes import router as statements
from app.supabase import connect
from app.turns import Work

STATIC = Path(__file__).parent / "static"
# FastAPI's own telemetry would record error messages and request bodies.
NO_TELEMETRY = {"tracing": False, "metrics": False, "logs": False, "operation_spans": False, "auto_configure": False}

# Every page of the book has its own address: PATHS in address.js.
PAGES = ("/", "/habits", "/goals", "/talk", "/week", "/month", "/coming-soon")


def page(request: Request) -> Response:
    moved_to = request.app.state.settings.moved_to
    if moved_to:  # not for ever, so that no browser remembers it if we come back
        return RedirectResponse(moved_to, 307)
    response = FileResponse(STATIC / "index.html")
    renew_token(request, response)
    return response


def create_app(settings: Settings, store, sarvam, performer=None) -> FastAPI:
    app = FastAPI(openapi_url=None, telemetry=NO_TELEMETRY)
    app.state.settings, app.state.store = settings, store
    app.state.sarvam = Metered(sarvam, store, settings.sarvam_calls_per_day)
    app.state.performer = performer
    app.state.supabase = connect(settings)
    app.state.work = Work()
    add_error_handlers(app)
    app.add_middleware(Guard, https=settings.secure_cookie)
    app.include_router(router)
    app.include_router(chat)
    app.include_router(pots)
    app.include_router(habits)
    app.include_router(bills)
    app.include_router(statements)
    app.include_router(money)
    app.include_router(speaking)
    app.include_router(signing_in)
    app.include_router(phone_files)
    for path in PAGES:
        app.add_api_route(path, page, methods=["GET", "HEAD"])
    app.mount("/static", StaticFiles(directory=STATIC))
    return app
