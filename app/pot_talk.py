"""Turn one proposed pot request into an independently checked step or a short question."""
import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import date

from app.goal_request import GoalRequest, answered
from app.goal_signs import never_mind
from app.period import month_end
from app.i18n import LANGUAGES, strings
from app.names import find_name
from app.pot_page import view
from app.pot_sums import first
from app.pot_words import KINDS, declaration, explicit, names_pot, suspicious
from app.pots import MAX_POTS, PotChange, checked, icon_for
from app.rules import InvalidAction
from app.speech import _is_yes, exact, spoken_numbers
from app.wording import has_words, money, plain, untagged

_VERBS = {"create": "start saving for a named goal",
          "edit": "change the name, the target or the date of the named savings goal",
          "put": "deposit into a savings pot", "take": "withdraw from a savings pot",
          "first": "make the named goal the first priority", "remove": "delete the named savings goal"}
_ALLOWED = {"create": {"target", "monthly", "by", "icon", "fixed"}, "edit": {"rename", "target", "by", "fixed"},
            "put": {"amount"}, "take": {"amount"}}
_INVESTMENTS = {"sip", "gold", "fd", "rd", "सोना", "एसआईपी", "गोल्ड"}


@dataclass(frozen=True)
class PotStep:
    question: str | None = None
    answer: str | None = None
    change: PotChange | None = None
    waiting: dict | None = None
    focus: tuple[int, int] | None = None


def _literal(name, text):
    """Use the original slice, never a translation, normalisation or model-supplied spelling."""
    if not isinstance(name, str) or not name.strip():
        raise InvalidAction("name")
    match = re.search(r"(?<!\w)" + re.escape(name.strip()) + r"(?!\w)", text, re.I)
    if not match:
        raise InvalidAction("name")
    return match.group()


def _spoken(name, text, pots, kind):
    """The model often gives the goal's full name for the part they said: "Goa trip" for "Goa"."""
    try:
        return _literal(name, text)
    except InvalidAction:
        known = [p for p in pots if isinstance(name, str) and plain(p.name) == plain(name)]
        if kind == "create" or len(known) != 1:
            raise
    said = [w for w in known[0].name.split() if has_words(text, w)
            and not any(has_words(p.name, w) for p in pots if p is not known[0])]
    if said:
        return _literal(said[0], text)
    if kind == "status":  # only read out, so the model's choice is enough
        return known[0].name
    raise InvalidAction("name")


def _scripts(text):
    return {unicodedata.name(ch, "").split(" ")[0] for ch in text if ch.isalpha()}


def _matches(name, pots, questions):
    if not name:
        return []
    # "The Goa goal" is the goal named Goa.
    short = " ".join(w for w in name.split() if not names_pot(w)) or name
    if plain(name) in _INVESTMENTS:
        return [p for p in pots if plain(name) == plain(p.name)]
    found = []
    for p in pots:
        if has_words(p.name, name) or has_words(p.name, short):
            found.append(p)
        elif _scripts(name) != _scripts(p.name) or not name.isascii() and find_name(p.name, name):
            # Ask about every plausible script variant, never a model-picked id.
            questions[f"same_{p.id}"] = (
                f"Is spoken_name the same as all or part of the name under names[{p.id}], "
                "allowing another script or a grammatical ending but no different purpose?")
    return found


def _date_in(text, due, today):
    day = date.fromisoformat(due)
    if due in text:
        return text.replace(due, "")
    month = next((s for lang in LANGUAGES if (s := strings(lang)[f"month_{day.month}"])
                  and plain(s) in plain(text)), None)
    if not month:
        raise InvalidAction("month")
    # A month on its own means the end of its next occurrence.
    rest = text
    if str(day.year) in text:
        rest = rest.replace(str(day.year), "", 1)
    elif day.year != today.year + ((day.month, day.day) < (today.month, today.day)):
        raise InvalidAction("year")
    for match in re.finditer(r"(?<!\d)\d{1,2}(?!\d)", rest):
        if int(match.group()) == day.day:
            return rest[:match.start()] + rest[match.end():]
    if day != month_end(day.replace(day=1)):
        raise InvalidAction("day")
    return rest


def _deadline(text, today):
    """The end of the one month they named, when the model left it out. A day or a year is not guessed."""
    words = plain(text)
    found = {m for lang in LANGUAGES for m in range(1, 13) if has_words(words, plain(strings(lang)[f"month_{m}"]))}
    if len(found) != 1 or len(spoken_numbers([text])) != 1:
        return None
    month = found.pop()
    return month_end(date(today.year + (month < today.month), month, 1)).isoformat()


_BY = re.compile(r"\bby\s+\w|तक|পর্যন্ত|க்குள்|లోపు|पर्यंत|સુધી|ಒಳಗೆ|വരെ|ਤੱਕ|ସୁଦ୍ଧା", re.I)


def _values(raw, kind, text, today, questions):
    offered = {k: v for k, v in raw.items() if v is not None and k not in ("kind", "name")}
    if offered.keys() - _ALLOWED.get(kind, set()):
        raise InvalidAction("fields")
    if "rename" in offered:
        offered["name"] = _literal(offered.pop("rename"), text)
    if kind == "create" and "by" not in offered and _BY.search(text) and (due := _deadline(text, today)):
        offered["by"] = due
    hint = offered.pop("icon", None)
    if hint is not None and not isinstance(hint, str):
        raise InvalidAction("icon")
    fields = checked(offered, today)
    if "fixed" in fields:
        if kind == "edit" and fields.keys() - {"fixed", "due"}:
            raise InvalidAction("mixed change")
        questions["said_fixed"] = "Did they explicitly specify whether the deadline can move, exactly as proposed?"
    if "due" in fields:
        text = _date_in(text, fields["due"], today)
    elif kind in ("create", "edit") and _BY.search(text):
        raise InvalidAction("deadline")
    numbers = spoken_numbers([text])
    prices = {k: fields[k] for k in ("amount", "target", "monthly") if k in fields}
    if numbers and len(numbers) != len(prices):
        raise InvalidAction("numbers")
    for key, amount in prices.items():
        if numbers and amount not in exact(numbers):
            raise InvalidAction("amount")
        # One amount and one number in digits are the same number: Prism is only unsure of what is certain.
        if not numbers or len(prices) > 1:
            questions[f"said_{key}"] = f"Did they explicitly say {money(amount)} rupees as the {key}, even in words?"
    if kind == "create" and raw.get("name"):
        name = _literal(raw["name"], text)
        fields.update(checked({"name": name}, today), icon=icon_for(name, hint))
    return fields


def _ask(words, key, pending, **values):
    return PotStep(words["pots_" + key].format(**values), waiting={**pending, "ask": key})


def _finish(pending, pots, today, language, confirmed=False):
    words = strings(language)
    kind, fields = pending["kind"], pending["fields"]
    p = next((p for p in pots if p.id == pending.get("id")), None)
    if kind == "create":
        if len(pots) >= MAX_POTS:
            return PotStep(answer=words["pots_full"])
        if "name" not in fields:
            return _ask(words, "name", pending)
        if any(plain(p.name) == plain(fields["name"]) for p in pots):
            return PotStep(words["pots_clarify"])
    elif not p or p.batch != pending.get("batch"):
        return PotStep(words["pots_clarify"])
    if kind == "status":
        return PotStep(answer=view(p, today, language)["text"], focus=(p.id, p.batch))
    name = untagged(fields.get("name") or p.name)
    if kind == "create" and not fields.get("target") or kind in ("put", "take") and not fields.get("amount"):
        return _ask(words, "amount", pending, name=name)
    if kind == "remove" and p.saved and not confirmed:
        return _ask(words, "confirm", pending, name=name, saved=money(p.saved))
    if kind == "take" and fields["amount"] > p.saved:
        return _ask(words, "balance", pending, name=name, saved=money(p.saved))
    if kind == "edit" and not fields:
        return PotStep(words["pots_clarify"])
    change = PotChange(today, kind, p and p.id, fields, p and p.batch)
    amount = money(fields.get("target") or fields.get("amount") or 0)
    answer = words["pots_" + kind].format(name=name, amount=amount)
    if kind == "take":
        after = replace(p, saved=p.saved - fields["amount"])
        answer += " " + view(after, today, language)["text"]
    return PotStep(answer=answer, change=change)


def agreed(text):
    return "?" not in text and not spoken_numbers([text]) and _is_yes(text, frozenset())


def _something_new(text):
    """An amount or a whole question answers no yes-or-no question of ours. It is read as a request of its own, and what
    we asked about stays undone. "Yes 50" is a doubtful yes and nothing new."""
    if _is_yes(re.sub(r"\d+", " ", text), frozenset()):
        return False
    return bool(spoken_numbers([text])) or "?" in text and len(text.split()) > 3


def follow(pending, text, pots, today, language):
    """Only a bare answer to the exact outstanding question may complete a write without interpretation."""
    words = strings(language)
    if never_mind(text):
        return PotStep(answer=words["goal_never_mind"])
    ask = pending["ask"]
    if ask in ("confirm", "date"):
        if _something_new(text):
            return None
        if not agreed(text):
            return PotStep(answer=words["goal_never_mind"])
        return _finish(pending, pots, today, language, confirmed=True)
    if ask in ("amount", "balance"):
        amount = answered(text, GoalRequest("afford"))
        if amount:
            key = "target" if pending["kind"] == "create" else "amount"
            pending = {**pending, "fields": {**pending["fields"], key: amount.price}}
            return _finish(pending, pots, today, language)
    if ask == "which":
        found = [p for p in pots if plain(p.name) == plain(text.strip(" .!।")) and
                 [p.id, p.batch] in pending["choices"]]
        if len(found) == 1:
            return _finish({**pending, "id": found[0].id, "batch": found[0].batch}, pots, today, language)
    return None


def _verified(raw, speech, pots, decide, pending):
    kind, text, today = raw["kind"], speech.text, speech.today
    if kind in ("create", "edit") and raw.get("fixed") is None and declaration(text)[0] in (True, False):
        raw = {**raw, "fixed": declaration(text)[0]}
    name = _spoken(raw["name"], text, pots, kind) if raw.get("name") else None
    naming = pending and pending["ask"] == "name" and kind == "create" and name == text.strip()
    if (not naming or raw.get("fixed") is not None) and not explicit(kind, text, raw.get("fixed")):
        raise InvalidAction("intent")
    questions = {}
    if kind != "status":
        questions["pot"] = ("Is this only an answer giving the requested goal name?" if naming else
                            f"Does the person clearly want to {_VERBS[kind]} now, with exactly these details? "
                            "Exclude expenses, bank transfers, hypothetical, negative or mixed requests.")
    fields = _values(raw, kind, text, today, questions)
    if kind == "edit" and fields.keys() == {"fixed"}:
        del questions["pot"]  # said_fixed asks the same, and better
    if naming:
        fields = {**pending["fields"], **fields}
    if kind == "create":
        found = []
    else:
        found = _matches(name, pots, questions)
    if (kind in ("put", "take", "remove", "first") or kind == "edit" and "fixed" in fields) and any(
            p not in found and has_words(text, p.name) for p in pots):
        raise InvalidAction("another goal")
    if kind in ("edit", "remove") and name and not names_pot(text) and any(
            has_words(e.item, name) or has_words(speech.shown.get(e.item, ""), name) for e in speech.entries):
        raise InvalidAction("also an expense")
    state = {"message": text, "spoken_name": name, "proposal": raw, "today": today.isoformat()}
    state["names"] = {str(p.id): p.name for p in pots if f"same_{p.id}" in questions}
    chances = decide(state, questions)
    # Live, clear requests scored 0.79 and more. What cannot be read again after a slip stays at .85.
    limits = {"pot": .85 if kind == "remove" or naming else .7}
    if any(chances.get(k, 0) < limits.get(k, .85) for k in questions if not k.startswith("same_")):
        raise InvalidAction("uncertain")
    if kind != "create":
        found.extend(p for p in pots if chances.get(f"same_{p.id}", 0) >= .85)
        if any(.25 <= chances.get(f"same_{p.id}", 0) < .85 for p in pots):
            raise InvalidAction("uncertain name")
    return kind, fields, found


def proposal(data, speech, pots, decide, initial, pending, *, offer_choices=False):
    raw = data.get("pot")
    words = strings(speech.language)
    unclear = PotStep(words["pots_clarify"])
    if raw is None:
        goal = data.get("goal")
        changing = data.get("actions") or isinstance(goal, dict) and goal.get("kind") in ("remove", "set")
        if changing and suspicious(speech.text, any(find_name(w, speech.text) for p in pots for w in p.name.split())):
            return unclear
        return None
    if (not initial or data.get("actions") or data.get("lookup") or data.get("goal") or data["status"] != "done"
            or not isinstance(raw, dict) or raw.get("kind") not in KINDS):
        return unclear
    try:
        kind, fields, found = _verified(raw, speech, pots, decide, pending)
    except (ValueError, TypeError, OverflowError):
        return unclear
    request = {"kind": kind, "fields": fields}
    if kind == "status" and not raw.get("name"):
        found = [first(pots)] if first(pots) else list(pots[:1])
    if kind != "create":
        unknown = not found and offer_choices
        if not found and (unknown or not raw.get("name")):
            found = list(pots)
        if not found:
            return unclear
        bare = (kind == "edit" and fields.keys() == {"fixed"} and
                declaration(speech.text)[1].strip(" .!।") in ("the change", "change"))
        if unknown or len(found) > 1 or not raw.get("name") and kind != "status" and not bare:
            choices = [[p.id, p.batch] for p in found]
            names = ", ".join(untagged(p.name) for p in found[:3])
            return _ask(words, "which", {**request, "choices": choices}, names=names)
        request.update(id=found[0].id, batch=found[0].batch)
    return _finish(request, pots, speech.today, speech.language)
