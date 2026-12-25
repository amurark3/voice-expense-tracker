"""Who is calling, from their cookie."""
from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated

from fastapi import Depends, Request

from app.config import Settings
from app.errors import ApiError
from app.limits import client_network

COOKIE = "expenses"


@dataclass(frozen=True)
class Caller:
    settings: Settings
    store: object
    sarvam: object
    network: str
    now: datetime  # when the request arrived
    list_id: int | None
    language: str | None
    token: str

    @property
    def today(self) -> date:
        return self.now.date()


def anyone(request: Request) -> Caller:
    state = request.app.state
    token = request.cookies.get(COOKIE, "")
    known = state.store.visitor(token)
    list_id, language = known or (None, None)
    return Caller(state.settings, state.store, state.sarvam,
                  client_network(request, state.settings.trust_proxy), request.state.arrived,
                  list_id, language, token)


Anyone = Annotated[Caller, Depends(anyone)]


def visitor(caller: Anyone) -> Caller:
    if caller.list_id is None:
        raise ApiError("no_visitor")
    return caller


Visitor = Annotated[Caller, Depends(visitor)]
