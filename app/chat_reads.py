"""Other words for the questions that code answers. Decided by Prism, and never a reason to change anything."""
import re

from app.chat_memory import latest, subject
from app.pot_talk import agreed
from app.sarvam import SarvamUnavailable

SURE = .8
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
HABITS = ("look", "why", "more", "status", "stop")
_ANSWERS = {
    "accept": "The offer is something to try for one week. Does the message clearly agree to begin it now, and say or "
              "ask nothing else?",
    "refuse": "Does the message say no, not now, or that they have not decided or thought of anything yet?",
}


def possible(turns):
    """The questions that fit what was shown last."""
    about = subject(turns)
    keys = ["look", "status", "stop"]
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
    return best if best and asked[best] >= (CLEAR if best == "stop" else SURE) else None


def about_habits(sarvam, text, talk, turns):
    """A freely worded reply to the offer, or a question about the habit just shown. One quick question to Prism, asked
    only where it is likely and never for a sentence with an amount."""
    offer = talk and talk.get("habit")
    if re.search(r"\d", text) or not (offer or subject(turns).keys() & {"finding", "try"}):
        return None
    if offer and not offer.get("goal_question") and agreed(text):
        return "start"
    questions = {**possible(turns), **(_ANSWERS if offer else {})}
    try:
        scores = sarvam.decide({"offer": talk["question"] if offer else None, "message": text}, questions)
    except SarvamUnavailable:
        return None
    accept, refuse = scores.get("accept", 0), scores.get("refuse", 0)
    if offer and max(accept, refuse) >= CLEAR and min(accept, refuse) <= 1 - SURE:
        if refuse > accept:
            return "decline"
        # No try begins before they said what they are saving for, and none from a question.
        return "start" if offer.get("plan") and not offer.get("goal_question") and "?" not in text else None
    wanted = chosen(scores)
    return wanted if wanted in HABITS else None
