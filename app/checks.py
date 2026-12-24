"""What code can verify about a proposed reply against what the person actually said."""
import json
import re
import unicodedata
from datetime import date, timedelta

from app.rules import Action
from app.store import Entry

# Smaller spoken numbers are usually quantities ("2 kilo"), not prices.
SMALLEST_PRICE = 10


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _words(listed: str) -> set[str]:
    return set(_nfc(listed).split())


MULTIPLIERS = {
    100: _words("sau hundred सौ સો ਸੌ நூறு వంద ನೂರು നൂറ് ଶହ"),
    1000: _words("hazaar hazar hajar thousand k हज़ार हजार হাজার હજાર ਹਜ਼ਾਰ ஆயிரம் వేలు వేల ಸಾವಿರ ആയിരം ହଜାର"),
    100_000: _words("lakh lakhs lac लाख লাখ લાખ ਲੱਖ லட்சம் లక్ష ಲಕ್ಷ ലക്ഷം ଲକ୍ଷ")}
SCALE = {word: factor for factor, words in MULTIPLIERS.items() for word in words}
NUMBER = re.compile(
    r"(\d{1,3}(?:,\d{2,3})*,\d{3}(?!\d)(?:\.\d+)?|\d+(?:\.\d+)?)"
    rf"(?:\s*({'|'.join(sorted(map(re.escape, SCALE), key=len, reverse=True))})(?![a-z]))?")
TODAY_WORDS = _words("today aaj आज আজ আজকে આજે ਅੱਜ இன்று இன்னைக்கு இன்னிக்கு ఈరోజు ఇవాళ ಇಂದು ಇವತ್ತು ഇന്ന് ଆଜି")
YESTERDAY_WORDS = _words("yesterday kal कल काल কাল গতকাল કાલે ગઈકાલે ਕੱਲ੍ਹ ਕੱਲ நேற்று நேத்து నిన్న ನಿನ್ನೆ ഇന്നലെ ଗତକାଲି")


def entry_line(entry: Entry) -> str:
    return json.dumps({"id": entry.id, "item": entry.item, "rupees": entry.amount_paise / 100,
                       "date": entry.day.isoformat(), "category": entry.category}, ensure_ascii=False)


def _numbers_in(text: str) -> list[frozenset[float]]:
    found, end, scale = [], 0, 1
    for match in NUMBER.finditer(text):
        factor = SCALE.get(match[2], 1)
        value = float(match[1].replace(",", "")) * factor
        # "2 hazaar 500" is one number.
        if found and value < scale and not text[end:match.start()].strip():
            found[-1] = found[-1] | {value, max(found[-1]) + value}
        else:
            found.append(frozenset({value}))
        end, scale = match.end(), factor
    return found


def spoken_numbers(texts: list[str]) -> list[frozenset[float]]:
    """Each number said in digits, as the set of ways it may be read."""
    return [number for text in texts for number in _numbers_in(_nfc(text))]


def _paise(numbers: list[frozenset[float]]) -> set[int]:
    return {round(value * 100) for readings in numbers for value in readings}


def _days_said(texts: list[str], today: date) -> set[date]:
    tokens = {token for text in texts for token in re.split(r"[\s,.!?।;:'\"()-]+", _nfc(text))}
    said = ((TODAY_WORDS, today), (YESTERDAY_WORDS, today - timedelta(1)))
    return {day for words, day in said if tokens & words}


def _old(action: Action, entries: list[Entry]) -> Entry:
    return next(e for e in entries if e.id == action.entry_id)


def _same_name(entry: Entry, entries: list[Entry]) -> list[Entry]:
    return [e for e in entries if e.item.casefold() == entry.item.casefold()]


def _new_amounts(actions: list[Action], entries: list[Entry]) -> list[int]:
    """Amounts this reply would write that are not already on the entry."""
    return [a.amount_paise for a in actions if a.amount_paise is not None
            and (a.type == "add" or a.amount_paise != _old(a, entries).amount_paise)]


def _unused(numbers: list[frozenset[float]], actions: list[Action], entries: list[Entry]) -> list:
    targets = [_old(a, entries) for a in actions if a.type != "add"]
    names = [f"{a.item or ''} {a.category or ''}" for a in actions] + [e.item for e in targets]
    used = ({a.amount_paise for a in actions} | {e.amount_paise for e in targets}
            | _paise(spoken_numbers(names)))
    return [readings for readings in numbers if not _paise([readings]) & used]


def contradicted(actions: list[Action], entries: list[Entry], texts: list[str]) -> bool:
    """An amount nobody said, while the digits that were said point elsewhere."""
    numbers = spoken_numbers(texts)
    prices = [readings for readings in numbers if max(readings) >= SMALLEST_PRICE]
    unsaid = set(_new_amounts(actions, entries)) - _paise(numbers)
    if not unsaid or not prices:
        return False
    return bool(_unused(prices, actions, entries)) or bool(unsaid & {e.amount_paise for e in entries})


def _wordless_doubt(actions: list[Action], entries: list[Entry]) -> str:
    """No digits were said: the amounts came from number words, or from nowhere."""
    new = set(_new_amounts(actions, entries))
    if not new:
        return ""
    # An amount equal to an earlier one is the likely copy, so it is questioned harder.
    if new & {e.amount_paise for e in entries}:
        return ('Did the person say the amount, in digits or number words? If they did, repeat your reply. '
                'If not, reply with status "ask".')
    return ("Amounts said in words are correct and enough: repeat your reply unchanged. Only if the "
            'person said no amount at all, in any words, reply with status "ask".')


def _amount_doubt(actions: list[Action], entries: list[Entry], texts: list[str]) -> str:
    numbers = spoken_numbers(texts)
    if not numbers:
        return _wordless_doubt(actions, entries)
    if not actions or (set(_new_amounts(actions, entries)) <= _paise(numbers)
                       and not _unused(numbers, actions, entries)):
        return ""
    said = ", ".join(f"{max(readings):g}" for readings in numbers)
    return (f"The numbers the person said include: {said}. Every price they said needs its own action, "
            "and every amount you save must be one they said, never added up or copied from an entry. "
            "A quantity, weight or date is not a price. Correct your reply, or repeat it if it is right.")


def _settled(action: Action, entries: list[Entry], texts: list[str], today: date) -> bool:
    """Whether the amount or the day said picks this entry out of those sharing its name."""
    old = _old(action, entries)
    others = [e for e in _same_name(old, entries) if e.id != old.id]
    if old.amount_paise in _paise(spoken_numbers(texts)):
        if all(e.amount_paise != old.amount_paise for e in others):
            return True
    return (action.day in (None, old.day) and _days_said(texts, today) == {old.day}
            and all(e.day != old.day for e in others))


def _asked_which(question: str, same: list[Entry], today: date) -> bool:
    amounts, days = _paise(spoken_numbers([question])), _days_said([question], today)
    return sum(e.amount_paise in amounts or e.day in days for e in same) >= 2


def _name_doubt(actions: list[Action], entries: list[Entry], talk: list[dict],
                texts: list[str], today: date) -> str:
    same = {}
    for action in (a for a in actions if a.type != "add"):
        shared = _same_name(_old(action, entries), entries)
        if len(shared) > 1 and not _settled(action, entries, texts, today):
            same.update({e.id: e for e in shared})
    asked = talk[-1]["content"] if talk and talk[-1]["role"] == "assistant" else ""
    if not same or _asked_which(asked, list(same.values()), today):
        return ""
    listed = "\n".join(map(entry_line, same.values()))
    return (f"These entries share a name:\n{listed}\nToday is {today.isoformat()} and yesterday was "
            f"{(today - timedelta(1)).isoformat()}. If the person said which one, by day or amount, "
            'or said all of them, repeat your reply. Otherwise reply with status "ask".')


def _new_expense_doubt(actions: list[Action], entries: list[Entry], talk: list[dict], texts: list[str]) -> str:
    said = _paise(spoken_numbers(texts))
    retotalled = any(
        a.type == "change" and a.amount_paise not in (None, _old(a, entries).amount_paise)
        and _old(a, entries).amount_paise not in said for a in actions)
    # Without digits there is nothing to show the old amount went unmentioned.
    if talk or not said or not retotalled:
        return ""
    return ('Telling of something bought or paid for is a new expense, not a correction. Repeat your reply '
            'only if the person said an entry is wrong or asked to alter it. If they only told of a '
            'purchase, reply with status "ask".')


def doubts(actions: list[Action], entries: list[Entry], talk: list[dict], text: str, today: date) -> str:
    """What the model should check again before this is saved, or nothing."""
    texts = [*(turn["content"] for turn in talk if turn["role"] == "user"), text]
    found = (_new_expense_doubt(actions, entries, talk, texts),
             _name_doubt(actions, entries, talk, texts, today),
             _amount_doubt(actions, entries, texts))
    return "\n".join(filter(None, found))
