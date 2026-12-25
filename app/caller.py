"""Who is calling, from their cookie."""
from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated

from fastapi import Depends, Request, Response

from app.config import Settings
from app.errors import ApiError
from app.limits import client_network

COOKIE = "expenses"
COOKIE_SECONDS = 400 * 24 * 60 * 60  # the longest browsers allow


@dataclass(frozen=True)
class Caller:
    settings: Settings
    store: object
    sarvam: object
    supabase: object | None  # None when sign-in is off
    network: str
    now: datetime  # when the request arrived
    list_id: int | None
    language: str | None
    account: str | None
    token: str

    @property
    def signed_in(self) -> bool:
        return self.account is not None

    @property
    def today(self) -> date:
        return self.now.date()


def _cookie(caller: Caller) -> dict:
    return {"key": COOKIE, "httponly": True, "samesite": "lax", "secure": caller.settings.secure_cookie}


def keep_token(response: Response, caller: Caller, token: str) -> None:
    """Set again on every visit, so that a list in use never expires."""
    response.set_cookie(value=token, max_age=COOKIE_SECONDS, **_cookie(caller))


def forget_token(response: Response, caller: Caller) -> None:
    response.delete_cookie(**_cookie(caller))


def anyone(request: Request) -> Caller:
    state = request.app.state
    token = request.cookies.get(COOKIE, "")
    list_id, language, account = state.store.visitor(token) or (None, None, None)
    return Caller(state.settings, state.store, state.sarvam, state.supabase,
                  client_network(request, state.settings.trust_proxy), request.state.arrived,
                  list_id, language, account, token)


Anyone = Annotated[Caller, Depends(anyone)]


def visitor(caller: Anyone) -> Caller:
    if caller.list_id is None:
        raise ApiError("no_visitor")
    return caller


Visitor = Annotated[Caller, Depends(visitor)]
