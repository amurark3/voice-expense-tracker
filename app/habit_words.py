"""Whole utterances only. A fragment, a question or a mixed request never grants permission, and an expense is not ours."""
import re

from app.goal_signs import _signs, never_mind
from app.i18n import LANGUAGES, strings
from app.income_words import HOW_MUCH, KINDS, NUMBER_WORD, OUT
from app.rules import MAX_ITEM
from app.speech import MONEY_WORDS, YES, tokens
from app.wording import plain

_LOOK = """
मैं कहाँ बचा सकता हूँ|मैं कहाँ बचा सकती हूँ|কী করে টাকা বাঁচাব|पैसे कुठे वाचतील|డబ్బు ఎలా మిగులుతుంది
எப்படி மிச்சம் பிடிக்கலாம்|હું ક્યાં બચાવી શકું|ಹಣ ಹೇಗೆ ಉಳಿಸೋದು|എങ്ങനെ പണം ലാഭിക്കാം|ਪੈਸੇ ਕਿਵੇਂ ਬਚਾਵਾਂ|କେମିତି ଟଙ୍କା ବଞ୍ଚାଇବି
where can i save|how do i save more|what are my habits|what are my spending habits|how can i save more
how can i save money|how can i save more money|where can i cut back|where can i save money|show my habits
how do i save more money|how do i save money|how to save more|show me my spending habits|my spending habits
main kahan bachat kar sakta hoon|paise kaise bachau|aur paise kaise bachau|meri aadatein kya hain
main kahan bachat kar sakti hoon|main kahan bachat karoon|main kahan bacha sakta hoon|main kahan bacha sakti hoon
kahan bachat ho sakti hai|kahan bachat karoon|paise kaise bachaun|aur bachat kaise karoon|meri habits kya hain
कहाँ बचत हो सकती है|मेरी हैबिट्स क्या हैं
मैं कहाँ बचत कर सकता हूँ|मैं कहां बचत कर सकता हूं|मैं कहाँ बचत कर सकती हूँ|कहाँ बचत करूँ|पैसे कैसे बचाऊँ
मैं और पैसे कैसे बचाऊँ|और बचत कैसे करूँ|मेरी आदतें क्या हैं|मेरी खर्च करने की आदतें क्या हैं|मैं और पैसे कैसे बचाऊं
কীভাবে আরও টাকা বাঁচাব|কোথায় টাকা বাঁচাতে পারি|আমার খরচের অভ্যাস কেমন|আমার অভ্যাস কী|আরও কীভাবে সঞ্চয় করব
எப்படி இன்னும் சேமிக்கலாம்|எங்கே சேமிக்கலாம்|என் செலவு பழக்கம் எப்படி|எப்படி அதிகம் சேமிப்பது|என் பழக்கங்கள் என்ன
ఇంకా ఎలా ఆదా చేయాలి|ఎక్కడ డబ్బు ఆదా చేయగలను|నా అలవాట్లు ఏమిటి|నా ఖర్చు అలవాట్లు ఎలా ఉన్నాయి
मी कुठे पैसे वाचवू शकतो|मी कुठे पैसे वाचवू शकते|आणखी बचत कशी करू|माझ्या सवयी काय आहेत
હું ક્યાં બચત કરી શકું|વધુ બચત કેવી રીતે કરું|મારી ટેવો શું છે|મારી ખર્ચ કરવાની ટેવ કેવી છે
ಇನ್ನಷ್ಟು ಹಣ ಹೇಗೆ ಉಳಿಸಲಿ|ನಾನು ಎಲ್ಲಿ ಉಳಿಸಬಹುದು|ನನ್ನ ಅಭ್ಯಾಸಗಳು ಯಾವುವು|ನನ್ನ ಖರ್ಚಿನ ಅಭ್ಯಾಸ ಹೇಗಿದೆ
എങ്ങനെ കൂടുതൽ പണം ലാഭിക്കാം|എവിടെ പണം ലാഭിക്കാം|എന്റെ ശീലങ്ങൾ എന്തൊക്കെയാണ്|എന്റെ ചെലവ് ശീലം എങ്ങനെയാണ്
ਮੈਂ ਕਿੱਥੇ ਬੱਚਤ ਕਰ ਸਕਦਾ ਹਾਂ|ਮੈਂ ਕਿੱਥੇ ਬੱਚਤ ਕਰ ਸਕਦੀ ਹਾਂ|ਹੋਰ ਪੈਸੇ ਕਿਵੇਂ ਬਚਾਵਾਂ|ਮੇਰੀਆਂ ਆਦਤਾਂ ਕੀ ਹਨ
ମୁଁ କେଉଁଠି ସଞ୍ଚୟ କରିପାରିବି|ଆଉ କେମିତି ଟଙ୍କା ବଞ୍ଚାଇବି|ମୋ ଅଭ୍ୟାସ କଣ
"""
_BEGIN = """
i'll try it|ill try it|i will try it|let's try it|let us try it|start the try|i'll give it a try
main koshish karunga|main koshish karungi|main try karunga|main try karungi|try karte hain|chaliye try karte hain|मैं कोशिश करूँगा|मैं कोशिश करूंगा|मैं कोशिश करूँगी|मैं कोशिश करूंगी
मैं आज़माऊँगा|कोशिश करता हूँ|कोशिश करती हूँ|चलिए कोशिश करते हैं|कोशिश शुरू करो
চেষ্টা করব|আমি চেষ্টা করব|চেষ্টা করে দেখব|முயற்சி செய்கிறேன்|முயற்சி செய்து பார்க்கிறேன்|செய்து பார்க்கிறேன்
ప్రయత్నిస్తాను|నేను ప్రయత్నిస్తాను|చేసి చూస్తాను|मी प्रयत्न करेन|करून पाहतो|करून पाहते|હું પ્રયત્ન કરીશ|કરી જોઈશ
ಪ್ರಯತ್ನಿಸುತ್ತೇನೆ|ನಾನು ಪ್ರಯತ್ನಿಸುತ್ತೇನೆ|ಮಾಡಿ ನೋಡುತ್ತೇನೆ|ശ്രമിക്കാം|ഞാൻ ശ്രമിക്കാം|ചെയ്തു നോക്കാം
ਮੈਂ ਕੋਸ਼ਿਸ਼ ਕਰਾਂਗਾ|ਮੈਂ ਕੋਸ਼ਿਸ਼ ਕਰਾਂਗੀ|ਮੈਂ ਕਰ ਕੇ ਵੇਖਾਂਗਾ|ମୁଁ ଚେଷ୍ଟା କରିବି|ଚେଷ୍ଟା କରିବି
"""
_STATUS = """
how is my try going|how's my try going|how is the try going|how am i doing on my try|my try status
meri koshish kaisi chal rahi hai|mera try kaisa chal raha hai|मेरी कोशिश कैसी चल रही है|कोशिश कैसी चल रही है|আমার চেষ্টা কেমন চলছে
என் முயற்சி எப்படி போகிறது|என் முயற்சி எப்படி இருக்கிறது|నా ప్రయత్నం ఎలా సాగుతోంది|నా ప్రయత్నం ఎలా ఉంది
माझा प्रयत्न कसा चाललाय|माझा प्रयत्न कसा चालला आहे|મારો પ્રયત્ન કેવો ચાલે છે|ನನ್ನ ಪ್ರಯತ್ನ ಹೇಗೆ ಸಾಗಿದೆ
എന്റെ ശ്രമം എങ്ങനെ പോകുന്നു|ਮੇਰੀ ਕੋਸ਼ਿਸ਼ ਕਿਵੇਂ ਚੱਲ ਰਹੀ ਹੈ|ମୋ ଚେଷ୍ଟା କେମିତି ଚାଲିଛି
"""
_STOP = """
stop the try|stop my try|cancel the try|end the try|koshish band karo|try band karo|yeh try rok do|कोशिश बंद करो|कोशिश रोक दो|मेरी कोशिश रोक दो
চেষ্টা বন্ধ করো|চেষ্টা থামাও|முயற்சியை நிறுத்து|முயற்சியை நிறுத்துங்கள்|ప్రయత్నం ఆపు|ప్రయత్నం ఆపండి
प्रयत्न थांबवा|प्रयत्न थांबव|પ્રયત્ન બંધ કરો|ಪ್ರಯತ್ನ ನಿಲ್ಲಿಸು|ಪ್ರಯತ್ನ ನಿಲ್ಲಿಸಿ|ശ്രമം നിർത്തൂ|ശ്രമം നിർത്തുക
ਕੋਸ਼ਿਸ਼ ਬੰਦ ਕਰੋ|ਕੋਸ਼ਿਸ਼ ਰੋਕੋ|ଚେଷ୍ଟା ବନ୍ଦ କର|ଚେଷ୍ଟା ବନ୍ଦ କରନ୍ତୁ
"""


def _clean(text):
    return " ".join(plain(text).replace("’", "'").split()).strip(" .।!?")


_PHRASES = {_clean(phrase): kind for kind, phrases in (
    ("look", _LOOK), ("start", _BEGIN), ("status", _STATUS), ("stop", _STOP))
    for phrase in re.split(r"[|\n]", phrases) if phrase}
_UNCLEAR = re.compile(r"\b(?:(?:the|my) try|try it|koshish)\b|कोशिश|प्रयत्न|চেষ্টা|முயற்சி|ప్రయత్న|"
                      r"પ્રયત્ન|ಪ್ರಯತ್ನ|ശ്രമം|ਕੋਸ਼ਿਸ਼|ଚେଷ୍ଟା")
# Beside a yes, any of these takes it back.
_REFUSED = _signs("""no not don't dont never cancel stop remove delete drop nahi nahin mat na hata* mita* band_kar*
नहीं नही मत ना न हटा* मिटा* बंद रोक* रद्द না নয় মুছ* বাদ বন্ধ থামা* இல்ல இல்லை வேண்டாம் வேணாம் நீக்க* அழி* நிறுத்* కాదు లేదు వద్దు తొలగి* తీసేయ* తీసెయ్య* ఆపు ఆపండి
नाही नको काढ* हटव* थांब* ના નહીં નહિ નથી કાઢ* હટાવ* બંધ ಬೇಡ ಇಲ್ಲ ಅಲ್ಲ ಅಳಿಸ* ತೆಗೆ* ನಿಲ್ಲಿಸ* വേണ്ട ഇല്ല അല്ല നീക്ക* ഒഴിവാക്ക* നിർത്ത*
ਨਹੀਂ ਨਾ ਹਟਾ* ਮਿਟਾ* ਬੰਦ ਰੋਕ* ନାହିଁ ନା ନୁହେଁ ହଟା* ବାଦ ଲିଭା* ବନ୍ଦ""")
_MONEY = MONEY_WORDS


_LATER = {plain(s) for s in (
    "no", "nothing yet", "not now", "abhi nahi", "abhi kuch nahi", "अभी नहीं", "अभी कुछ नहीं", "এখনও কিছু না",
    "இப்போதைக்கு எதுவும் இல்லை", "ఇప్పటికి ఏమీ లేదు", "अजून काही नाही", "હજી કંઈ નહીં",
    "ಸದ್ಯ ಏನೂ ಇಲ್ಲ", "ഇപ്പോൾ ഒന്നുമില്ല", "ਹਾਲੇ ਕੁਝ ਨਹੀਂ", "ଏବେ କିଛି ନାହିଁ")}
_LATER.update(_clean(strings(code)["habits_keep_now"]) for code in LANGUAGES)


LARGE = 5000_00  # paise. From here on, an answer to "what would you like it for?" is asked about, whatever its name
SMALLEST_GOAL = 1000_00  # paise. "Mobile 299" is more likely a recharge than something to save for


# Whole answers to "a goal, or something you spent?". The other answer needs a category, so the model reads it.
_A_GOAL = {_clean(phrase) for phrase in """goal|a goal|it's a goal|it is a goal|a goal to save for|to save for|saving
goal hai|yeh goal hai|savings goal|bachat|bachat ke liye|bachat ka goal
लक्ष्य|लक्ष्य है|बचत का लक्ष्य|बचत का लक्ष्य है|यह लक्ष्य है|बचत|লক্ষ্য|জমানোর লক্ষ্য|এটা লক্ষ্য|இலக்கு|சேமிக்க வேண்டிய இலக்கு|இது இலக்கு
లక్ష్యం|దాచుకోవాల్సిన లక్ష్యం|ఇది లక్ష్యం|ध्येय|ध्येय आहे|बचतीचं ध्येय|बचतीचं ध्येय आहे|લક્ષ્ય|લક્ષ્ય છે|બચતનું લક્ષ્ય|ಗುರಿ|ಉಳಿತಾಯದ ಗುರಿ|ಇದು ಗುರಿ
ലക്ഷ്യം|ലക്ഷ്യമാണ്|പണം മാറ്റിവയ്ക്കാനുള്ള ലക്ഷ്യം|ਟੀਚਾ|ਟੀਚਾ ਹੈ|ਬੱਚਤ ਦਾ ਟੀਚਾ|ଲକ୍ଷ୍ୟ|ସଞ୍ଚୟର ଲକ୍ଷ୍ୟ""".replace("\n", "|").split("|")}


def _asks_or_tells(said):
    """An amount or a "how much" makes it an expense or a question about them."""
    return bool(re.search(r"\d", said) or tokens([said]) & _MONEY or NUMBER_WORD.search(said) or HOW_MUCH.search(said))


def _reply(text, said, offer):
    """What it says to our open question, or None when it is about something else."""
    goal = offer.get("goal_question")
    fields = goal and purpose(text)
    if fields:
        return "purpose" if fields["target"] >= SMALLEST_GOAL else "which"
    if goal and large(text):
        return "which"
    if said in YES | {"yes please", "हाँ जी", "हां जी", "haan ji"} and "?" not in text:
        return "expired" if goal else "start"
    if never_mind(text) or said in _LATER:
        return "decline"
    agrees = bool(tokens([said]) & YES)
    if agrees and _REFUSED.search(said) or goal and "?" in text and purpose(text.rstrip("? ")):
        return "unclear"
    if _asks_or_tells(said):
        return None
    unclear = agrees or said.startswith(("no ", "not ")) or goal and names_goal(said) or _UNCLEAR.search(said)
    return "unclear" if unclear else None


def intent(text, talk):
    """talk: the conversation while its question is open. Whatever is not certainly about habits is for the model."""
    said = _clean(text)
    kind = _PHRASES.get(said)
    if kind in ("start", "stop") and "?" in text:
        return "unclear"
    if kind:
        return kind
    if talk and talk.get("meant") and said in _A_GOAL and "?" not in text:
        return "goal"
    offer = talk and talk.get("habit")
    return _reply(text, said, offer) if offer else None


# Names alone and amounts alone are never permission. Require a complete answer to the purpose question.
_NAMES = {
    "phone": """phone|new phone|mobile|mobile phone|naya phone|फोन|फ़ोन|नया फोन|मोबाइल|ফোন|নতুন ফোন|மொபைல்|போன்|புதிய போன்|ఫోన్|కొత్త ఫోన్|नवीन फोन|ફોન|નવો ફોન|ಫೋನ್|ಹೊಸ ಫೋನ್|ഫോൺ|പുതിയ ഫോൺ|ਫੋਨ|ਨਵਾਂ ਫੋਨ|ଫୋନ|ନୂଆ ଫୋନ""",
    "trip": "trip|goa trip|holiday|ghoomna|ghoomne jana|सैर|यात्रा|गोवा|ভ্রমণ|பயணம்|ప్రయాణం|सहल|પ્રવાસ|ಪ್ರವಾಸ|യാത്ര|ਸਫ਼ਰ|ଯାତ୍ରା"
            "|घूमने जाना|ફરવા જવું|ਘੁੰਮਣ ਜਾਣਾ|বেড়াতে যাওয়া|ବୁଲିବାକୁ ଯିବା",
    "emergency": "emergencies|emergency|आपातकाल|मुसीबत|জরুরি প্রয়োজন|அவசரம்|అత్యవసరం|अडचण|કટોકટી|ತುರ್ತು|അടിയന്തരാവശ്യം|ਐਮਰਜੈਂਸੀ|ଜରୁରୀ କାମ"
                 "|अचानक ज़रूरत के लिए|अचानक अडचण आल्यास|અચાનક જરૂર પડે ત્યારે|ਅਚਾਨਕ ਲੋੜ ਲਈ|ହଠାତ୍ ଦରକାର ପାଇଁ|ತುರ್ತು ಅಗತ್ಯಕ್ಕೆ",
}
_PURPOSE = {plain(name): icon for icon, values in _NAMES.items() for name in values.split("|")}
for code in LANGUAGES:
    labels = strings(code)
    _PURPOSE.update({plain(labels["goals_"+icon]): icon for icon in _NAMES})
_TARGET = re.compile(r"(.+?)(?:,\s*|\s+)₹?\s*(\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3},\d{3}|\d+)(?:\.(\d{1,2}))?")


def purpose(text):
    answer = text.strip().rstrip("।!").strip()
    m = _TARGET.fullmatch(answer)
    if not m:
        return None
    name = re.sub(r"^(?:a |an |for )", "", m[1].strip(), flags=re.I)
    icon = _PURPOSE.get(plain(name))
    if not icon:
        return None
    amount = int(m[2].replace(",", ""))*100+int((m[3] or "0").ljust(2, "0"))
    if 0 < amount <= 100000000:
        return dict(name=name, target=amount, icon=icon)


_INCOME = [KINDS[kind] for kind in ("salary", "interest", "other")]
_FOR = re.compile(r"^(?:for|to save for)\s+|\s+(?:ke liye|के लिए|के लिये|এর জন্য|জন্য|కోసం|માટે|ਲਈ|ਵਾਸਤੇ|ପାଇଁ|साठी)$", re.I)
_RUPEES = re.compile(r"\s*(?:rupees?|rupaye|rs\.?|inr|रुपये|रुपए|रुपया|रूपये|টাকা|ரூபாய்|రూపాయలు|రూపాయల|રૂપિયા|ರೂಪಾಯಿ|രൂപ|ਰੁਪਏ|ଟଙ୍କା)$", re.I)


def large(text):
    """A name we do not know with an amount too large to save without asking: "My sister's wedding, 40,000"."""
    answer = _RUPEES.sub("", text.strip().rstrip("।!.").strip())
    m = _TARGET.fullmatch(answer)
    name = m and _FOR.sub("", m[1].strip(" ,"))
    said = plain(name or "")
    if not name or re.search(r"[\d?;।]", said) or OUT.search(said) or any(k.search(said) for k in _INCOME):
        return None
    amount = int(m[2].replace(",", ""))*100+int((m[3] or "0").ljust(2, "0"))
    return dict(name=name[:MAX_ITEM], target=amount) if LARGE <= amount <= 100000000 else None


def names_goal(said):
    """A purpose without its amount."""
    return re.sub(r"^(?:a |an |for )", "", said) in _PURPOSE
