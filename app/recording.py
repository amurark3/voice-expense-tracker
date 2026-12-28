"""One turn of the conversation: what was said becomes saved changes, an answer or a question."""
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta

from app.answers import answer
from app.chat_context import leans, refine, with_memory
from app.chat_follow import _pot, ask, deposit, explain, follow_up, pointed
from app.chat_memory import latest
from app.chat_numbers import purchase
from app.chat_purpose import undated
from app.chat_reads import HABITS, about_habits
from app.chat_words import respond as converse, social, unsafe_input
from app.goal_request import GoalRequest, answered, is_called_off, joined, retold
from app.goal_signs import names_a_box, names_a_goal, never_mind, was_not_bought
from app.goal_talk import Step, called_off, respond, usual_since, which_box
from app.habit_words import intent
from app.i18n import strings
from app.income_book import SharedName
from app.income_talk import resume
from app.insights import for_talk
from app.interpret import Understood, interpret
from app.money_month import this_month
from app.pot_sums import first
from app.pot_talk import PotStep, _finish, agreed, follow
from app.rules import INDIA
from app.speech import NOT_WORDS, tokens
from app.store import Change, Gone
from app.wording import fit

MAX_QUESTIONS = 3
QUESTION_LASTS = timedelta(minutes=5)
REACH = timedelta(days=14)
MAX_ENTRIES = 50


NOTHING_SAVED = "Nothing was written down."
CALLED_OFF = Understood([], None, None, goal=GoalRequest("called_off"))


@dataclass(frozen=True)
class Result:
    kind: str  # saved, answered, ask, gave_up, off_topic or not_found
    question: str | None = None
    answer: str | None = None
    batch_id: int | None = None
    changes: tuple[Change, ...] = ()
    transcript: str | None = None
    habit: dict | None = None
    attempt: dict | None = None


def _is_recent(talk: dict | None, now: datetime) -> bool:
    return bool(talk) and timedelta(0) <= now - datetime.fromisoformat(talk["at"]) < QUESTION_LASTS


def _is_open(talk: dict | None, now: datetime) -> bool:
    return bool(talk and talk["question"]) and _is_recent(talk, now)


def open_question(store, list_id: int, now: datetime) -> str | None:
    talk = store.get_talk(list_id)
    return talk["question"] if _is_open(talk, now) else None


def speakable(store, list_id: int, now: datetime) -> str | None:
    """The latest answer, the open question, or both when a fixed sentence came before the reply."""
    return " ".join(filter(None, (store.last_answer(list_id), open_question(store, list_id, now)))) or None


def repeated(store, list_id: int, request_id: str) -> Result | None:
    """What this request led to before. Raises Gone when that was undone or cancelled."""
    return _read(request_id, *store.outcome(list_id, request_id))


def _read(request_id: str, result: dict | None, saved) -> Result | None:
    batch_id, changes = saved or (None, ())
    if result is None:
        return Result("saved", batch_id=batch_id, changes=tuple(changes)) if batch_id else None
    if result["kind"] == "cancelled":
        raise Gone(request_id)
    return Result(**result, batch_id=batch_id, changes=tuple(changes))


def _outcome(understood: Understood, text: str, earlier: list[dict], asked: int, now: datetime):
    """The result to keep, and the conversation that stays open."""
    result = {"kind": "saved" if understood.actions else "answered", "transcript": text}
    if understood.question is None:
        return result, None
    if asked >= MAX_QUESTIONS:
        return {**result, "kind": "gave_up"}, None
    messages = [*earlier, {"role": "user", "content": text},
                {"role": "assistant", "content": understood.question}]
    talk = {"question": understood.question, "at": now.isoformat(), "messages": messages, "asked": asked + 1,
            "which_entry": understood.which_entry, "correcting": understood.correcting,
            "doubted": sorted(understood.doubted), "proposal": understood.proposal}
    return {**result, "kind": "ask", "question": understood.question}, talk


def _ended_goal_turn(understood: Understood, step: Step, text: str, earlier: list[dict], asked: int, now: datetime):
    """The same for a turn about saving or a purchase, whose question comes from code."""
    if understood.actions:
        # They are saved now, so the conversation goes on about the goal alone.
        text_kept, earlier, asked = retold(understood.goal), [], 0
    else:
        text_kept = text
    result, talk = _outcome(replace(understood, question=step.question), text_kept, earlier, asked, now)
    if talk is None and understood.goal.kind == "afford" and not step.question:
        # No question is open, but what comes next may be about this purchase. Its price is left out, so that the one
        # they pay in the end is the only one said.
        about = [{"role": "user", "content": retold(understood.goal)}, {"role": "assistant", "content": NOTHING_SAVED}]
        return {**result, "transcript": text}, {"question": None, "at": now.isoformat(), "checked": about}
    return {**result, "transcript": text}, talk and {
        **talk, "goal": step.waiting and asdict(step.waiting), "which_entry": step.which_entry}


def _after_not_found(talk: dict | None) -> dict | None:
    """The question that stays open. One about which entry is meant is over; any other counts once more."""
    if not talk or talk.get("which_entry") or talk["asked"] >= MAX_QUESTIONS:
        return None
    return {**talk, "asked": talk["asked"] + 1}


def _waiting(talk: dict | None) -> GoalRequest | None:
    """The goal that the open question is about."""
    return GoalRequest(**talk["goal"]) if talk and talk.get("goal") else None


def _put_off(talk: dict | None) -> dict | None:
    """The conversation with our question about a goal, also when a question about a price came in between."""
    return talk if _waiting(talk) else talk and talk.get("later")


def _still_asked(talk: dict | None, now: datetime) -> dict | None:
    """Our question about a goal, which stays open when they tell of an expense first. It counts once more."""
    talk = _put_off(talk)
    if _waiting(talk) is None or talk["asked"] >= MAX_QUESTIONS:
        return None
    return {**talk, "asked": talk["asked"] + 1, "at": now.isoformat()}


def _ambiguous_box(result, entries, shown, text, talk):
    """Either interpretation of a bare removal must lead to the same question, before saving any actions."""
    remove = result.goal and result.goal.kind == "remove"
    deleted = {a.entry_id for a in result.actions if a.type == "delete"}
    if not remove and not deleted:
        return None
    for entry in entries:
        name = shown.get(entry.item, entry.item)
        if not (names_a_box(entry.item) or names_a_box(name)):
            continue
        if not remove and entry.id not in deleted:
            continue
        if remove and not deleted and talk and talk.get("which_entry") and names_a_goal(text) and not names_a_box(text):
            return None
        if not remove and tokens([text]) & {"bought", "purchase", "expense", "entry", "kharcha", "खर्चा", "खर्च"}:
            return None
        return name
    return None


def _understand(store, sarvam, list_id: int, text: str, language: str, talk: dict | None, today: date,
                checked: list[dict], for_what=False) -> Understood:
    """checked: the purchase they asked about just before, when no question is open. for_what: they answer that."""
    pots = store.pots(list_id, today)
    if fields := undated(text, for_what):
        step = _finish(dict(kind="create", fields=fields), pots, today, language)
        return Understood([], step.question, None, pot=step)
    if talk and "income" in talk:
        step = talk["income"] and resume(talk["income"], text, pots, today, language)
        if step:
            return Understood([], step.question, None, income=step)
        talk = None
    pending = talk and talk.get("pot")
    if pending:
        step = follow(pending, text, pots, today, language)
        if step:
            return Understood([], step.question, None, pot=step)
        if pending["ask"] != "name":
            talk = None
    waiting = _waiting(talk)
    if talk and talk.get("doubted") and never_mind(text) and not tokens([text]) & NOT_WORDS:
        return CALLED_OFF
    if is_called_off(text, waiting, None) or checked and was_not_bought(text):
        return CALLED_OFF
    amount = answered(text, waiting)
    if amount:
        return Understood([], None, None, goal=amount)
    # Only names that are known already, so that nothing waits for a translation.
    customs, shown = store.vocabulary(list_id, language, today - REACH)
    entries = store.entries(list_id, today - REACH, MAX_ENTRIES)
    understood = interpret(sarvam, text, language, entries,
                           customs, store.learned(list_id), talk["messages"] if talk else checked, today,
                           correcting=bool(talk and (talk.get("correcting") or talk.get("which_entry"))), shown=shown,
                           doubted=frozenset(talk.get("doubted", ()) if talk else ()), waiting=_waiting(_put_off(talk)),
                           pots=pots, pending=pending, proposal=talk.get("proposal", "") if talk else "")
    if is_called_off(text, waiting, understood.goal):
        return CALLED_OFF
    box = _ambiguous_box(understood, entries, shown, text, talk)
    if box and pots:
        return Understood([], which_box(box, language).question, None, which_entry=True)
    return replace(understood, goal=joined(waiting, understood.goal)) if understood.goal else understood


def _ended(understood: Understood, step: Step, text: str, talk: dict | None, now: datetime):
    """The result to keep, and the conversation that stays open."""
    earlier, asked = (talk["messages"], talk["asked"]) if talk else ([], 0)
    if understood.goal:
        return _ended_goal_turn(understood, step, text, earlier, asked, now)
    result, still_open = _outcome(understood, text, earlier, asked, now)
    if understood.pot:
        if step.change:
            result["kind"] = "saved"
        if still_open:
            still_open["pot"] = step.waiting
        return result, still_open
    if still_open and understood.doubted and _put_off(talk):
        still_open = {**still_open, "later": _put_off(talk)}
    before = _still_asked(talk, now) if understood.actions else None
    return ({**result, "kind": "ask", "question": before["question"]}, before) if before else (result, still_open)


def _step(store, list_id: int, goal: GoalRequest | None, language: str, today: date, details=None) -> Step:
    if goal is None:
        return Step()
    if goal.kind == "called_off":
        return called_off(language)
    if goal.kind == "remove" or goal.kind == "afford" and not goal.price:
        return respond(goal, [], language, today)
    if details is not None and goal.kind == "afford":
        details["purchase"] = purchase(goal)
    entries = store.entries_between(list_id, usual_since(today), today) if goal.kind == "afford" else []
    return respond(goal, entries, language, today, first(store.pots(list_id, today)), this_month(store, list_id, today))


def _bare_yes(talk, turns, language, hints):
    """A yes that no question can take. One that the bookkeeper asked himself goes on to the model, with the talk."""
    if talk and "pot" in talk and not talk["pot"]:  # we asked for a name and a change, so yes says nothing
        return Understood([], None, None, pot=PotStep(answer=strings(language)["habits_unchanged"]))
    if talk and "pot" in talk and talk["pot"]["ask"] not in ("date", "confirm"):
        return ask(strings(language))
    if talk:
        return None
    if turns and turns[-1]["kind"] == "ask":  # it was open too long
        return ask(strings(language))
    hints["greeting"] = "thanks"
    return Understood([], None, None, off_topic=True)


def _heard(store, sarvam, list_id, text, language, now, hints):
    last, turns, hints["revision"] = store.moment(list_id, now)
    talk = last if _is_open(last, now) else None
    checked = last["checked"] if _is_recent(last, now) and last.get("checked") else []
    today = now.astimezone(INDIA).date()

    if unsafe_input(text):
        hints["greeting"] = "blocked"
        return Understood([], None, None, off_topic=True), None, turns, today
    if greeting := social(text):
        hints["greeting"] = greeting
        # Our offer is over, so that a later yes cannot take it. What an expense still lacks may be told after it.
        still = talk if talk and not talk.keys() & {"pot", "habit", "meant"} else None
        return Understood([], None, None, off_topic=True), still, turns, today
    followup = follow_up(store, list_id, sarvam, text, language, today, turns, talk, hints)
    if followup:
        return followup, talk if isinstance(followup, str) else None, turns, today
    if talk and (talk.get("habit") or {}).get("goal_question") and undated(text, True):
        return _understand(store, sarvam, list_id, text, language, None, today, [], True), None, turns, today
    head, _, rest = text.partition(",")
    habit = agreed(head) and intent(rest, talk) or intent(text, talk)
    if habit in (None, "unclear"):
        habit = about_habits(sarvam, text, talk, turns) or habit
    if habit:
        return habit, talk, turns, today
    if agreed(text) and (bare := _bare_yes(talk, turns, language, hints)):
        return bare, talk, turns, today
    if talk and talk.get("pot") and talk["pot"]["ask"] in ("date", "entry") and not agreed(text):
        talk = None
    if talk and talk.get("habit"):
        talk = None

    def read(messages):
        return _understand(store, sarvam, list_id, text, language, talk, today, messages)

    # Half a question is read with the earlier ones at once, which saves a slow reading that could not succeed.
    if not talk and leans(text) and (total := with_memory(turns, text, read)):
        return total, None, turns, today
    first = read(checked)
    if first.goal and first.goal.kind == "set" and not first.actions and not first.lookup:
        # Wanting to save leads to where they could, and to what it is for. An amount alone sets nothing.
        return "wish", talk, turns, today
    if not talk and any(a.type != "add" and not a.said for a in first.actions):
        return pointed(store, list_id, text, today, strings(language), first, turns, language), None, turns, today
    if not talk and first.pot:
        step = deposit(store, list_id, today, language, first.pot, turns)
        first = replace(first, pot=step, question=step.question)
    return refine(first, turns if not talk else [], text, read), talk, turns, today


def _fixed(store, sarvam, list_id, request_id, version, understood, language, text, talk, today, trace, turns):
    fixed, answer = "not_found", strings(language)["not_found"]
    if understood.off_topic or understood.chat:
        fixed, answer = converse(store, list_id, sarvam, language, today, text,
                                trace[2].get("greeting"), turns, understood.off_topic)
    if fixed == "read":
        if answer in HABITS:
            return _habit(store, sarvam, list_id, request_id, version, answer, talk, text, today, trace, turns)
        read = (_pot(store, list_id, today, language, turns, "status") if answer == "pot" else
                explain(store, list_id, sarvam, language, latest(turns, "lookup")))
        return _regular(store, sarvam, list_id, text, language, request_id, trace[0], version, read, None, trace, today, turns)
    # Nothing is saved, and most questions that are open stay so.
    talk = _after_not_found(talk) if understood.not_found else talk
    result = {"kind": fixed, "transcript": text, "answer": answer,
              "question": talk and talk["question"]}
    return _read(request_id, *store.end_turn(list_id, request_id, version, result, talk, [], store.edits(list_id), day=today, trace=trace))


def _habit(store, sarvam, owner, request, version, wanted, talk, text, today, trace, turns):
    now, language, hints = trace
    if wanted in ("look", "wish"):
        # Looked up before the book is locked, so that a slow model holds up nobody.
        hints["insight"] = for_talk(sarvam, store, owner, today, language)
    hints["intent"] = wanted
    habit = (wanted, talk and (talk.get("habit") or talk.get("meant")), language, now, turns, hints)
    result = dict(kind="answered", transcript=text)
    return _read(request, *store.end_turn(owner, request, version, result, None, [], habit=habit, day=today, trace=trace))


def _which_income(store, owner, request, version, text, trace, today):
    now, language, _ = trace
    question = Understood([], strings(language)["income_which"], None, which_entry=True)
    result, talk = _outcome(question, text, [], 0, now)
    talk.update(income=None, messages=[])
    return _read(request, *store.end_turn(owner, request, version, result, talk, [], day=today, trace=trace))


def handle(store, sarvam, list_id: int, text: str, language: str, request_id: str, now: datetime,
           version: int | None = None) -> Result:
    """One turn. If the conversation is no longer at the given version, the turn was cancelled."""
    if version is None:
        version = store.talk_version(list_id)
        before = repeated(store, list_id, request_id)
        if before:
            return before
    hints = {}
    trace = now, language, hints
    understood, talk, recent, today = _heard(store, sarvam, list_id, text, language, now, hints)
    if isinstance(understood, str):
        return _habit(store, sarvam, list_id, request_id, version, understood, talk, text, today, trace, recent)
    if understood.income:
        context_income = (understood.income, language, now, talk["asked"] if talk and "income" in talk else 0)
        result = dict(kind="answered", transcript=text)
        return _read(request_id, *store.end_turn(list_id, request_id, version, result, None, [],
                                                 income=context_income, day=today, trace=trace))
    return _regular(store, sarvam, list_id, text, language, request_id, now, version, understood, talk, trace, today, recent)


def _regular(store, sarvam, list_id, text, language, request_id, now, version, understood, talk, trace, today, turns):
    if understood.chat or understood.off_topic or understood.not_found:
        return _fixed(store, sarvam, list_id, request_id, version, understood, language, text, talk, today, trace, turns)
    step = understood.pot or _step(store, list_id, understood.goal, language, today)
    result, still_open = _ended(understood, step, text, talk, now)
    if understood.goal and understood.goal.kind == "afford":
        trace[2].update(id=request_id, category=understood.goal.category)
    if understood.lookup:
        trace[2]["lookup"] = dict(start=str(understood.lookup.start), end=str(understood.lookup.end),
                                  category=understood.lookup.category, item=understood.lookup.item)
    if understood.pot and step.focus:
        trace[2]["pot"] = list(step.focus)
    if step.waiting and understood.pot and step.waiting.get("id"):
        trace[2]["pot"] = [step.waiting["id"], step.waiting.get("batch")]
    details = {}
    answers = bool(understood.lookup or step.answer)

    def said() -> tuple[str, int]:
        """The answer, and the number of edits it is based on."""
        edits = store.edits(list_id)
        # Worked out again unless it confirms a change, so that it counts everything up to now.
        goal = (step if understood.pot or step.change or step.question
                else _step(store, list_id, understood.goal, language, today, details))
        # A change that was just saved must be confirmed at once, so then only names known already are translated.
        spent = understood.lookup and answer(sarvam, store, list_id, understood.lookup, language, today,
                                             not understood.actions, details)
        if "references" in details:
            trace[2]["entries"] = details.pop("references")
        return fit([*filter(None, (goal.answer, spent))]), edits

    edits = None
    if answers and not understood.actions:
        text_said, edits = said()
        result = {**result, "answer": text_said}
    try:
        ended = store.end_turn(list_id, request_id, version, result, still_open, understood.actions, edits, step.change,
                               details=details, day=today, trace=trace)
    except SharedName:
        return _which_income(store, list_id, request_id, version, text, trace, today)
    done = _read(request_id, *ended)
    if answers and understood.actions:
        # Answered only now, so that it counts what was just saved.
        store.add_answer(list_id, request_id, version + 1, *said(), details=details)
        return repeated(store, list_id, request_id)
    return done
