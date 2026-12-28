"""Validate the latest utterance alone. No numbers, names or permission from the archive."""
import re
from dataclasses import dataclass, replace
from datetime import date, timedelta
from functools import lru_cache

from app.goal_request import GoalRequest, answered
from app.goal_signs import _signs, never_mind
from app.i18n import LANGUAGES, strings
from app.income_words import (ARRIVED, CORRECTION, DOUBT, FD, KINDS, NUMBER_WORD, OUT, PAID, REMOVE, RETURN, STAYED, asks_total,
                              UNCERTAIN_TIME, gift, protected, receipt)
from app.plain_words import AND_WORDS
from app.pot_talk import PotStep, _finish, agreed, follow, proposal
from app.pot_words import SIGNS
from app.rules import MAX_ITEM, InvalidAction, paise_of
from app.speech import NUMBER, NOT_WORDS, days_said, spoken_numbers, tokens
from app.wording import plain, untagged

_LAST = _signs("""last_month previous_month pichle_mahine पिछले_महीने पिछला_महीना গত_মাস* போன_மாத* கடந்த_மாத*
గత_నెల* मागच्या_महिन्यात ગયા_મહિને ಕಳೆದ_ತಿಂಗಳ* കഴിഞ്ഞ_മാസ* ਪਿਛਲੇ_ਮਹੀਨੇ ଗତ_ମାସ*""")
_MONTH = _signs("""month mahine mahina महीन* माह मास মাস* மாத* నెల* महिन* મહિન* ತಿಂಗಳ* ತಿಂಗಳು മാസ* ਮਹੀਨ* ମାସ*""")
_NEGATIVE = NOT_WORDS | {"नाही", "નથી", "ਨਹੀ", "ନୁହେଁ", "இல்லை", "ഇല്ല", "ಇಲ್ಲ"}
_BOUNDARY = re.compile(r"(?<!\d),|,(?!\d)|[;।]|\s+(?:" + "|".join(map(re.escape, AND_WORDS)) + r")\s+", re.I)


@dataclass(frozen=True)
class IncomeStep:
    request: dict | None = None
    pot: PotStep | None = None
    question: str | None = None
    waiting: dict | None = None
    answer: str | None = None


@lru_cache(maxsize=1)
def _months():
    return {plain(strings(lang)[f"month_{m}"]): m for lang in LANGUAGES for m in range(1, 13)}


def _named_months(text):
    # Short names can be prefixes of unrelated words in another language.
    # Longer names may carry a grammatical ending in the same word.
    for token in tokens([text]):
        for word, number in _months().items():
            # In Malayalam the last letter changes before an ending: നവംബർ, നവംബറിൽ.
            stem = word[:-1] + "റ" if word.endswith("ർ") else word
            if token == word or len(word) > 3 and not word.isascii() and token.startswith((word, stem)):
                yield word, number


def _month(text, today):
    found = {m for _, m in _named_months(text)}
    if len(found) > 1:
        raise InvalidAction("months")
    if found:
        month = found.pop()
        year = today.year - (month > today.month)
        return date(year, month, 1)
    if _LAST.search(text):
        return (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    return today.replace(day=1) if _MONTH.search(text) else None


def _day(text, today, said):
    """Remove a stated calendar day before checking the money. No silent redating."""
    day = date.fromisoformat(said) if said else None
    relative = days_said([text], today)
    month = _month(text, today)
    iso = re.search(r"(?<!\d)\d{4}-\d\d-\d\d(?!\d)", text)
    if iso:
        actual = date.fromisoformat(iso.group())
        text = text.replace(iso.group(), "", 1)
    elif month:
        when = next((k for k, m in _named_months(text) if m == month.month), None)
        if not when:
            raise InvalidAction("day")
        match = re.search(r"(?<![\d,])(\d{1,2})(?:st|nd|rd|th)?\s+" + re.escape(when), text)
        if not match:
            raise InvalidAction("day")
        year = re.match(r"(?:19|20)\d\d(?![\d,])", text[match.end():].strip())
        actual = month.replace(day=int(match[1]), year=int(year[0]) if year else month.year)
        text = text[:match.start()] + text[match.end():]
        if year:
            text = text.replace(year[0], "", 1)
    elif relative:
        actual = max(relative)
    else:
        actual = None
    if (actual and actual > today or day and day != (actual or today) or relative and actual not in relative
            or len(relative) > 1 and (len(relative) != 2 or max(relative)-min(relative) != timedelta(7))):
        raise InvalidAction("date")
    return actual and actual.isoformat(), text


def _lookup(raw, speech):
    text = plain(speech.text)
    first = _month(text, speech.today)
    if not first or raw.get("month") != first.isoformat()[:7]:
        raise InvalidAction("month")
    if raw["op"] == "stayed" and not STAYED.search(text):
        raise InvalidAction("balance")
    if raw["op"] == "in" and not protected(text):
        raise InvalidAction("income")
    return IncomeStep(dict(op=raw["op"], month=first.isoformat()))


def _split(text, pot):
    if not pot:
        return text, None
    if not isinstance(pot, dict) or pot.get("kind") != "put":
        raise InvalidAction("goal")
    for split in _BOUNDARY.finditer(text):
        right = text[split.end():].strip()
        if SIGNS["put"].search(plain(right)):
            return text[:split.start()], right
    # Speech recognition sometimes omits the pause. Require a second distinct
    # number and a receipt verb before the deposit, even then.
    numbers = list(NUMBER.finditer(text))
    if len(numbers) == 2:
        position = numbers[1].start()
        if receipt(plain(text[:position])) and SIGNS["put"].search(plain(text[position:])):
            return text[:position], text[position:]
    raise InvalidAction("separate instructions")


def _number(value):
    if value is None:
        return None
    if type(value) not in (int, float) or value != paise_of(value) / 100:
        raise InvalidAction("amount")
    return paise_of(value)


def _evidence(raw, text, request):
    op, kind = raw["op"], raw["kind"]
    # "जमा झाला" says that it arrived, "जमा" alone that it should be put somewhere.
    others = ARRIVED.sub(" ", text).replace("ਪਾਪਾ", "")
    if UNCERTAIN_TIME.search(text) or SIGNS["put"].search(others) or SIGNS["take"].search(others):
        raise InvalidAction("other instruction")
    if kind not in KINDS or OUT.search(text) or DOUBT.search(text) or RETURN.search(text):
        raise InvalidAction("direction")
    specific = {key for key in ("salary", "interest", "business", "gift") if KINDS[key].search(text)}
    if gift(text):
        specific.add("gift")
    if specific != (set() if kind == "other" else {kind}):
        raise InvalidAction("kind")
    if op != "add" and not KINDS[kind].search(text):
        raise InvalidAction("target")
    negative = tokens([text]) & _NEGATIVE
    if op == "change":
        if not request.get("amount") or not (CORRECTION.search(text) or negative and request.get("old")):
            raise InvalidAction("correction")
        if negative and (not request.get("old") or CORRECTION.search(text)):
            raise InvalidAction("negated instruction")
        if REMOVE.search(text) or request["amount"] == request.get("old"):
            raise InvalidAction("ambiguous edit")
    elif negative or (op == "delete") != bool(REMOVE.search(text)) or CORRECTION.search(text):
        raise InvalidAction("intent")
    if op == "delete" and request.get("amount"):
        raise InvalidAction("delete")
    if op == "add" and (request.get("old") or not (receipt(text) or kind == "interest" and FD.search(text))):
        raise InvalidAction("not received")


def _figures(rest, req):
    """Stops at amounts that differ from the digits. True when the words also tell which one is the old amount."""
    amounts = [n for n in (req["amount"], req["old"]) if n]
    digits = [paise_of(max(n.values)) for n in spoken_numbers([rest])]
    if not digits and len(amounts) == 1 and NUMBER_WORD.search(rest):
        return False
    if sorted(digits) != sorted(amounts) or re.search(r"\d+\.\d{3}", rest):
        raise InvalidAction("figures")
    certain = len(digits) == 1
    if len(digits) == 2:
        if certain := bool(re.search(r"\bfrom\b.*\bto\b", rest)):
            if digits[0] != req["old"]:
                raise InvalidAction("reversed correction")
        # "not 42, 43" / "43, not 42" versus "42 nahi 43".
        parts = re.split(r"\d[\d,.]*", rest)
        denied = [i for i, part in enumerate(parts) if tokens([part]) & _NEGATIVE]
        if denied:
            i, = denied
            old = i if "not" in tokens([parts[i]]) else i - 1
            if not 0 <= old < 2 or digits[old] != req["old"]:
                raise InvalidAction("reversed correction")
            certain = True
    return certain


def _kind(raw, text):
    """What they say names the kind, not the model: a bonus is no salary."""
    said = {key for key in ("salary", "interest", "business", "gift") if KINDS[key].search(text)}
    if gift(text):
        said.add("gift")
    if raw.get("kind") is None and len(said) < 2:
        return {**raw, "kind": said.pop() if said else "other"}
    if raw.get("kind") in KINDS and len(said) < 2 and (said or KINDS["other"].search(text)):
        return {**raw, "kind": said.pop() if said else "other"}
    return raw


def _request(raw, clause, speech, decide):
    text = plain(clause).replace("’", "'")
    raw = _kind(raw, text)
    if (raw.keys() - {"op", "kind", "date", "amount", "old", "item"} or "?" in speech.text
            or re.search(r"[-−]\s*₹?\s*\d", text.replace(str(raw.get("date")), ""))
            or raw["op"] not in ("add", "change", "delete")):
        raise InvalidAction("fields")
    day, rest = _day(text, speech.today, raw.get("date"))
    req = dict(op=raw["op"], kind=raw["kind"], date=day, amount=_number(raw.get("amount")),
               old=_number(raw.get("old")))
    _evidence(raw, text, req)
    certain = _figures(rest, req)
    item = raw.get("item")
    if item and (len(item) > MAX_ITEM or plain(item) not in text or not untagged(item)):
        item = None  # not their own words, so the kind names it
    if req["op"] == "add":
        req.update(item=item or strings(speech.language)["money_" + req["kind"]],
                   date=day or speech.today.isoformat())
    elif item and not KINDS[req["kind"]].fullmatch(plain(item)):
        req["item"] = item
    asked = {"add": "Does the speaker say that they have actually received this money? They need not say from whom. "
                    "No for a fact, the future, a question, a wish, a loan, a repayment, a refund or money they paid.",
             "change": "Does the speaker ask to correct the amount of money that came in, exactly as proposed?",
             "delete": "Does the speaker ask to remove this money that came in from their book, exactly as proposed?"}
    checks = {"income": asked[req["op"]],
              "figures": "Does the message explicitly give exactly these amounts in rupees in these roles, "
              "including any old amount being corrected? Null means no such amount was said."}
    state = dict(message=clause, proposal=raw, today=str(speech.today))
    if certain:
        del checks["figures"]  # Prism is only unsure of what the digits already settle
    chances = decide(state, checks)
    # Live, clear receipts scored 0.66 and more, after the words for arriving and the digits were checked above.
    limits = {"income": .6 if req["op"] == "add" else .9}
    if any(chances.get(k, 0) < limits.get(k, .9) for k in checks):
        raise InvalidAction("uncertain")
    return req


def _move(step):
    if step.waiting:
        return step.waiting
    if not step.change:
        raise InvalidAction("goal")
    move = step.change
    return dict(kind="put", fields=move.values, id=move.id, batch=move.expected)


def _ready(req, move, pots, today, language):
    words = strings(language)
    pending = dict(request=req, move=move)
    if req["op"] == "add" and not req["amount"]:
        return IncomeStep(question=words["income_amount"], waiting=dict(pending, ask="amount"))
    if move and move.get("ask") == "which":
        names = [untagged(p.name) for p in pots if [p.id, p.batch] in move["choices"]]
        return IncomeStep(question=words["pots_which"].format(names=", ".join(names[:3])),
                          waiting=dict(pending, ask="pot"))
    step = _finish(move, pots, today, language) if move else None
    if step and step.question:
        return IncomeStep(question=step.question, waiting=dict(pending, ask="pot", move=step.waiting))
    return IncomeStep(req, step)


def resume(pending, text, pots, today, language):
    req, move = pending["request"], pending["move"]
    if never_mind(text):
        return IncomeStep(answer=strings(language)["goal_never_mind"])
    if pending["ask"] == "duplicate":
        if agreed(text):
            return _ready(dict(req, confirmed=True), move, pots, today, language)
    elif pending["ask"] == "amount":
        amount = answered(text, GoalRequest("afford"))
        if amount:
            return _ready(dict(req, amount=amount.price), move, pots, today, language)
    elif move and (step := follow(move, text, pots, today, language)):
        if step.change or step.waiting:
            return _ready(req, _move(step), pots, today, language)
    return None


# Checked only when a word sounds like income: "maid ki salary di", "gas aaya 950" are plain expenses.
NOT_RECEIVED = 0.2
_RECEIVED = {"received": "Is the message about money that came to the speaker, or that they wish for or ask about: "
             "their own salary or sales, a gift, interest, a refund, or someone paying them back? "
             "No when the speaker pays: wages of a maid or driver, interest or tax they owe, a bill that came, "
             "goods, a delivery or guests that arrived, a trip back."}


def _received(speech, data, decide):
    """In doubt, and when the check is down, yes: then it asks instead of saving."""
    state = dict(message=speech.text, proposal=[a for a in data.get("actions") or [] if isinstance(a, dict)])
    return decide(state, _RECEIVED).get("received", 1) > NOT_RECEIVED


def _spending(data, text):
    """Whether it is about an expense although a word sounds like income: one that was paid, or one to change or remove."""
    text, actions = plain(text), [a for a in data.get("actions") or [] if isinstance(a, dict)]
    kinds = {a.get("type") for a in actions}
    if PAID.search(text) and not receipt(PAID.sub(" ", text).replace("bill aaya", "").replace("बिल आया", "")):
        return kinds <= {"add"}
    if any(KINDS[kind].search(text) for kind in ("salary", "interest", "other")):
        return False
    if kinds and kinds <= {"change", "delete"}:
        return all(type(a.get("entry_id")) is int for a in actions)
    return data.get("status") == "not_found" and bool(REMOVE.search(text)) and not re.search(r"\d", text)


def _came_back(speech):
    """A refund or a repayment with its amount: nothing is left to ask, and it is no income."""
    text = plain(speech.text)
    return bool(RETURN.search(text) and spoken_numbers([text]) and "?" not in text and not CORRECTION.search(text) and not REMOVE.search(text))


def _unclear(data, speech):
    """Asks, unless they only wanted a total. That is read from the book, so nothing can be saved wrongly."""
    if not data.get("actions") and not data.get("goal") and asks_total(speech.text):
        try:
            if first := _month(plain(speech.text), speech.today):
                return IncomeStep(dict(op="in", month=first.isoformat()))
        except InvalidAction:
            pass
    if _came_back(speech):
        return IncomeStep(answer=strings(speech.language)["income_returned"])
    return IncomeStep(question=strings(speech.language)["income_clarify"])


def income_proposal(data, speech, pots, decide, initial):
    raw = data.get("income")
    unclear = _unclear(data, speech)
    if raw is None and initial and data.get("lookup") and not data.get("actions") and STAYED.search(plain(speech.text)):
        # What was left is never a sum of expenses, and only their book is read.
        try:
            return _lookup(dict(op="stayed", month=_month(plain(speech.text), speech.today).isoformat()[:7]), speech)
        except (InvalidAction, AttributeError):
            return unclear
    if raw is None:
        return unclear if protected(speech.text) and not _spending(data, speech.text) and _received(speech, data, decide) else None
    if (not initial or data.get("actions") or data.get("goal") or data.get("lookup")
            or data["status"] != "done" or not isinstance(raw, dict) or raw.get("op") == "ask"):
        return unclear
    try:
        if raw["op"] in ("in", "stayed"):
            return _lookup(raw, speech)
        clause, right = _split(speech.text, data.get("pot"))
        req = _request({k: v for k, v in raw.items() if v is not None}, clause, speech, decide)
        move = None
        if right:
            if req["op"] != "add":
                return unclear
            _figures(plain(right), dict(amount=_number(data["pot"].get("amount")), old=None))
            part = replace(speech, text=right, talk=[])
            move = _move(proposal(data, part, pots, decide, True, None, offer_choices=True))
        return _ready(req, move, pots, speech.today, speech.language)
    except (ValueError, TypeError, KeyError, OverflowError):
        return unclear
