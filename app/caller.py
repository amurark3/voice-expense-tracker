"""Who is calling, from their cookie."""
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.config import Settings
from app.errors import ApiError
from app.limits import client_address

COOKIE = "expenses"


@dataclass(frozen=True)
class Caller:
    settings: Settings
    store: object
    sarvam: object
    address: str
    list_id: int | None
    language: str | None


def anyone(request: Request) -> Caller:
    state = request.app.state
    known = state.store.visitor(request.cookies.get(COOKIE, ""))
    list_id, language = known or (None, None)
    return Caller(state.settings, state.store, state.sarvam,
                  client_address(request, state.settings.trust_proxy), list_id, language)


Anyone = Annotated[Caller, Depends(anyone)]


def visitor(caller: Anyone) -> Caller:
    if caller.list_id is None:
        raise ApiError("no_visitor")
    return caller


Visitor = Annotated[Caller, Depends(visitor)]
