"""What a well-known shop sells. The phone gets the same words, so that no name has to be sent to ask."""
import re

from app.statement_shops import RULES


def category(name, learned):
    """What the person chose for this name before, else what is known about the shop, else None."""
    name = name.casefold()
    if name in learned:
        return learned[name]
    return next((key for key, words in RULES.items() if re.search(r"\b(" + words + r")\b", name)), None)
