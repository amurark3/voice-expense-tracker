"""What the person said, as code can read it: numbers, days and names."""
import json
import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from app.rules import Action
from app.store import Entry
from app.wording import JOINERS, plain


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text.translate(JOINERS)).casefold()


def _words(listed: str) -> set[str]:
    return set(_nfc(listed).split())


THOUSANDS = _words("hazaar hazar hajar thousand k हज़ार हजार হাজার હજાર ਹਜ਼ਾਰ ஆயிர వేలు వేల వెయ్యి ಸಾವಿರ ആയിര ହଜାର")
LAKHS = _words("lakh lakhs lac लाख লাখ লক্ষ લાખ ਲੱਖ லட்ச లక్ష ಲಕ್ಷ ലക്ഷ ଲକ୍ଷ")
SCALE = {**dict.fromkeys(THOUSANDS, 1000), **dict.fromkeys(LAKHS, 100_000)}
SEPARATORS = r"""\s,.!?।॥|;:'"()/-"""
UNITS = "|".join(sorted(map(re.escape, SCALE), key=len, reverse=True))
# Word stems, so that endings such as "rupaye" and "rupees" match too.
RUPEES = _nfc("rup|taka|रुप|रूप|টাকা|রুপি|ரூபா|రూపా|ರೂಪಾ|രൂപ|રૂપિ|રુપિ|ਰੁਪ|ଟଙ୍କା")
# The whole words, because names such as "Rupa" start like them. "Lac" is also a material.
MONEY_WORDS = (THOUSANDS | LAKHS | _words(
    "rs inr ₹ रु rupee rupees rupaye rupaiya rupaya rupaiye rupiya rupiye rupye taka takar रुपया रुपये रुपए रुपयों रुपयो रुपैया रूपये रूपए रूपया "
    "रुपयांचा रुपयांची रुपयांचे रुपयांना টাকা টাকার টাকায় রুপি রুপির ரூபாய் ரூபாயை ரூபாய்க்கு రూపాయి రూపాయలు రూపాయల రూపాయలకు "
    "ರೂಪಾಯಿ ರೂಪಾಯಿಗಳು ರೂಪಾಯಿಗೆ ರೂಪಾಯಿಯ രൂപ രൂപയുടെ രൂപയ്ക്ക് રૂપિયા રૂપિયો રૂપિયાનો રૂપિયાની રૂપિયાનું રુપિયા ਰੁਪਏ ਰੁਪਈਏ ਰੁਪਿਆ ਰੁਪਈਆ "
    "ଟଙ୍କା ଟଙ୍କାର ଟଙ୍କାକୁ")) - {"lac", "k"}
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
DAY_BEFORE_WORDS = _words(
    "parson parso parsu paramdivse monna munthanal minnanju परसों परवा पोरवा পরশু முந்தாநாள் முந்தாநேத்து మొన్న પરમદિવસે "
    "ಮೊನ್ನೆ മിനിഞ്ഞാന്ന് ਪਰਸੋਂ ପଅରଦିନ "
    "parsocha paramdivsacha porshur monnati monneya munthanalathe minnanjathe পরশুর গতপরশু পরশুদিন পরশুদিনের परवाचा परवाची परवाचे परवाच्या "
    "முந்தாநாளைய முந்தாநேத்தைய முன்தினம் మొన్నటి ಮೊನ್ನೆಯ ಮೊನ್ನಿನ മിനിഞ്ഞാന്നത്തെ മിനിയാന്ന് മിനിയാന്നത്തെ "
    "પરમદિવસ પરમદિવસનો પરમદિવસની પરમદિવસનું પરમદિવસના ਪਰਸੋ ପଅରଦିନର ପଅରିଦିନ ପଅରିଦିନର")
# "the day before yesterday" also has the word for yesterday in it.
BEFORE_YESTERDAY = re.compile(_nfc("day before yesterday|நேற்று முன்தினம்|நேற்றைக்கு முன்தினம்|நேற்று முன் தினம்"))
# How the names of the days start, from Monday on, so that endings match too.
WEEKDAYS = tuple(tuple(_nfc(stems).split()) for stems in (
    "monday somvar somwar somvaar सोमवार সোমবার திங்கட்கிழமை திங்கள்கிழமை సోమవార ಸೋಮವಾರ തിങ്കളാഴ്ച સોમવાર ਸੋਮਵਾਰ ସୋମବାର",
    "tuesday mangalvar mangalwar mangalvaar मंगलवार मंगळवार মঙ্গলবার செவ்வாய்க்கிழமை செவ்வாய்கிழமை మంగళవార ಮಂಗಳವಾರ ചൊവ്വാഴ്ച મંગળવાર "
    "ਮੰਗਲਵਾਰ ମଙ୍ଗଳବାର",
    "wednesday budhvar budhwar budhvaar बुधवार বুধবার புதன்கிழமை బుధవార ಬುಧವಾರ ബുധനാഴ്ച બુધવાર ਬੁੱਧਵਾਰ ਬੁਧਵਾਰ ବୁଧବାର",
    "thursday guruvar guruwar guruvaar brihaspativar veervar गुरुवार गुरूवार बृहस्पतिवार वीरवार বৃহস্পতিবার வியாழக்கிழமை "
    "గురువార ಗುರುವಾರ വ്യാഴാഴ്ച ગુરુવાર ਵੀਰਵਾਰ ਗੁਰੂਵਾਰ ଗୁରୁବାର",
    "friday shukravar shukrawar shukravaar shukrvar शुक्रवार শুক্রবার வெள்ளிக்கிழமை శుక్రవార ಶುಕ್ರವಾರ വെള്ളിയാഴ്ച શુક્રવાર ਸ਼ੁੱਕਰਵਾਰ ਸ਼ੁਕਰਵਾਰ "
    "ଶୁକ୍ରବାର",
    "saturday shanivar shaniwar shanivaar शनिवार শনিবার சனிக்கிழமை శనివార ಶನಿವಾರ ശനിയാഴ്ച શનિવાર ਸ਼ਨੀਵਾਰ ਸ਼ਨਿੱਚਰਵਾਰ ଶନିବାର",
    "sunday ravivar raviwar ravivaar itvar itwar itvaar रविवार इतवार রবিবার ஞாயிற்றுக்கிழமை ఆదివార ಭಾನುವಾರ ರವಿವಾರ ഞായറാഴ്ച રવિવાર ਐਤਵਾਰ "
    "ରବିବାର"))
# Between two prices, these say that the first one was wrong.
NOT_WORDS = _words("nahi nahin no not alla illa नहीं नही না নয় இல்ல இல்லை కాదు ಅಲ್ಲ അല്ല નહીં નહિ ਨਹੀਂ ନୁହେଁ ନାହିଁ")

ENTRY_WORDS = _nfc("entry|एंट्री|एन्ट्री|এন্ট্রি|என்ட்ரி|எண்ட்ரி|ఎంట్రీ|ಎಂಟ್ರಿ|എൻട്രി|એન્ટ્રી|ਐਂਟਰੀ|ଏଣ୍ଟ୍ରି|"
                   "आईडी|আইডি|ஐடி|ఐడి|ಐಡಿ|ഐഡി|આઈડી|ਆਈਡੀ|ଆଇଡି")
NUMBER_WORDS = _nfc("number|नंबर|नम्बर|নম্বর|நம்பர்|నంబర్|నెంబర్|ನಂಬರ್|നമ്പർ|નંબર|ਨੰਬਰ|ନମ୍ବର")
ENTRY_NUMBER = re.compile(
    rf"(?<![a-z])(?:(?:{ENTRY_WORDS})[^\s\d]*|{NUMBER_WORDS}|no\.?|#)[\s:#=(]*(\d+)|(\d+)\s*(?:{NUMBER_WORDS})")


@dataclass(frozen=True)
class Spoken:
    """One number said in digits, with the ways to read it."""
    values: frozenset[float]
    marked: bool = False
    unit: bool = False  # said with a thousand or lakh, so a fraction in words may belong to it


# Someone who agrees says one of the first, and nothing besides but the second and the price itself.
YES = _words("yes yeah yep yup ok okay correct right haan han ha sahi barobar हाँ हां हा सही ठीक हो होय बरोबर হ্যাঁ হ্যা হাঁ ঠিক ஆம் ஆமா ஆமாம் சரி "
             "అవును ఔను సరే హా હા હાં બરાબર સાચું ಹೌದು ಹೂಂ ಸರಿ അതെ അതേ ശരി ਹਾਂ ਹਾਂਜੀ ਠੀਕ ਸਹੀ ହଁ ଠିକ୍ ଠିକ")
_BESIDE_YES = _words("ji jee hai it was is that that's its it's thats bilkul rupees rupaye rs जी है हैं बिल्कुल बिलकुल आहे रुपये रुपए আছে টাকা రూపాయలు అండి "
                     "છે જી રૂપિયા ರೂಪಾಯಿ രൂപ ਜੀ ਹੈ ਰੁਪਏ ଅଛି ଆଜ୍ଞା ଟଙ୍କା ரூபாய்")


def _is_yes(text: str, asked: frozenset[int]) -> bool:
    """Whether it is a yes and nothing more. Another price, or anything else they want, is not."""
    numbers = spoken_numbers([text])
    if exact(numbers) - asked:
        return False
    said = {token for token in tokens([text]) if not token.isdigit()}
    return bool(said & YES) and said <= YES | _BESIDE_YES


@dataclass(frozen=True)
class Speech:
    """What was said, and what it was said about."""
    text: str
    talk: list[dict]
    entries: list[Entry]
    today: date
    language: str
    shown: dict[str, str] = field(default_factory=dict)  # a name as it was said -> as the page shows it
    doubted: frozenset[int] = frozenset()  # the prices that our last question was about
    elsewhere: frozenset[int] = frozenset()  # amounts in paise that belong to a savings goal
    expense_texts: tuple[str, ...] | None = None
    proposal: str = ""  # the actions behind a price question

    @property
    def texts(self) -> list[str]:
        return [*(turn["content"] for turn in self.talk if turn["role"] == "user"), self.text]

    @property
    def question(self) -> str:
        return self.talk[-1]["content"] if self.talk and self.talk[-1]["role"] == "assistant" else ""

    @property
    def whole(self) -> str:
        """The conversation in one line, or only the message when nothing came before it."""
        return " / ".join([*(turn["content"] for turn in self.talk), self.text])

    @property
    def numbers(self) -> list[Spoken]:
        return spoken_numbers(self.texts if self.expense_texts is None else self.expense_texts)

    @property
    def confirmed(self) -> frozenset[int]:
        """A yes or a repetition of the proposed price in the person's own words."""
        if not self.doubted or not self.talk or "?" in self.text or tokens([self.text]) & (NOT_WORDS | {"nai", "kadu"}):
            return frozenset()
        answer = " ".join(in_order(self.text))
        asked = self.doubted & exact(spoken_numbers([self.question]))
        if _is_yes(self.text, asked):
            return asked
        before = " ".join(in_order(self.texts[-2])) if len(self.texts) > 1 else ""
        if answer and (before == answer or before.endswith(" " + answer)) and len(answer.split()) >= 2:
            return self.doubted
        return frozenset()

    def entry(self, action: Action) -> Entry:
        return next(e for e in self.entries if e.id == action.entry_id)

    def names(self, entry: Entry) -> list[str]:
        """What the entry is called: in the words that were said, and as the page shows it."""
        return [entry.item, *shown_as(entry.item, self.shown).values()]


def shown_as(name: str, shown: dict[str, str]) -> dict[str, str]:
    """The name on the page, for the model, when it differs."""
    form = shown.get(name, name)
    return {} if plain(form) == plain(name) else {"shown_as": form}


def entry_line(entry: Entry, shown: dict[str, str]) -> str:
    return json.dumps({"id": entry.id, "item": entry.item, **shown_as(entry.item, shown), "rupees": entry.amount_paise / 100,
                       "date": entry.day.isoformat(), "category": entry.category}, ensure_ascii=False)


def _numbers_in(text: str) -> list[Spoken]:
    found, end, scale = [], 0, 1
    for match in NUMBER.finditer(text):
        factor = SCALE.get(match["unit"], 1)
        value = float(match["digits"].replace(",", "")) * factor
        number = Spoken(frozenset({value}), bool(match["sign"] or match["rupees"]), bool(match["unit"]))
        # "2 hazaar 500" is one number.
        if found and value < scale and not match["sign"] and not text[end:match.start()].strip():
            joined = found[-1].values | {value, max(found[-1].values) + value}
            found[-1] = replace(found[-1], values=joined, marked=found[-1].marked or number.marked)
        else:
            found.append(number)
        # Nothing joins on after the word for rupees.
        end, scale = match.end(), 1 if match["rupees"] else factor
    return found


def shows_entry(text: str, entries: list[Entry]) -> bool:
    """Whether it presents an entry's id as an entry number, which means nothing to the person."""
    shown = {int(before or after) for before, after in ENTRY_NUMBER.findall(_nfc(text))}
    return bool(shown & {e.id for e in entries})


def spoken_numbers(texts: list[str]) -> list[Spoken]:
    """Each number said in digits."""
    return [number for text in texts for number in _numbers_in(_nfc(text))]


def exact(numbers: list[Spoken]) -> set[int]:
    return {round(value * 100) for number in numbers for value in number.values}


def in_order(text: str) -> list[str]:
    """The words, as one spelling each."""
    return [token for token in re.split(f"[{SEPARATORS}]+", _nfc(text)) if token]


def tokens(texts: list[str]) -> set[str]:
    return {token for text in texts for token in in_order(text)}


def named(name: str, text: str) -> bool:
    words = tokens([name])
    return bool(words) and words <= tokens([text])


def is_money(word: str) -> bool:
    """Whether it only belongs to an amount, such as "rupees" or "thousand"."""
    return word in MONEY_WORDS


def _weekday(word: str) -> int | None:
    return next((number for number, stems in enumerate(WEEKDAYS) if word.startswith(stems)), None)


def is_day(word: str) -> bool:
    return word in TODAY_WORDS | YESTERDAY_WORDS | DAY_BEFORE_WORDS or _weekday(word) is not None


def days_said(texts: list[str], today: date) -> set[date]:
    """The days that were named. A weekday may be the latest one or the one a week before."""
    said_as = [in_order(BEFORE_YESTERDAY.sub("parson", _nfc(text))) for text in texts]
    # Some write such a word as two: "param divas".
    words = {word for one in said_as for word in [*one, *map("".join, zip(one, one[1:]))]}
    said = ((TODAY_WORDS, today), (YESTERDAY_WORDS, today - timedelta(1)), (DAY_BEFORE_WORDS, today - timedelta(2)))
    latest = {today - timedelta((today.weekday() - day) % 7) for day in map(_weekday, words) if day is not None}
    return {day for listed, day in said if words & listed} | latest | {day - timedelta(7) for day in latest}
