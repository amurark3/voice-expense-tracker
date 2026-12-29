"""The words for an insight: facts from our own templates, and a model's action only when nothing in it is unproven."""
import re
import unicodedata

from app.equivalents import LATIN, LATIN_WORD, RUPEES, SCRIPTS, _odd_signs
from app.habit_private import private
from app.habit_text import cash, figure
from app.i18n import LATIN_LETTERS, strings
from app.insight_rules import DAYS, WEEKEND, Insight, recent
from app.names import find_name
from app.plain_words import AND_WORDS
from app.speech import in_order
from app.wording import has_words, plain, untagged

MOST_WORDS, MOST_LETTERS = 20, 160
_MONEY = re.compile("रुप|रूप|টাকা|রুপ|ரூபா|రూపా|રૂપિ|ರೂಪಾ|രൂപ|ਰੁਪ|ଟଙ୍କ")
_CALENDAR = re.compile(r"\b(?:mon|tues?|wednes|thurs?|fri|satur|sun)days?\b|\bweek-?(?:end|day)s?\b|"
                       r"\b(?:som|mangal|budh|guru|shukra|shani|ravi|it)[vw]aa?r\b|\b(?:jan|feb)(?:ruary)?\b|"
                       r"\b(?:january|march|april|june|july|august|september|october|november|december|dec|nov|oct|sept?)\b", re.I)
_BORROWED = re.compile("संडे|सन्डे|मंडे|मन्डे|ट्यूज़डे|ट्यूजडे|वेडनेसडे|थर्सडे|फ्राइडे|फ़्राइडे|सैटरडे|इतवार|वीकेंड|वीकेन्ड|উইকেন্ড|সানডে|சண்டே|வார இறுதி|"
                       "వీకెండ్|సండే|વીકેન્ડ|ವೀಕೆಂಡ್|വീക്കെൻഡ്|ਵੀਕੈਂਡ|ୱିକେଣ୍ଡ")
_SCOLDING = re.compile(r"\b(?:wast\w*|should|must|lazy|greedy|careless|bad|guilt\w*|unhealthy|junk|addict\w*|shame\w*|"
                       r"fi[zj]ool\w*|faltu|bekaa?r|barbaa?d\w*|aalsi|laalach\w*|lalach\w*|ghalat|galat)\b|"
                       "फिजूल|फिज़ूल|फ़िज़ूल|बर्बाद|बरबाद|आलसी|लालच|वायफळ|उधळ|অপচয়|বাজে|வீண்|వృథా|దుబారా|વેડફ|ફિજૂલ|ದುಂದು|ವ್ಯರ್ಥ|"
                       "പാഴ|ധൂർത്ത|ਫ਼ਜ਼ੂਲ|ਫਜ਼ੂਲ|ਬਰਬਾਦ|ଅପଚୟ", re.I)
_HEALTHY = re.compile(r"\b(?:gym|yoga|exercise|workout|meals?|milk|vegetables|sabzi|doodh|kasrat|vyayam)\b|जिम|व्यायाम|कसरत|दूध|सब्ज़ी|सब्जी|ஜிம்|జిమ్", re.I)

_BOTH = re.compile(plain(r"\b(?:both|dono|donon)\b|दोनों|दोन्ही|দুটোই|দুটোকে|দুটোর|দুটিই|উভয়|இரண்டும்|இரண்டையும்|இரண்டுக்கும்|రెండూ|రెండిం|બંને|બન્ને|"
                   "ಎರಡೂ|ಎರಡನ್ನೂ|ಎರಡಕ್ಕೂ|രണ്ടും|രണ്ടിനും|ਦੋਵੇਂ|ਦੋਵਾਂ|ਦੋਨੋਂ|ଦୁଇଟିଯାକ|ଉଭୟ"))


def _when(insight: Insight, words) -> str:
    if insight.when == WEEKEND:
        return words["insight_weekend"]
    return words["habits_weekdays"].split()[DAYS.index(insight.when)] if insight.when else ""


def _gaps(insight: Insight, words) -> dict[str, str]:
    a, b = insight.names
    return dict(a=a, b=b, day=_when(insight, words), n=figure(words, insight.fewer), some=figure(words, insight.counts[0]),
                all=figure(words, insight.counts[1]), low=cash(words, insight.prices[0]//100*100), high=cash(words, insight.prices[1]//100*100))


def _begun(text: str, language: str) -> str:
    """A sentence in Latin letters that starts with a name typed as "bus" gets its capital. "eBus" keeps its own."""
    first = text.partition(" ")[0]
    return text[:1].upper() + text[1:] if language in LATIN_LETTERS and first.islower() else text


def swap_label(fewer: int, name: str, words) -> str:
    """The same number that the saving is worked out from, by the week where it divides."""
    key, n = ("week", fewer//4) if fewer % 4 == 0 else ("four", fewer)
    if n == 1:
        key += "_one"
    return words["insight_swap_"+key].format(n=figure(words, n), name=name)


def swap(insight: Insight, language: str) -> str:
    words = strings(language)
    if insight.kind in ("overlap", "instead"):
        one = "_one" if insight.kind == "instead" and insight.fewer == 1 else ""
        return _begun(words[f"insight_swap_{insight.kind}{one}"].format(**_gaps(insight, words)), language)
    return swap_label(insight.fewer, insight.names[1], words)


def view(insight: Insight, language: str, rule: str | None = None) -> dict:
    """rule: the finding of the rules whose week-long try fits this too."""
    words = strings(language)
    gaps = _gaps(insight, words)
    said = {part: _begun(words[f"insight_{part}_{insight.kind}"].format(**gaps), language) for part in ("title", "fact", "do")}
    rows = sorted(insight.rows, key=lambda e: (e.day, e.id))
    return dict(id=insight.id, kind=insight.kind, title=said["title"], fact=said["fact"], action=insight.action or said["do"],
                swap=swap(insight, language), saves=insight.saves/100, yearly=insight.saves*12/100, finding=rule,
                entries=[dict(date=str(e.day), item=e.item, amount=e.amount_paise/100) for e in rows],
                days=[str(day) for day in insight.days])


def _names_a_day(text: str, insight: Insight, words) -> bool:
    """A weekday or month is only true where the insight is about that very time."""
    if insight.when:
        text = text.replace(plain(_when(insight, words)), " ")
    named = [*words["habits_weekdays"].split(), *(words[f"month_{n}"] for n in range(1, 13))]
    tokens = text.split()
    # "May" is also a word.
    local = {plain(name) for name in named} - {"may"}
    return bool(_CALENDAR.search(text) or _BORROWED.search(text)
                or any(token.startswith(name) for token in tokens for name in local))


def _foreign(text: str, language: str) -> bool:
    letters = [c for c in text if unicodedata.category(c)[0] in "LM" and c not in "\u200c\u200d"]
    own = re.compile(f"[{LATIN if language in LATIN_LETTERS else SCRIPTS[language][1]}]")
    return not letters or not all(map(own.match, letters)) or language not in LATIN_LETTERS and bool(LATIN_WORD.search(text))


def _less_of_both(text: str, insight: Insight) -> bool:
    """Whether both things are to go, joined by "and" or a word for "both". The saving is only about one of them."""
    if insight.kind not in ("together", "instead"):
        return False
    if _BOTH.search(plain(text)):
        return True
    words = in_order(text)
    spans = []
    for name in insight.names:
        found = find_name(name, text).split()
        start = next((n for n in range(len(words)) if found and words[n:n+len(found)] == found), None)
        if start is None:
            return False
        spans.append((start, start+len(found)))
    (_, end), (start, _) = sorted(spans)
    return set(words[end:start]) <= AND_WORDS


def fault(action, insight: Insight, entries, today, language: str) -> str | None:
    """Why the sentence of the model cannot be shown, or None."""
    if not isinstance(action, str) or not action.strip():
        return "no sentence"
    text, words = unicodedata.normalize("NFC", action.strip()), strings(language)
    if len(text.split()) > MOST_WORDS or len(text) > MOST_LETTERS or "\n" in text:
        return "too long"
    if _odd_signs(text) or untagged(text) != text or any(unicodedata.category(c)[0] == "C" and c not in "\u200c\u200d" for c in text):
        return "markup"
    if _less_of_both(text, insight):
        return "less of both"
    others = {untagged(e.item) for e in recent(entries, today)} - {untagged(e.item) for e in (*insight.rows, *insight.target)}
    if any(name and has_words(text, name) for name in others):
        return "names something else"
    rest = plain(text)
    for name in sorted({*insight.names, *(untagged(e.item) for e in insight.rows)}, key=len, reverse=True):
        rest = rest.replace(plain(name), " ")
    if set(re.findall(r"\d+", rest)) - {str(insight.fewer), figure(words, insight.fewer)}:
        return "an unproven number"
    if RUPEES.search(rest) or _MONEY.search(rest):
        return "an amount of money"
    if _names_a_day(rest, insight, words):
        return "an unproven day"
    if _foreign(rest, language):
        return "letters of another script"
    if _SCOLDING.search(rest):
        return "scolds"
    if private(rest) or _HEALTHY.search(rest):
        return "touches what matters"
    return None
