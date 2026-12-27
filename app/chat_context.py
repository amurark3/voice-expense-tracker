"""The second reading has only typed filters. Its result may never authorize a write."""
import json
import re

from app.interpret import NotUnderstood, Understood
from app.sarvam import SarvamUnavailable

SHORT = 3
_LEANS = re.compile(r"(?:and|what about|how about|then|also|और|আর|மற்றும்|మరి|आणि|અને|ಮತ್ತೆ|ਤੇ|ਅਤੇ|ଆଉ)\s", re.I)


def _is_half(text):
    """Whether it may need the question before. An amount would make it something new."""
    short = not text.isascii() and len(text.split()) <= SHORT
    return not re.search(r"\d", text) and (short or bool(_LEANS.match(text)))


def leans(text):
    """Whether it is certainly half a question. "Tea forty" and "remove the tea" are just as short, but ask nothing."""
    return "?" in text and _is_half(text)


def _follows_a_total(turns):
    return bool(turns) and "lookup" in turns[-1] and turns[-1]["kind"] != "saved"


def with_memory(turns, text, read):
    """The total that is asked for when the sentence is read after the earlier ones, or None."""
    if not _follows_a_total(turns):
        return None
    filters = [t["lookup"] for t in turns if "lookup" in t]
    messages = [{"role": "user", "content": json.dumps(filters, ensure_ascii=False)},
                {"role": "assistant", "content": "Earlier spending filters only. Resolve a follow-up as a lookup."}]
    try:
        again = read(messages)
    except (NotUnderstood, SarvamUnavailable):
        return None
    if again.lookup and not (again.actions or again.goal or again.pot or again.income or again.question):
        return Understood([], None, again.lookup)


def refine(first, turns, text, read):
    """Read once more, when it made no sense on its own. Half a question was already read that way."""
    if (first.chat or first.actions or first.goal or first.pot or first.income or first.not_found
            or first.lookup and not _is_half(text) or leans(text)):
        return first
    return with_memory(turns, text, read) or first
