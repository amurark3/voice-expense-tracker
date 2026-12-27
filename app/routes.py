"""The API. Plain functions, so that Sarvam and the database never hold up the event loop."""
import hashlib
import json
from collections.abc import Callable
from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Path, Query, Request, Response, UploadFile
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.caller import Anyone, Caller, Visitor, keep_token
from app.equivalents import MAX_ASKED, learn_names
from app.errors import ApiError
from app.goal_page import goal_view, planned_change, purchase_check
from app.goal_talk import current_purchase, note
from app.goals import GoalChange
from app.habit_nudges import with_nudge
from app.i18n import LANGUAGES
from app.limits import count, count_by_hand, count_new_visitor
from app.month import month_view
from app.pay import apply_payment, is_payment
from app.pot_page import page as pots_page
from app.recording import open_question
from app.rules import CATEGORIES, MAX_ITEM, OTHER, Action, validate
from app.sarvam import AUDIO_TYPES
from app.shop_words import category
from app.store import Entry
from app.turns import Work, take_turn
from app.views import changes_view, names_view, noted, ok, result_view, week_view

router = APIRouter(prefix="/api")
MAX_TYPED = 500
MONTH = r"^[0-9]{4}-[0-9]{2}$"


def _offered(code: str) -> str:
    if code not in LANGUAGES:
        raise ValueError("language")
    return code


Id = Annotated[int, Path(ge=1, lt=2 ** 63)]
# Postgres cannot store a zero character.
RequestId = Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r"^[^\x00]+$")]
Name = Annotated[str, StringConstraints(min_length=1, max_length=MAX_ITEM, pattern=r"^[^\x00]+$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TYPED)]
Amount = Annotated[float, Field(strict=True)]


class Language(BaseModel):
    language: Annotated[str, AfterValidator(_offered)]
    clear_talk: bool = False


class Sentence(BaseModel):
    text: Text
    request_id: RequestId


class Names(BaseModel):
    names: Annotated[list[Name], Field(min_length=1, max_length=MAX_ASKED)]


class NewEntry(BaseModel):
    request_id: RequestId
    item: Text
    amount: Amount
    category: Text | None = None
    date: str | None = None


class NewGoal(BaseModel):
    request_id: RequestId
    saving: Amount
    money: Amount | None = None  # may be left out to change only the amount to save
    fresh: bool = False  # count from now on, also when the money is the same as before


class Purchase(BaseModel):
    amount: Amount
    thing: Text | None = None
    category: Text | None = None


class Edit(BaseModel):
    request_id: RequestId
    item: Text | None = None
    amount: Amount | None = None
    category: Text | None = None
    date: str | None = None


def _work(request: Request) -> Work:
    return request.app.state.work


Working = Annotated[Work, Depends(_work)]


@router.get("/week")
def week(caller: Anyone):
    question = None
    if caller.list_id is not None:
        question = open_question(caller.store, caller.list_id, caller.now)
    pots, recent, shown = week_view(caller.store, caller.list_id, caller.language, question, caller.today)
    # The cover shows how full the gullak is, or the invitation to start one.
    savings = goal_view(caller.store.goal(caller.list_id), caller.language, caller.today) if caller.language else None
    goals = pots_page(caller, savings, pots, recent) if caller.language else None
    return ok({**shown, "goals": goals, "savings": savings, "sign_in": caller.supabase is not None, "signed_in": caller.signed_in})


@router.get("/month")
def month(caller: Visitor, month: Annotated[str | None, Query(pattern=MONTH)] = None):
    return ok(month_view(caller.store, caller.list_id, month, caller.today, caller.language))


@router.post("/names")
def names(work: Working, caller: Visitor, body: Names):
    """How names on this list are shown in its language. The page asks only after it has shown them as they are."""
    used = caller.store.used_names(caller.list_id, body.names)
    with work.one("names", caller.list_id):
        learn_names(caller.sarvam, caller.store, caller.list_id, caller.language, used,
                    allow=lambda: count(caller, "names", caller.settings.names_per_day))
    return ok(names_view(caller.language, caller.store.shown_names(caller.list_id, caller.language, used)))


@router.put("/settings")
def settings(body: Language, caller: Anyone, response: Response):
    token = caller.token
    if caller.list_id is None:
        count_new_visitor(caller)
        if caller.signed_in:
            caller.store.start_list(caller.account, body.language)
        else:
            token, _ = caller.store.create_visitor(body.language)
    else:
        caller.store.set_language(caller.list_id, body.language, body.clear_talk)
    keep_token(response, caller, token)
    return ok({"language": body.language})


def _with_note(caller: Caller, view: dict) -> dict:
    if not view["changes"]:
        return view
    return with_nudge(caller, noted(view, note(caller.store.goal(caller.list_id), caller.today)))


def _turn(work: Work, caller: Caller, request_id: str, hear: Callable[[], str]) -> dict:
    with current_purchase() as purchase:
        result = result_view(take_turn(work, caller, request_id, hear))
    # Mixed requests keep their full answer and their Undo on the ordinary slip.
    if purchase and result["kind"] == "answered" and result["answer"] == purchase["answer"]:
        result["purchase"] = purchase["order"]
        result = with_nudge(caller, result, purchase["order"])
    return ok(_with_note(caller, result))


@router.post("/recordings")
def recordings(work: Working, caller: Visitor, audio: UploadFile, request_id: Annotated[RequestId, Form()]):
    sound = audio.file.read()
    kind = (audio.content_type or "").split(";")[0].strip().lower()
    # Checked before anything is counted.
    if not sound or kind not in AUDIO_TYPES:
        raise ApiError("bad_audio")

    def hear() -> str:
        try:
            return caller.sarvam.listen(sound, kind, caller.language).text
        except ValueError:
            raise ApiError("bad_audio") from None

    return _turn(work, caller, request_id, hear)


@router.post("/sentences")
def sentences(work: Working, caller: Visitor, body: Sentence):
    return _turn(work, caller, body.request_id, lambda: body.text)


@router.post("/entries")
def add(caller: Visitor, body: NewEntry):
    """Works without Sarvam."""
    [action] = _validated(caller, {**_fields(body), "type": "add"})
    if body.category is None:
        learned = caller.store.learned(caller.list_id)
        known = category(action.item, learned) if is_payment(body.request_id) else learned.get(action.item.casefold())
        action = replace(action, category=known or OTHER)
    if is_payment(body.request_id):
        return ok(_with_note(caller, changes_view(*apply_payment(caller, action, body.request_id))))
    done = caller.store.batch(caller.list_id, body.request_id)
    if done is None:
        count_by_hand(caller, "by_hand", caller.settings.by_hand_per_day)
        done = caller.store.apply(caller.list_id, [action], body.request_id)
    return ok(_with_note(caller, changes_view(*done)))


def _fields(body: NewEntry | Edit) -> dict:
    return {**body.model_dump(exclude={"request_id"}), "user_named_category": body.category is not None}


def _validated(caller: Caller, raw: dict) -> list[Action]:
    category, customs, shown = raw.get("category"), [], {}
    if category and category not in CATEGORIES:
        customs = caller.store.customs(caller.list_id)
        shown = caller.store.shown_names(caller.list_id, caller.language, customs)
    return validate([raw], {raw.get("entry_id")}, customs, caller.today, shown)


def _typed_names(caller: Caller, action: Action) -> list[str]:
    """The names typed as a correction. They are right for this page, so no translation may take their place."""
    typed = [action.item] if action.item else []
    if action.category and action.category not in CATEGORIES:
        # One that was there already may only have been picked, under the name the page gives it.
        typed += [] if action.category in caller.store.customs(caller.list_id) else [action.category]
    return typed


def _keep_wording(caller: Caller, typed: list[str]) -> None:
    caller.store.choose_names(caller.list_id, caller.language, typed, int(caller.now.timestamp()))


def _changes_nothing(action: Action, entry: Entry) -> bool:
    wanted = ((action.item, entry.item), (action.amount_paise, entry.amount_paise), (action.day, entry.day),
              (action.category, entry.category))
    # Picking the category the app had guessed makes it the user's own choice.
    return (action.type == "change" and all(new in (None, old) for new, old in wanted)
            and (action.category is None or entry.by_user))


def _edit(caller: Caller, raw: dict, request_id: str) -> dict:
    [action] = _validated(caller, raw)
    done = caller.store.batch(caller.list_id, request_id)
    if done is None:
        entry = caller.store.entry(caller.list_id, action.entry_id)
        typed = _typed_names(caller, action)
        if _changes_nothing(action, entry):
            _keep_wording(caller, typed)
            return ok(changes_view(None, ()))
        count_by_hand(caller, "edit", caller.settings.edits_per_day)
        done = caller.store.apply(caller.list_id, [action], request_id)
        _keep_wording(caller, typed)
    return ok(_with_note(caller, changes_view(*done)))


@router.patch("/entries/{entry_id}")
def edit(entry_id: Id, caller: Visitor, body: Edit):
    return _edit(caller, {**_fields(body), "type": "change", "entry_id": entry_id}, body.request_id)


@router.delete("/entries/{entry_id}")
def delete(entry_id: Id, caller: Visitor, request_id: Annotated[RequestId, Query()]):
    return _edit(caller, {"type": "delete", "entry_id": entry_id}, request_id)


@router.get("/goal")
def goal(caller: Visitor):
    return ok(goal_view(caller.store.goal(caller.list_id), caller.language, caller.today))


def check_purchase(caller: Visitor, body: Purchase) -> dict:
    edits = caller.store.edits(caller.list_id)
    result = purchase_check(caller.store, caller.list_id, caller.language, caller.today, body.amount, body.thing,
                            body.category)
    shown = {**result, "today": caller.today.isoformat(), "language": caller.language}
    # Even an edit that leaves the same totals can change which category the book remembers.
    version = json.dumps([edits, shown], sort_keys=True).encode()
    return {**shown, "id": hashlib.sha256(version).hexdigest()[:16]}


Checked = Annotated[dict, Depends(check_purchase)]


@router.post("/goal/check")
def goal_check(checked: Checked, caller: Visitor, body: Purchase):
    """Whether a purchase fits the goal, worked out without a model. It writes nothing."""
    return ok(with_nudge(caller, checked, body.model_dump()) if body.thing else checked)


def _change_goal(caller: Caller, request_id: str, work_out: Callable[[], GoalChange | None]) -> dict:
    """work_out() gives the change, or None when everything is as it should be."""
    done = caller.store.batch(caller.list_id, request_id)
    if done is None:
        change = work_out()
        if change is None:
            return ok(changes_view(None, ()))
        count_by_hand(caller, "edit", caller.settings.edits_per_day)
        done = caller.store.apply(caller.list_id, [], request_id, change)
    return ok(changes_view(*done))


@router.put("/goal")
def set_goal(caller: Visitor, body: NewGoal):
    """Works without Sarvam, like the form for expenses."""
    return _change_goal(caller, body.request_id, lambda: planned_change(
        caller.store.goal(caller.list_id), body.saving, body.money, caller.today, body.fresh))


@router.delete("/goal")
def remove_goal(caller: Visitor, request_id: Annotated[RequestId, Query()]):
    return _change_goal(caller, request_id, lambda: GoalChange(caller.today) if caller.store.goal(caller.list_id) else None)


@router.post("/batches/{batch_id}/undo")
def undo(batch_id: Id, caller: Visitor):
    caller.store.undo(caller.list_id, batch_id)
    return ok(None)


@router.delete("/talk")
def cancel(caller: Visitor):
    caller.store.clear_talk(caller.list_id)
    return ok(None)
