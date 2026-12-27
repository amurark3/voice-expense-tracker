"""Habits belong to the guest's own book. The example never opens a book."""
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter
from pydantic import AfterValidator

from app.caller import Visitor
from app.habits import example, page
from app.routes import _offered
from app.views import ok

router = APIRouter(prefix="/api/habits")


@router.get("")
def habits(caller: Visitor):
    pots, entries = caller.store.week_data(caller.list_id, caller.today-timedelta(99), caller.today)
    return ok(page(entries, pots, caller.today, caller.language))


@router.get("/example")
def sample(language: Annotated[str, AfterValidator(_offered)] = "en-IN"):
    return ok(example(language))
