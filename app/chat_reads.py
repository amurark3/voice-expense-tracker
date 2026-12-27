"""Other words for the questions that code answers. Decided by Prism, and never a reason to change anything."""
import re

from app.chat_memory import latest, subject
from app.pot_talk import agreed
from app.sarvam import SarvamUnavailable
from app.speech import NOT_WORDS, YES, tokens
from app.wording import plain

SURE = .8
LOOK = .65  # worries about money stayed below it, and it only shows a habit
_ASKED = {
    "look": "Do they ask where or how they themselves could spend less or save more, or what their habits are?",
    "why": "Do they ask why, or for the figures behind the saving suggestion that was just shown to them?",
    "more": "Do they ask for another suggestion than the one that was just shown to them?",
    "status": "Do they ask how their own try is going, the small limit that they set themselves for this week?",
    "stop": "Do they clearly want to end their own try now, the small limit that they set themselves for this week?",
    "pot": "Do they ask how far they are with the savings goal that was just shown to them?",
    "explain": "Do they ask why the spending that was just shown to them was so high, or what it was made of?",
}
CLEAR = .9
# Prism is less sure of these than their words are: they name the try. Live, plain sentences of these forms scored .25
# and more for how it goes, .47 and more for its end and .82 and more for its beginning.
_TRY = re.compile(plain(r"\btry\b|कोशिश|प्रयत्न|চেষ্টা|முயற்சி|ప్రయత్న|પ્રયત્ન|અજમાવ|ಪ್ರಯತ್ನ|ശ്രമ|ਕੋਸ਼ਿਸ਼|ଚେଷ୍ଟା"))
# The verb comes last in every language but English, so "trying to stop eating out" is not the end of the try.
_ENDS = re.compile(plain(r"\b(?:stop|end|cancel|quit)\b.*\btry\b|\btry\b.*\b(?:stop|end|cancel|quit) (?:it|this|that)\b|"
                         r"कोशिश.*(?:बंद|रोक)|प्रयत्न.*(?:बंद|थांब)|চেষ্টা.*(?:বন্ধ|থামা)|முயற்சி.*(?:நிறுத்|போதும்)|ప్రయత్న.*ఆప|"
                         r"પ્રયત્ન.*(?:બંધ|રોક)|ಪ್ರಯತ್ನ.*(?:ನಿಲ್ಲಿಸ|ಸಾಕು)|ശ്രമ.*നിർത്ത|ਕੋਸ਼ਿਸ਼.*(?:ਬੰਦ|ਰੋਕ)|ଚେଷ୍ଟା.*ବନ୍ଦ"))
_NOT = NOT_WORDS | set(plain("dont wont never mat मत नको ਨਾ மாட்டேன் వద్దు ಬೇಡ വേണ്ട ନାହିଁ").split())
_NEGATED = re.compile(r"n['’]t\b")
NAMED = {"status": .2, "stop": .45, "start": SURE}
HABITS = ("look", "why", "more", "status", "stop")
_ANSWERS = {
    "accept": "The offer is something to try for one week. Does the message clearly agree to begin it now, and say or "
              "ask nothing else?",
    "begin": "They were just told how much they could save by buying one thing less often. Does the message say, in words "
             "of its own and not only yes or okay, that they will try that now, and ask nothing else?",
    "refuse": "Does the message say no, not now, or that they have not decided or thought of anything yet?",
}


def possible(turns):
    """The questions that fit what was shown last."""
    about = subject(turns)
    keys = ["look", "status", *(["stop"] if "try" in about else [])]  # ending one is no matter of guessing
    if "finding" in about:
        keys += ["why", "more"]
    elif about.get("pot"):
        keys.append("pot")
    if latest(turns, "lookup") and about.keys() & {"lookup", "entries"}:
        keys.append("explain")
    return {"read_" + key: _ASKED[key] for key in keys}


def chosen(scores):
    asked = {key.removeprefix("read_"): chance for key, chance in scores.items() if key.startswith("read_")}
    best = max(asked, key=asked.get, default=None)
    return best if best and asked[best] >= {"stop": CLEAR, "look": LOOK}.get(best, SURE) else None


def _negated(text):
    return bool(tokens([text]) & _NOT or _NEGATED.search(plain(text)))


def _said_plainly(text, scores):
    """How the try goes, or its end, when their own words say it and Prism finds nothing likelier."""
    asked = {key.removeprefix("read_"): chance for key, chance in scores.items() if key.startswith("read_")}
    best, said = max(asked, key=asked.get), plain(text)
    if best == "status" and "?" in text and _TRY.search(said) and asked[best] >= NAMED[best]:
        return best
    if best == "stop" and "?" not in text and _ENDS.search(said):
        return best if asked[best] >= (.75 if _negated(text) else NAMED[best]) else None


def _agrees(text, yes, offer):
    """A yes that also tells what to, in a sentence without a no. Before there is a goal, a yes alone answers another
    question."""
    said = tokens([text])
    more = len(said - YES) >= 3 if offer.get("goal_question") else True
    return yes >= NAMED["start"] and more and not _negated(text) and bool(said & YES or _TRY.search(plain(text)))


def about_habits(sarvam, text, talk, turns):
    """A freely worded reply to the offer, or a question about the habit just shown. One quick question to Prism, asked
    only where it is likely and never for a sentence with an amount."""
    offer = talk and talk.get("habit")
    if re.search(r"\d", text) or not (offer or subject(turns).keys() & {"finding", "try"}):
        return None
    if offer and not offer.get("goal_question") and agreed(text):
        return "start"
    # Before they said what they are saving for, the question on the page is another one, so a yes begins nothing.
    accept = "begin" if offer and offer.get("goal_question") else "accept"
    questions = {**possible(turns), **({key: _ANSWERS[key] for key in (accept, "refuse")} if offer else {})}
    state = {"offer": offer["finding"]["text"] if accept == "begin" else talk["question"]} if offer else {}
    try:
        scores = sarvam.decide({**state, "message": text}, questions)
    except SarvamUnavailable:
        return None
    yes, no = scores.get(accept, 0), scores.get("refuse", 0)
    if offer and min(yes, no) <= 1 - SURE:
        if no >= CLEAR:
            return "decline"
        if yes >= CLEAR or _agrees(text, yes, offer):
            return "start" if offer.get("plan") and "?" not in text else None
    wanted = _said_plainly(text, scores) if subject(turns).get("try") else None
    wanted = wanted or chosen(scores)
    return wanted if wanted in HABITS else None
