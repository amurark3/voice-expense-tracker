"""Turns what was said into proposed actions, a question to ask, or a lookup."""
import json
import time
from dataclasses import replace
from datetime import date

from app.checks import UNSAID_PRICE, doubts, otherwise_read, refusal, unsaid
from app.goal_parts import goal_date, separate
from app.goal_request import GoalRequest, beside, goal_doubt, only_said
from app.goal_signs import names_a_goal
from app.goal_words import NOT_CLEAR, ONLY_PLANNED
from app.instructions import (  # noqa: F401
    ABOUT_EXPENSE, ASKS, CLEARLY_CORRECTION, CORRECTION, LANGUAGE_NAMES, MAYBE_CORRECTION, NAMES_ONLY,
    HEARD, NEWEST, NOT_ASKING, NOT_CORRECTION, NOT_HEARD, ONLY_POINTS, QUESTION_SCHEMA, SCHEMA, SURELY_NOT, amount_questions,
    entry_questions, instructions, named_question)
from app.income_words import HOW_MUCH
from app.metered import CallsUsedUp
from app.not_there import missing_doubt
from app.names import find_name, only_corrects
from app.questions import clean_question
from app.reply import NOT_FOUND, OFF_TOPIC, Lookup, Understood, parse as read_reply
from app.rules import Action
from app.sarvam import BACKUP_MODEL, DECIDE_SECONDS, MAIN_MODEL, SarvamUnavailable
from app.speech import Speech, entry_line, exact, spoken_numbers
from app.store import Entry
from app.wording import plain
from app.which import (
    MAX_QUESTIONS, Doubt, answered, entry_doubt, listed_names, named_too, new_or_not, questions, targets)

ATTEMPTS = 2
MAX_CALLS = 3
DEADLINE_SECONDS = 20
# The main model usually takes about 1 s, so after 3 s the backup is the quicker way to an answer.
MAIN_SECONDS = 3
BACKUP_SECONDS = 6
BACKUP_NEEDS = 5
# Once the checks have taken this long, no other is started: an answer is better than a longer wait.
CHECKING_SECONDS = 2


class NotUnderstood(Exception):
    """The model gave nothing usable, even after a retry."""


ALTERING = ("Check before they are told that you only do expenses. They seem to ask to change or remove something. If it could "
            'be an expense, whatever it is and whether it is in the list or not, it is on topic: act on the listed entry '
            'they mean, or else reply "not_found". Repeat "off_topic" only if it is clearly no expense.')
TELLING = ("They seem to tell that they bought or paid for something, and not to ask how much they spent. A total is no "
           'answer to that. If they said no amount, the status is "ask": ask how much it was. If they did ask about '
           "their spending, repeat your reply. If they want an entry changed or removed, do that and look nothing up.")
NO_TOTAL = "They did not ask how much they spent, so give no total. Ask what they want added, changed or removed."

def _correction(reply: str, reason: Exception) -> list[dict]:
    return [{"role": "assistant", "content": reply},
            {"role": "user", "content": f"That reply was rejected ({reason}). Reply again, following the rules."}]


class _Model:
    """Asks the models, with one time limit and one number of chat calls shared by all that a sentence needs."""

    def __init__(self, sarvam):
        self.sarvam, self.calls_left = sarvam, MAX_CALLS
        self.main_failed = self.decided = self.answered = self.check_down = False
        self.checked_for = 0.0
        self.deadline = time.monotonic() + DEADLINE_SECONDS

    def _time_left(self, needed: float = 0) -> float:
        left = self.deadline - time.monotonic()
        if left <= needed:
            raise SarvamUnavailable("out of time")
        return left

    def _call(self, messages: list[dict], schema: dict, model: str, seconds: float) -> str:
        if not self.calls_left:
            raise NotUnderstood("too many calls")
        reply = self.sarvam.ask(messages, schema, min(self._time_left(), seconds), model)
        # A request that failed does not count.
        self.calls_left -= 1
        return reply

    def ask(self, messages: list[dict], schema: dict = SCHEMA) -> str:
        if not self.main_failed:
            try:
                return self._call(messages, schema, MAIN_MODEL, MAIN_SECONDS)
            except CallsUsedUp:
                raise
            except SarvamUnavailable:
                self.main_failed = True
                if self.deadline - time.monotonic() < BACKUP_NEEDS:
                    raise
        return self._call(messages, schema, BACKUP_MODEL, BACKUP_SECONDS)

    def decide(self, state: dict, questions: dict[str, str]) -> dict[str, float]:
        """The chances, or none when nothing is asked or the check is down."""
        if not questions or self.check_down or self.checked_for > CHECKING_SECONDS:
            return {}
        self.decided = True
        try:
            left = self._time_left(DECIDE_SECONDS)
            chances = self.sarvam.decide(state, questions)
        except SarvamUnavailable:
            self.check_down = True
            return {}
        self.answered = True
        self.checked_for += left - (self.deadline - time.monotonic())
        return chances


def _valid_reply(model: _Model, messages: list[dict], parse, schema: dict = SCHEMA) -> tuple[Understood, list[dict]]:
    """The first usable reply, and the conversation including it."""
    for _ in range(ATTEMPTS):
        reply = model.ask(messages, schema)
        try:
            return parse(reply), [*messages, {"role": "assistant", "content": reply}]
        except (ValueError, TypeError) as error:
            rejected = str(error)
            messages = [*messages, *_correction(str(reply), error)]
    raise NotUnderstood(rejected)


def _ask_user(model: _Model, messages: list[dict], reason: str, speech: Speech) -> Understood:
    """Nothing proposed is safe to save, so only a question will do."""
    order = (f"That cannot be saved. {reason}\n"
             "Reply with one short question for the person that clears this up, following the rules for questions.")

    def parse(reply: str) -> Understood:
        data = json.loads(reply)
        return Understood([], clean_question(data.get("question") if isinstance(data, dict) else None, speech), None)

    return _valid_reply(model, [*messages, {"role": "user", "content": order}], parse, QUESTION_SCHEMA)[0]


def _message(speech: Speech) -> dict:
    """What the check sees of a sentence. Any reply is left out, so that it does not sway the answer."""
    return {**({"earlier": speech.talk} if speech.talk else {}), "message": speech.text}


def _ask_which(model: _Model, messages: list[dict], reason: str, speech: Speech) -> Understood:
    return replace(_ask_user(model, messages, reason, speech), which_entry=True)


def _entry_doubt(model: _Model, actions: list[Action], speech: Speech) -> Doubt:
    """Whether the entries to change or delete are the ones meant."""
    found = targets(actions, speech)
    asked = questions(found, speech)
    chances = model.decide(NAMES_ONLY, asked) if len(asked) <= MAX_QUESTIONS else {}
    doubt = entry_doubt(found, asked, chances, speech)
    # "Make the last one 130" cannot be a new expense once it is known that the newest entry is meant.
    settled = doubt != Doubt() or chances.get("newest", 0) >= NEWEST
    unclear = "" if settled else new_or_not(found, speech)
    limit = MAYBE_CORRECTION if named_too(found) else CLEARLY_CORRECTION
    if unclear and model.decide(_message(speech), CORRECTION).get("correction", 0) < limit:
        return Doubt(ask=unclear)
    return doubt


def _review(model: _Model, result: Understood, speech: Speech, looked: bool = False) -> Doubt:
    """What stands in the way of this reply, before its amounts and dates are looked at."""
    if result.not_found:
        return missing_doubt(model.decide, speech)
    if result.off_topic:
        chances = {} if looked else model.decide(_message(speech), CORRECTION | named_question(speech.whole))
        chance = chances.get("correction", 0)
        # Without a name, as in "remove everything", nothing can be missing from the list.
        known = chance >= CLEARLY_CORRECTION and chances.get("named", 0) > ONLY_POINTS
        return Doubt(ALTERING if chance > NOT_CORRECTION else "", known=known)
    if result.question:
        entry = None if looked else answered(speech)
        return Doubt(entry and f"If you ask which entry they mean: what they said picks this one:\n"
                               f"{entry_line(entry, speech.shown)}\nThen act on it. Repeat any other question." or "", known=False)
    if any(a.type != "add" for a in result.actions):
        speech = beside(speech, result.goal, editing=True)
    return _entry_doubt(model, result.actions, speech)


def _purchases_beyond(reply: str, actions: list[Action]) -> bool:
    """Whether there are more purchases now than in an earlier reply that saw something to change or remove."""
    try:
        data = json.loads(reply)
    except (ValueError, TypeError):
        # Nobody knows what it saw.
        return any(a.type == "add" for a in actions)
    try:
        kinds = [action.get("type") for action in data.get("actions") or []]
    except (TypeError, AttributeError):
        return False
    nothing_to_do = not kinds and not data.get("lookup")
    altering = data.get("status") in ("not_found", "ask") or data.get("status") == "off_topic" and nothing_to_do
    return ((altering or bool({"change", "delete"} & set(kinds)))
            and sum(a.type == "add" for a in actions) > kinds.count("add"))


def _only_agreed(actions: list[Action], speech: Speech, correcting: bool) -> bool:
    """Whether a purchase comes from an answer without its price, or from one to a question about an entry.

    A new price as the answer to "how much?" is an ordinary purchase and costs no check."""
    prices = {a.amount_paise for a in actions if a.type == "add"}
    new = exact(spoken_numbers([speech.text])) - exact(spoken_numbers([turn["content"] for turn in speech.talk]))
    return bool(speech.talk and prices) and (correcting or not prices <= new)


def _corrected_while_telling(actions: list[Action], speech: Speech) -> bool:
    """Whether they say only a thing that is not listed and two prices, and it is bought at the later one."""
    prices = [round(max(number.values) * 100) for number in spoken_numbers([speech.text])]
    if speech.talk or len(actions) != 1 or len(prices) != 2 or actions[0].amount_paise != prices[1]:
        return False
    name = find_name(actions[0].item or "", speech.text)
    return bool(name) and not listed_names(speech) and only_corrects(name, speech.text)


def _may_be_bought(model: _Model, replies: list[str], actions: list[Action], speech: Speech, correcting: bool) -> bool:
    """Whether no correction or removal has become a purchase."""
    if not (any(_purchases_beyond(reply, actions) for reply in replies) or _only_agreed(actions, speech, correcting)):
        return True
    if _corrected_while_telling(actions, speech):
        return True
    return model.decide(_message(speech), CORRECTION).get("correction", 1) <= NOT_CORRECTION


def _telling(model: _Model, result: Understood, speech: Speech) -> str:
    """A doubt about a lookup of one thing when they may only tell that they bought it."""
    lookup = result.lookup
    if result.actions or lookup is None or not (lookup.item or lookup.category):
        return ""
    if HOW_MUCH.search(plain(speech.text)) and not spoken_numbers([speech.text]):
        return ""  # they asked "how much" and gave no price, though speech often comes without its question mark
    return TELLING if model.decide(_message(speech), ASKS).get("asks", 1) <= NOT_ASKING else ""


def _checked(model: _Model, result: Understood, speech: Speech, off_topic: bool = False) -> Understood:
    """Holds back a question that is clearly not about an expense, or that is not clearly about one when the model
    first found the message off topic. Otherwise a sentence that was already checked is not checked again."""
    if result.question is None:
        return result
    # Not known, but only assumed while the check works, or no purchase could be told in two turns during an outage.
    if model.decided and not off_topic:
        return replace(result, correcting=model.answered)
    asked = {**_message(speech), "question": result.question}
    chances = model.decide(asked, {**ABOUT_EXPENSE, **CORRECTION})
    # A clear wish to change or remove an entry deserves its question, whatever the check thinks of our words.
    altering = not off_topic and chances.get("correction", 0) >= CLEARLY_CORRECTION
    if not altering and chances.get("about_expense", 0 if off_topic else 1) <= SURELY_NOT:
        return OFF_TOPIC
    return replace(result, correcting=chances.get("correction", 0) > NOT_CORRECTION)


def interpret(sarvam, text: str, language: str, entries: list[Entry], customs: list[str], learned: dict[str, str],
              talk: list[dict], today: date, correcting: bool = False,
              shown: dict[str, str] | None = None, doubted: frozenset[int] = frozenset(),
              waiting: GoalRequest | None = None, proposal: str = "", pots=(), pending=None) -> Understood:
    """correcting: the open question may be about a change or removal. shown: how the page shows the stored names.
    doubted: the prices that the open question is about. waiting: the savings goal that it is about."""
    speech = beside(Speech(text, talk, entries, today, language, shown or {}, doubted, proposal=proposal), waiting)
    model = _Model(sarvam)
    result = _understood(model, speech, customs, learned, correcting, pots, pending)
    if result.pot or result.income or result.chat:
        return result
    result = _checked(model, result, speech)
    if result.goal:
        return replace(result, goal=only_said(model.decide, result.goal, speech, waiting, alone=result.goal_alone))
    return replace(result, correcting=True) if correcting and result.question else result


def _understood(model: _Model, speech: Speech, customs: list[str], learned: dict[str, str],
                correcting: bool, pots, pending) -> Understood:
    messages = [{"role": "system", "content": instructions(speech.language, speech.entries, customs, speech.today,
                                                           speech.shown, pots)},
                *speech.talk, {"role": "user", "content": speech.text}]
    start = len(messages)

    def parse(reply):
        return read_reply(reply, speech, customs, learned, pots, model.decide, model.calls_left == MAX_CALLS - 1, pending)

    result, messages = _valid_reply(model, messages, parse)
    if result.pot or result.income or result.chat:
        return result
    doubt = _review(model, result, beside(speech, result.goal))
    if doubt.look:
        first, off_topic, altering = result, result.off_topic, bool(result.actions)
        result, messages = _valid_reply(model, [*messages, {"role": "user", "content": doubt.look}], parse)
        if result.chat:
            # It had seen something to do or to refuse, and a second look does not make small talk of that.
            if altering:
                return _ask_which(model, messages, doubt.ask, speech)
            return NOT_FOUND if off_topic and doubt.known else first
        result = NOT_FOUND if result.off_topic and doubt.known else result
        result = _checked(model, result, speech, off_topic=True) if off_topic else result
        if altering and result.question:
            return replace(result, which_entry=True)
        doubt = _review(model, result, beside(speech, result.goal), looked=True)
    replies = [message["content"] for message in messages[start:-1] if message["role"] == "assistant"]
    if not _may_be_bought(model, replies, result.actions, speech, correcting):
        return _ask_which(model, messages, "It is not clear whether they tell of a new expense or want one that is "
                                           "written down changed or removed.", speech)
    if doubt.ask:
        return _ask_which(model, messages, doubt.ask, speech)
    return _saved_or_asked(model, messages, parse, result, speech)


def _heard(model: _Model, actions: list[Action], speech: Speech) -> float | None:
    """How sure it is that every price that is not in digits is the one said in words, or None if nobody knows."""
    words = speech.whole if speech.expense_texts is None else " / ".join(speech.expense_texts)
    asked = amount_questions(words, sorted(unsaid(actions, speech)))
    return min(model.decide(NAMES_ONLY, asked).values(), default=None) if len(asked) <= MAX_QUESTIONS else None


def _proposal(actions: list[Action]) -> str:
    return json.dumps([(a.type, a.entry_id, a.item, a.amount_paise, str(a.day)) for a in actions])


def _unconfirmed(actions: list[Action], speech: Speech) -> bool:
    if not speech.doubted or not actions:
        return False
    if speech.confirmed:
        return speech.proposal != _proposal(actions)
    return any(a.amount_paise in speech.doubted for a in actions)


def _ask_price(model: _Model, messages: list[dict], prices: set[int], speech: Speech, actions: list[Action]) -> Understood:
    """Asks about prices said in words. The person can then confirm them, however unsure the check stays."""
    named = " and ".join(f"{paise / 100:g}" for paise in sorted(prices))
    reason = f"It is not clear which amount they said. Ask whether it was {named} rupees, in figures."
    return replace(_ask_user(model, messages, reason, speech), doubted=frozenset(prices), proposal=_proposal(actions))


def _misheard(model: _Model, first: Understood, second: Understood, heard: float | None, speech: Speech) -> set[int]:
    """The prices of the second look that are clearly not the ones said in words."""
    beside_goal = beside(speech, second.goal)
    prices = unsaid(second.actions, beside_goal)
    again = heard if prices == unsaid(first.actions, beside(speech, first.goal)) else _heard(model, second.actions, beside_goal)
    # A number that code reads otherwise needs a clear yes.
    least = HEARD if otherwise_read(second.actions, beside_goal) else NOT_HEARD
    return prices if again is not None and again < least else set()


def _unsafe(model: _Model, first: Understood, second: Understood, speech: Speech, unplanned: str) -> str:
    """Why the second look must not be saved, or nothing."""
    # Only a failed search for the named gullak can be reinterpreted as removing the goal.
    if second.goal and second.goal.kind == "remove" and not (first.not_found and names_a_goal(speech.text)):
        return NOT_CLEAR
    if second.question or second.goal and not second.actions:
        return ""
    if goal_date(second.actions, speech):
        return "Ask which day they bought it."
    if _unconfirmed(second.actions, speech):
        return NOT_CLEAR
    if unplanned and any(action.type == "add" for action in second.actions):
        # The first reply was found to be a wish already. Any other may have become one only now.
        wished = (not second.goal or any(not separate(a, speech.text) for a in second.actions if a.type == "add")
                  if unplanned == ONLY_PLANNED
                  else goal_doubt(model.decide, second, speech) == ONLY_PLANNED)
        if wished:
            return NOT_CLEAR
    speech = beside(speech, second.goal)
    # A goal that turned out to be money put away is a new expense, so there is nothing to compare it with.
    if unplanned and not any(a.type != "add" for a in first.actions + second.actions):
        return refusal(second.actions, second.actions, speech)
    return refusal(first.actions, second.actions, speech)


def _instead_of_a_total(model: _Model, messages: list[dict], second: Understood, speech: Speech) -> Understood:
    """What to do when they clearly asked for no total, though the first reply looked one up."""
    if second.question or second.not_found or second.off_topic:
        return second
    if second.actions and not second.lookup and all(action.type == "delete" for action in second.actions):
        unsure = _review(model, second, speech, looked=True).ask
        return _ask_which(model, messages, unsure, speech) if unsure else second
    return _ask_user(model, messages, NO_TOTAL, speech)


def _saved_or_asked(model: _Model, messages: list[dict], parse, first: Understood, speech: Speech) -> Understood:
    """The reply itself, once its amounts, dates and lookup are ones the person can have meant."""
    if goal_date(first.actions, speech):
        return _ask_user(model, messages, "Ask which day they bought it.", speech)
    unplanned = goal_doubt(model.decide, first, speech)
    if not unplanned and _unconfirmed(first.actions, speech):
        return _ask_user(model, messages, NOT_CLEAR, speech)
    seen = beside(speech, first.goal)
    # The price of a mere wish is not worth a check.
    heard = None if unplanned else _heard(model, first.actions, seen)
    telling = _telling(model, first, speech)
    doubt = "\n".join(filter(None, (doubts(first, seen, heard), telling, unplanned)))
    if not doubt:
        return first
    check = {"role": "user", "content": f"Check before this is saved. {doubt}"}
    second, messages = _valid_reply(model, [*messages, check], parse)
    if telling:
        return _instead_of_a_total(model, messages, second, speech)
    if (second.not_found or second.chat) and first.lookup and not first.actions:
        return first
    unsure = _review(model, second, beside(speech, second.goal), looked=True).ask if unplanned else ""
    if unsure:
        # What the look at the goal brought up is checked like any other reply.
        return _ask_which(model, messages, unsure, speech)
    unsafe = _unsafe(model, first, second, speech, unplanned)
    if second.actions and unsafe in ("", UNSAID_PRICE) and (heard is not None or unplanned):
        misheard = (unsaid(second.actions, beside(speech, second.goal)) if unsafe
                    else _misheard(model, first, second, heard, speech))
        if misheard:
            return _ask_price(model, messages, misheard, speech, second.actions)
    return _ask_user(model, messages, unsafe, speech) if unsafe else second
