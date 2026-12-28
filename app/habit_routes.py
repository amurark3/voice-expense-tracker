"""Habits belong to the guest's own book. The example never opens a book."""
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Request as HttpRequest
from pydantic import AfterValidator, BaseModel, StrictBool, StrictInt

from app.caller import Anyone, Visitor
from app.habit_nudges import seen
from app.errors import ApiError
from app.habits import example, example_book, page
from app.entries import week_data
from app.habit_tries import by_date, evaluate, current, put, show, start, update
from app.i18n import strings
from app.insight_swaps import swaps
from app.insights import Found, built, find, rules, shown
from app.limits import count, count_with
from app.pot_sums import first
from app.routes import Amount, Id, Name, RequestId, _offered
from app.rules import InvalidAction
from app.views import changes_view, ok

router = APIRouter(prefix="/api/habits")


@router.get("")
def habits(caller: Visitor):
    pots, entries, tries, prefs = caller.store.week_data(caller.list_id, caller.today-timedelta(99), caller.today)
    return ok(page(entries, pots, caller.today, caller.language, tries, prefs))


@router.get("/example")
def sample(language: Annotated[str, AfterValidator(_offered)] = "en-IN"):
    return ok(example(language))


def _insights_view(found, findings, language):
    return ok(dict(insights=shown(found.insights, findings, language), swaps=swaps(found.insights, findings, language), ready=found.ready))


def _sample_insights(language):
    book = example_book(language)
    findings, _ = rules(book.entries, book.today)
    return _insights_view(Found(built(book.claims, book.entries, findings, book.today)), findings, language)


@router.get("/insights")
def insights(request: HttpRequest, caller: Anyone, example: bool = False,
             language: Annotated[str, AfterValidator(_offered)] = "en-IN"):
    """The swaps of the rules come even while a model is busy or down. The example asks none."""
    if example:
        return _sample_insights(language)
    if caller.list_id is None:
        raise ApiError("no_visitor")
    today, owner = caller.today, caller.list_id
    entries = caller.store.entries_between(owner, today-timedelta(99), today)
    try:
        with request.app.state.work.one("insights", owner):
            found = find(caller.sarvam, caller.store, owner, entries, today, caller.language,
                         allow=lambda: count(caller, "insights", caller.settings.insights_per_day))
    except ApiError:  # busy, or enough for today
        found = Found(ready=False)
    return _insights_view(found, rules(entries, today)[0], caller.language)


class Request(BaseModel, extra="forbid"):
    request_id: RequestId


class Try(Request):
    finding: RequestId
    limit: StrictInt | None = None


class Limit(BaseModel, extra="forbid"):
    limit: StrictInt


class Answer(BaseModel, extra="forbid"):
    answer: Literal["kept", "missed"]


def _change(caller, number=None, **fields):
    owner, today = caller.list_id, caller.today
    with caller.store._change(owner) as db:
        pots, entries, tries, prefs = week_data(db, owner, today-timedelta(99), today)
        days = by_date(entries)
        if not any(t["request"] == fields.get("request") for t in tries):
            count_with(db, caller, "edit", caller.settings.edits_per_day)
        if number is None:
            attempt = start(db, owner, today, entries, tries, **fields)
        else:
            attempt = update(db, owner, today, current(tries, number), days, **fields)
        return ok(show(attempt, days, today, strings(caller.language), first(pots), prefs))


@router.post("/tries")
def begin(caller: Visitor, body: Try):
    if body.limit is None and "limit" in body.model_fields_set:
        raise InvalidAction("limit")
    return _change(caller, finding=body.finding, request=body.request_id, limit=body.limit)


@router.patch("/tries/{id}")
def patch(caller: Visitor, id: Id, body: Limit | Answer):
    return _change(caller, id, **body.model_dump())


@router.delete("/tries/{id}")
def stop(caller: Visitor, id: Id):
    return _change(caller, id, answer="stopped")


class Deposit(Request):
    expected_goal: StrictInt | None = None
    expected_saved: Amount | None = None


class NewPot(Deposit):
    name: Name
    target: Amount
    icon: str


@router.post("/tries/{id}/put")
def deposit(caller: Visitor, id: Id, body: Deposit | NewPot):
    fields = body.model_dump(exclude={"request_id", "expected_goal", "expected_saved"})
    return ok(changes_view(*put(caller, id, body.request_id, fields, body.expected_goal, body.expected_saved)))


class Preferences(BaseModel, extra="forbid"):
    nudges: StrictBool


class Dismiss(BaseModel, extra="forbid"):
    ask_goal: StrictBool


def _dismiss(caller):
    owner, today = caller.list_id, caller.today
    with caller.store._change(owner) as db:
        count_with(db, caller, "edit", caller.settings.edits_per_day)
        _, entries, tries, _ = week_data(db, owner, today-timedelta(99), today)
        days = by_date(entries)
        last = next((t["id"] for t in tries if evaluate(t, days, today)[0] == "kept"), 0)
        db.execute("INSERT INTO habit_prompts(list_id,dismissed,kept_id) VALUES(?,?,?) ON CONFLICT(list_id)"
                   " DO UPDATE SET dismissed=excluded.dismissed, kept_id=excluded.kept_id", (owner, str(today), last))


@router.patch("")
def preferences(caller: Visitor, body: Preferences | Dismiss):
    if isinstance(body, Dismiss):
        if body.ask_goal:
            raise InvalidAction("dismiss")
        _dismiss(caller)
        return ok(body.model_dump())
    with caller.store._change(caller.list_id) as db:
        count_with(db, caller, "edit", caller.settings.edits_per_day)
        db.execute("INSERT INTO habit_nudges(list_id,enabled) VALUES(?,?)"
                   " ON CONFLICT(list_id) DO UPDATE SET enabled=excluded.enabled", (caller.list_id, int(body.nudges)))
    return ok(body.model_dump())


@router.post("/nudges/{id}/seen")
def acknowledge(caller: Visitor, id: str):
    seen(caller, id)
    return ok(None)
