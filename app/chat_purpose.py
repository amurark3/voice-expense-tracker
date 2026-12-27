"""A complete, undated target. A price next to an item alone is still a purchase."""
import re

from app.habit_words import _RUPEES, LARGE, SMALLEST_GOAL, purpose

_AMOUNT = r"₹?\s*(\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3},\d{3}|\d+)"
_FOR = r"(?:ke liye|के लिए|এর জন্য|জন্য|க்காக|க்கு|ಗಾಗಿ|ಗೆ|(?<=ിന്)|కోసం|साठी|માટે|വേണ്ടി|ਲਈ|ପାଇଁ)"
# Restore the base noun where the case ending changes the spelling.
_FORMS = {"ਨਵੇਂ ਫੋਨ": "ਨਵਾਂ ਫੋਨ", "নতুন ফোনের": "নতুন ফোন", "புதிய போனு": "புதிய போன்", "புது போனு": "புதிய போன்", "ಹೊಸ ಫೋನ್\u200c": "ಹೊಸ ಫೋನ್", "ಹೊಸ ಫೋನಿ": "ಹೊಸ ಫೋನ್",
          "പുതിയ ഫോണിന്": "പുതിയ ഫോൺ", "പുതിയ ഫോണിനു": "പുതിയ ഫോൺ", "नए फोन": "नया फोन",
          "नए फ़ोन": "नया फोन", "नये फोन": "नया फोन", "નવા ફોન": "નવો ફોન"}


def undated(text, asked=False):
    """asked: they answer what they are saving for. Otherwise a small amount for a phone may well be a repair or a bill,
    so the model reads it."""
    text = _RUPEES.sub("", " ".join(text.split()).rstrip(".।!"))
    match = re.fullmatch(_AMOUNT + r"\s+(?:rupees\s+)?for (?:an? )?(.+)", text, re.I)
    if match:
        amount, name = match.groups()
    elif match := re.fullmatch(r"for (?:an? )?(.+?),?\s+" + _AMOUNT, text, re.I):
        name, amount = match.groups()
    elif match := re.fullmatch(r"(.+?)\s*" + _FOR + r"\s+" + _AMOUNT, text):
        name, amount = match.groups()
    elif match := re.fullmatch(_AMOUNT + r"\s+(.+?)\s*" + _FOR, text):
        amount, name = match.groups()
    else:
        return None
    fields = purpose(f"{_FORMS.get(name, name)}, {amount}")
    return fields if fields and fields["target"] >= (SMALLEST_GOAL if asked else LARGE) else None
