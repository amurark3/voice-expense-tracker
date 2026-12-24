"""What code can verify about a proposed reply against what the person actually said."""
import json
import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import combinations

from app.rules import Action
from app.store import Entry

# Smaller spoken numbers are usually quantities ("2 kilo"), not prices.
SMALLEST_PRICE = 10


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _words(listed: str) -> set[str]:
    return set(_nfc(listed).split())


# Hundred words are short and start other words ("saunf"), so they must end where they stand.
HUNDREDS = _words("sau soo hundred सौ शे शत સો ਸੌ শ শো শত শতক நூறு நூற்று నూరు వంద వందల వందలు "
                  "ನೂರು ನೂರ നൂറ് നൂറ നൂറു ଶହ ଶହେ")
THOUSANDS = _words("hazaar hazar hajar thousand k हज़ार हजार হাজার હજાર ਹਜ਼ਾਰ ஆயிர వేలు వేల వెయ్యి ಸಾವಿರ ആയിര ହଜାର")
LAKHS = _words("lakh lakhs lac लाख লাখ লক্ষ લાખ ਲੱਖ லட்ச లక్ష ಲಕ್ಷ ലക്ഷ ଲକ୍ଷ")
SCALE = {**dict.fromkeys(HUNDREDS, 100), **dict.fromkeys(THOUSANDS, 1000), **dict.fromkeys(LAKHS, 100_000)}


def _either(words: set[str]) -> str:
    return "|".join(sorted(map(re.escape, words), key=len, reverse=True))


SEPARATORS = r"""\s,.!?।;:'"()/-"""
NUMBER = re.compile(
    r"(\d{1,3}(?:,\d{2,3})*,\d{3}(?!\d)(?:\.\d+)?|\d+(?:\.\d+)?)"
    rf"(?:\s*((?:{_either(HUNDREDS)})(?![^\d{SEPARATORS}])|(?:{_either(THOUSANDS | LAKHS)})(?![a-z])))?")
# Includes the "of today" and "of yesterday" forms.
TODAY_WORDS = _words(
    "today aaj आज আজ আজকে આજે ਅੱਜ இன்று இன்னைக்கு இன்னிக்கு ఈరోజు ఇవాళ ಇಂದು ಇವತ್ತು ഇന്ന് ଆଜି "
    "aajker ajker aajcha aajchi aajche aajno innathe আজকের आजचा आजची आजचे आजच्या આજનો આજની આજનું આજના "
    "இன்றைய இன்னைய నేటి ఈరోజుటి ಇಂದಿನ ಇವತ್ತಿನ ഇന്നത്തെ ଆଜିର")
YESTERDAY_WORDS = _words(
    "yesterday kal कल काल কাল গতকাল કાલે ગઈકાલે ਕੱਲ੍ਹ ਕੱਲ நேற்று நேத்து నిన్న ನಿನ್ನೆ ഇന്നലെ ଗତକାଲି "
    "kalker gotokaler gotokalker kalcha kalchi kalche kalno innalathe ninnati কালকের গতকালের "
    "कालचा कालची कालचे कालच्या કાલનો કાલની કાલનું કાલના ગઈકાલનો ગઈકાલની ગઈકાલનું ગઈકાલના "
    "நேற்றைய நேத்தைய నిన్నటి ನಿನ್ನೆಯ ನಿನ್ನಿನ ഇന്നലത്തെ ଗତକାଲିର କାଲିର")


@dataclass(frozen=True)
class Spoken:
    """One number said in digits: the ways to read it and, before a unit, the span a fraction allows."""
    values: frozenset[float]
    low: float | None = None
    high: float | None = None

    def matches(self, paise: float) -> bool:
        if round(paise) in {round(value * 100) for value in self.values}:
            return True
        return self.low is not None and self.low * 100 <= paise < self.high * 100


def entry_line(entry: Entry) -> str:
    return json.dumps({"id": entry.id, "item": entry.item, "rupees": entry.amount_paise / 100,
                       "date": entry.day.isoformat(), "category": entry.category}, ensure_ascii=False)


def _number(match: re.Match) -> tuple[Spoken, float, int]:
    factor = SCALE.get(match[2], 1)
    count = float(match[1].replace(",", ""))
    value = count * factor
    if not match[2]:
        return Spoken(frozenset({value})), value, factor
    # "saadhe 3 hazaar" is 3500 and "paune 3 hazaar" 2750, with only the 3 in digits.
    return Spoken(frozenset({value}), (count - 0.25) * factor, (count + 1) * factor), value, factor


def _numbers_in(text: str) -> list[Spoken]:
    found, end, scale = [], 0, 1
    for match in NUMBER.finditer(text):
        number, value, factor = _number(match)
        # "2 hazaar 500" is one number.
        if found and value < scale and not text[end:match.start()].strip():
            joined = found[-1].values | {value, max(found[-1].values) + value}
            found[-1] = replace(found[-1], values=joined)
        else:
            found.append(number)
        end, scale = match.end(), factor
    return found


def spoken_numbers(texts: list[str]) -> list[Spoken]:
    """Each number said in digits."""
    return [number for text in texts for number in _numbers_in(_nfc(text))]


def _exact(numbers: list[Spoken]) -> set[int]:
    return {round(value * 100) for number in numbers for value in number.values}


def _heard(paise: int, numbers: list[Spoken]) -> bool:
    return any(number.matches(paise) for number in numbers)


def _tokens(texts: list[str]) -> set[str]:
    return {token for text in texts for token in re.split(f"[{SEPARATORS}]+", _nfc(text)) if token}


def _named(entry: Entry, tokens: set[str]) -> bool:
    name = _tokens([entry.item])
    return bool(name) and name <= tokens


def _days_said(texts: list[str], today: date) -> set[date]:
    tokens = _tokens(texts)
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


def _unused(numbers: list[Spoken], actions: list[Action], entries: list[Entry]) -> list[Spoken]:
    targets = [_old(a, entries) for a in actions if a.type != "add"]
    names = [f"{a.item or ''} {a.category or ''}" for a in actions] + [e.item for e in targets]
    used = ({a.amount_paise for a in actions if a.amount_paise is not None}
            | {e.amount_paise for e in targets} | _exact(spoken_numbers(names)))
    return [number for number in numbers if not any(number.matches(paise) for paise in used)]


def _number_words(texts: list[str]) -> bool:
    """A sau, hazaar or lakh said with no digits, as in "dedh sau"."""
    bare = _tokens([NUMBER.sub(" ", _nfc(text)) for text in texts])
    units = tuple(word for word in SCALE if len(word) > 1)
    return any(token.endswith(units) for token in bare)


def _products(numbers: list[Spoken]) -> set[int]:
    """"2 samosa 8 wale" costs 16."""
    pairs = combinations([max(number.values) for number in numbers], 2)
    return {round(first * second * 100) for first, second in pairs}


def contradicted(actions: list[Action], entries: list[Entry], texts: list[str]) -> bool:
    """An amount nobody said, while the digits that were said point elsewhere."""
    numbers = spoken_numbers(texts)
    unsaid = {paise for paise in _new_amounts(actions, entries) if not _heard(paise, numbers)}
    if not unsaid or not numbers:
        return False
    if unsaid & {e.amount_paise for e in entries}:
        return True
    prices = [number for number in numbers if max(number.values) >= SMALLEST_PRICE]
    if prices:
        return bool(_unused(prices, actions, entries))
    return not _number_words(texts) and bool(unsaid - _products(numbers))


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
    if not actions or (all(_heard(paise, numbers) for paise in _new_amounts(actions, entries))
                       and not _unused(numbers, actions, entries)):
        return ""
    # A number before a unit may carry a fraction, so quoting its digits would mislead.
    plain = ", ".join(f"{max(n.values):g}" for n in numbers if n.low is None)
    quoted = f"The numbers the person said include: {plain}. " if plain else ""
    return (f"{quoted}Every price they said needs its own action, and every amount you save must be one "
            "they said, never added up or copied from an entry. A quantity, weight or date is not a price. "
            "Correct your reply, or repeat it if it is right.")


def _settled(action: Action, entries: list[Entry], texts: list[str], today: date) -> bool:
    """Whether the amount or the day said picks this entry out of those sharing its name."""
    old = _old(action, entries)
    others = [e for e in _same_name(old, entries) if e.id != old.id]
    if old.amount_paise in _exact(spoken_numbers(texts)):
        if all(e.amount_paise != old.amount_paise for e in others):
            return True
    return (action.day in (None, old.day) and _days_said(texts, today) == {old.day}
            and all(e.day != old.day for e in others))


def _asked_which(question: str, same: list[Entry], today: date) -> bool:
    amounts, days = _exact(spoken_numbers([question])), _days_said([question], today)
    return sum(e.amount_paise in amounts or e.day in days for e in same) >= 2


def _unsettled(actions: list[Action], entries: list[Entry], talk: list[dict],
               texts: list[str], today: date) -> dict[int, Entry]:
    """Same-named entries among which nothing said picks the one being changed or deleted."""
    same = {}
    for action in (a for a in actions if a.type != "add"):
        shared = _same_name(_old(action, entries), entries)
        if len(shared) > 1 and not _settled(action, entries, texts, today):
            same.update({e.id: e for e in shared})
    asked = talk[-1]["content"] if talk and talk[-1]["role"] == "assistant" else ""
    return {} if _asked_which(asked, list(same.values()), today) else same


def _name_doubt(same: dict[int, Entry], today: date) -> str:
    if not same:
        return ""
    listed = "\n".join(map(entry_line, same.values()))
    return (f"These entries share a name:\n{listed}\nToday is {today.isoformat()} and yesterday was "
            f"{(today - timedelta(1)).isoformat()}. If the person said which one, by day or amount, "
            'or said all of them, repeat your reply. Otherwise reply with status "ask".')


def _retotal_doubt(actions: list[Action], entries: list[Entry], talk: list[dict],
                   texts: list[str], same: dict[int, Entry]) -> str:
    """A new amount on an old entry, unless both that entry's name and old amount were said."""
    said, tokens = _exact(spoken_numbers(texts)), _tokens(texts)
    changed = [_old(a, entries) for a in actions
               if a.type == "change" and a.amount_paise not in (None, _old(a, entries).amount_paise)]
    # A named entry that is already being asked about needs no second question about who it is.
    doubted = [old for old in changed
               if not (_named(old, tokens) and (old.amount_paise in said or old.id in same))]
    if talk or not doubted:
        return ""
    listed = "\n".join(map(entry_line, doubted))
    return (f"This would change the amount on:\n{listed}\nIf the person is correcting this very entry, "
            "naming it in any language or script or pointing back to it, repeat your reply unchanged. "
            "If they spoke of a different thing, gave no new amount in digits or words, or only told of "
            'buying or paying for something without saying an entry is wrong, reply with status "ask".')


def _lookup_doubt(lookup, entries: list[Entry], text: str) -> str:
    if lookup is None or lookup.category or lookup.item:
        return ""
    tokens = _tokens([text])
    named = sorted({e.item for e in entries if _named(e, tokens)})
    if not named:
        return ""
    return (f"The question seems to name {json.dumps(named, ensure_ascii=False)}. If it asks only about "
            "that, set the lookup item or category to match. If it asks about all spending, repeat your reply.")


def doubts(result, entries: list[Entry], talk: list[dict], text: str, today: date) -> str:
    """What the model should check again before this is used, or nothing."""
    actions = result.actions
    texts = [*(turn["content"] for turn in talk if turn["role"] == "user"), text]
    same = _unsettled(actions, entries, talk, texts, today)
    retotal = _retotal_doubt(actions, entries, talk, texts, same)
    # Without digits, the retotal check already covers a changed amount; "repeat it" would undo it.
    unchecked = actions if spoken_numbers(texts) or not retotal else [a for a in actions if a.type == "add"]
    found = (retotal,
             _name_doubt(same, today),
             _amount_doubt(unchecked, entries, texts),
             _lookup_doubt(result.lookup, entries, text))
    return "\n".join(filter(None, found))
