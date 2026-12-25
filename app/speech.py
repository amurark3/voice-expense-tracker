"""What the person said, as code can read it: numbers, days and names."""
import json
import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import date, timedelta

from app.rules import Action
from app.store import Entry


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _words(listed: str) -> set[str]:
    return set(_nfc(listed).split())


THOUSANDS = _words("hazaar hazar hajar thousand k हज़ार हजार হাজার હજાર ਹਜ਼ਾਰ ஆயிர వేలు వేల వెయ్యి ಸಾವಿರ ആയിര ହଜାର")
LAKHS = _words("lakh lakhs lac लाख লাখ লক্ষ લાખ ਲੱਖ லட்ச లక్ష ಲಕ್ಷ ലക്ഷ ଲକ୍ଷ")
SCALE = {**dict.fromkeys(THOUSANDS, 1000), **dict.fromkeys(LAKHS, 100_000)}
SEPARATORS = r"""\s,.!?।;:'"()/-"""
UNITS = "|".join(sorted(map(re.escape, SCALE), key=len, reverse=True))
# Word stems, so that endings such as "rupaye" and "rupees" match too.
RUPEES = _nfc("rup|taka|रुप|रूप|টাকা|রুপি|ரூபா|రూపా|ರೂಪಾ|രൂപ|રૂપિ|રુપિ|ਰੁਪ|ଟଙ୍କା")
NUMBER = re.compile(
    r"(?P<sign>(?:₹|(?<![a-z])(?:rs|inr)|रु)\.?\s*)?"
    r"(?P<digits>\d{1,3}(?:,\d{2,3})*,\d{3}(?!\d)(?:\.\d+)?|\d+(?:\.\d+)?)"
    rf"(?:\s*(?P<unit>{UNITS})(?![a-z]))?"
    rf"(?P<rupees>\s*(?:₹(?!\s*\d)|(?:rs|inr)(?![a-z])|रु(?!\w)|/-|{RUPEES}))?")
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
    marked: bool = False
    low: float | None = None
    high: float | None = None

    def matches(self, paise: float) -> bool:
        if round(paise) in {round(value * 100) for value in self.values}:
            return True
        return self.low is not None and self.low * 100 <= paise < self.high * 100


@dataclass(frozen=True)
class Speech:
    """What was said, and what it was said about."""
    text: str
    talk: list[dict]
    entries: list[Entry]
    today: date

    @property
    def texts(self) -> list[str]:
        return [*(turn["content"] for turn in self.talk if turn["role"] == "user"), self.text]

    @property
    def question(self) -> str:
        return self.talk[-1]["content"] if self.talk and self.talk[-1]["role"] == "assistant" else ""

    @property
    def numbers(self) -> list[Spoken]:
        return spoken_numbers(self.texts)

    def entry(self, action: Action) -> Entry:
        return next(e for e in self.entries if e.id == action.entry_id)


def entry_line(entry: Entry) -> str:
    return json.dumps({"id": entry.id, "item": entry.item, "rupees": entry.amount_paise / 100,
                       "date": entry.day.isoformat(), "category": entry.category}, ensure_ascii=False)


def _number(match: re.Match) -> tuple[Spoken, float, int]:
    factor = SCALE.get(match["unit"], 1)
    count = float(match["digits"].replace(",", ""))
    number = Spoken(frozenset({count * factor}), bool(match["sign"] or match["rupees"]))
    if match["unit"]:
        # "saadhe 3 hazaar" is 3500 and "paune 3 hazaar" 2750, with only the 3 in digits.
        number = replace(number, low=(count - 0.25) * factor, high=(count + 1) * factor)
    return number, count * factor, factor


def _numbers_in(text: str) -> list[Spoken]:
    found, end, scale = [], 0, 1
    for match in NUMBER.finditer(text):
        number, value, factor = _number(match)
        # "2 hazaar 500" is one number.
        if found and value < scale and not match["sign"] and not text[end:match.start()].strip():
            joined = found[-1].values | {value, max(found[-1].values) + value}
            found[-1] = replace(found[-1], values=joined, marked=found[-1].marked or number.marked)
        else:
            found.append(number)
        # Nothing joins on after the word for rupees.
        end, scale = match.end(), 1 if match["rupees"] else factor
    return found


def spoken_numbers(texts: list[str]) -> list[Spoken]:
    """Each number said in digits."""
    return [number for text in texts for number in _numbers_in(_nfc(text))]


def exact(numbers: list[Spoken]) -> set[int]:
    return {round(value * 100) for number in numbers for value in number.values}


def tokens(texts: list[str]) -> set[str]:
    return {token for text in texts for token in re.split(f"[{SEPARATORS}]+", _nfc(text)) if token}


def named(entry: Entry, text: str) -> bool:
    name = tokens([entry.item])
    return bool(name) and name <= tokens([text])


def days_said(texts: list[str], today: date) -> set[date]:
    words = tokens(texts)
    said = ((TODAY_WORDS, today), (YESTERDAY_WORDS, today - timedelta(1)))
    return {day for listed, day in said if words & listed}
