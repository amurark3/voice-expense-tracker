"""A complete, undated target. A price next to an item alone is still a purchase."""
import re

from app.habit_words import purpose
from app.pot_talk import _finish
from app.pots import checked, icon_for
from app.reply import Understood
from app.rules import InvalidAction
from app.sarvam import SarvamUnavailable
from app.speech import LAKHS, MONEY_WORDS, THOUSANDS, exact, spoken_numbers

_AMOUNT = r"₹?\s*(\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3},\d{3}|\d+)"
_FOR = r"(?:ke liye|के लिए|এর জন্য|জন্য|க்காக|க்கு|ಗಾಗಿ|కోసం|साठी|માટે|വേണ്ടി|ਲਈ|ପାଇଁ)"
# Restore the base noun where the case ending changes the spelling.
_FORMS = {"ਨਵੇਂ ਫੋਨ": "ਨਵਾਂ ਫੋਨ", "নতুন ফোনের": "নতুন ফোন", "புதிய போனு": "புதிய போன்", "ಹೊಸ ಫೋನಿ": "ಹೊಸ ಫೋನ್",
          "പുതിയ ഫോണിന്": "പുതിയ ഫോൺ", "പുതിയ ഫോണിനു": "പുതിയ ഫോൺ", "नए फोन": "नया फोन",
          "नए फ़ोन": "नया फोन", "नये फोन": "नया फोन", "નવા ફોન": "નવો ફોન"}


def undated(text):
    text = " ".join(text.split()).rstrip(".।!")
    match = re.fullmatch(_AMOUNT + r"\s+(?:rupees\s+)?for (?:an? )?(.+)", text, re.I)
    if match:
        amount, name = match.groups()
    elif match := re.fullmatch(r"(.+?)\s*" + _FOR + r"\s+" + _AMOUNT, text):
        name, amount = match.groups()
    elif match := re.fullmatch(_AMOUNT + r"\s+(.+?)\s*" + _FOR, text):
        amount, name = match.groups()
    else:
        return None
    return purpose(f"{_FORMS.get(name, name)}, {amount}")


SMALLEST = 1000_00  # paise. Less is more likely the price of something bought
SURE = .9
_NAMES_GOAL = {"names_goal": "They were asked what they are saving for. Is the message only the answer: `name` is what they "
               "want to save for and `target` the rupees they need, with nothing bought, paid or done yet?"}


# The case ending that "for" leaves behind, so that a goal is called wedding and not "of the wedding".
_ENDINGS = (("য়ের", "য়ে"), ("য়ের", "য়ে"), ("ের", ""), ("த்து", "ம்"), ("ட்டு", "டு"),
            ("ത്തിന്", "ം"), ("ിന്", ""), ("\u200cಗೆ", ""), ("ಗೆ", ""))


def _base(name, glued):
    if name in _FORMS:
        return _FORMS[name]
    if glued == "साठी" and name.endswith("ा") and icon_for(name) == "other":
        return name[:-1]
    return next((name[:-len(ending)] + base for ending, base in _ENDINGS if name.endswith(ending)), name)


def _name(text):
    """What is left of the answer without its amount and the "for"."""
    kept = [w for w in re.sub(r"₹?\s*\d[\d,.]*", " ", text).split() if w.casefold().strip(" ,.।!") not in MONEY_WORDS]
    name = re.sub(r"^(?:it's |its )?(?:for )?(?:an? )?", "", " ".join(kept).strip(" ,.।!-"), flags=re.I)
    match = re.search(r"\s*(" + _FOR + ")$", name)
    return _base(name[:match.start()] if match else name, match and match[1]).strip(" ,")


def answered_goal(sarvam, text, offer, pots, today, language):
    """Any purpose with its amount, in answer to our open question what they are saving for."""
    amounts = exact(spoken_numbers([text]))
    if "?" in text or len(amounts) != 1 or min(amounts) < SMALLEST or any(w in text.casefold() for w in LAKHS | THOUSANDS):
        return None
    name, target = _name(text), amounts.pop()
    try:
        fields = checked(dict(name=name, target=target/100), today)
        state = dict(message=text, name=name, target=target//100)
        if sarvam.decide(state, _NAMES_GOAL).get("names_goal", 0) < SURE:
            return None
    except (InvalidAction, SarvamUnavailable):
        return None
    saves = round((offer.get("finding") or {}).get("saves", 0) * 100)
    fields.update(icon=icon_for(name), **({"monthly": saves} if saves else {}))
    step = _finish(dict(kind="create", fields=fields), pots, today, language)
    return Understood([], step.question, None, pot=step)
