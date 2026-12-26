"""Keep occurrences of amounts and days with the request they qualify."""
import re

from app.goal_signs import wish_start
from app.names import find_name
from app.plain_words import AND_WORDS
from app.rules import Action
from app.speech import NUMBER, Speech, days_said, exact, is_day, spoken_numbers
from app.wording import plain

# Preserve decimals and grouped digits when separating requests.
_BREAK = re.compile(r"(?<!\d)[,.]|[,.](?!\d)|[;!?।॥|\n]|(?<!\S)(?:" + "|".join(AND_WORDS - {"or"}) + r")(?!\S)")
_FROM = re.compile(r"\S+\s+(?:se|से)\s*$")
# These introduce their object. With a final verb ("2000 bachane hain"), its amount comes before it.
_START = re.compile(r"(?:[a-z]+\s+(?:i|we)\b|afford\b|(?:to\s+)?save\b|(?:put|set|keep)\b|want\b|planning\b)")
_HAVE = re.compile(r"(?<!\S)(?:i have|mere paas|मेरे पास)(?!\S)")


def _with_day(part: str, start: int) -> int:
    """A day leading a request, including one before a price or a word for 'from'."""
    since = _FROM.search(part[:start])
    if since:
        return since.start()
    before = part[:start].split()
    if before and is_day(before[-1]):
        return part.rindex(before[-1], 0, start)
    return start


def _split(part: str) -> tuple[str, str]:
    """The expense words, then the goal words. An unseparated wish is no evidence of payment."""
    wish = wish_start(part)
    have = _HAVE.search(part)
    if have and (wish is None or have.start() < wish):
        return part[:have.start()], part[have.start():]
    if wish is None:
        return part, ""
    if _START.match(part[wish:]):
        start = _with_day(part, wish)
        return part[:start], part[start:]
    amounts = list(NUMBER.finditer(part[:wish]))
    if not amounts:
        return "", part
    start = _with_day(part, amounts[-1].start())
    return part[:start], part[start:]


def parts(text: str) -> tuple[list[str], list[str]]:
    pairs = [_split(part.strip()) for part in _BREAK.split(plain(text)) if part.strip()]
    return [a for a, _ in pairs if a.strip()], [b for _, b in pairs if b.strip()]


def ambiguous_day(text: str) -> bool:
    """Between two requests with no boundary, the day could end one or begin the next."""
    for part in _BREAK.split(plain(text)):
        entry, goal = _split(part.strip())
        words = goal.split()
        if entry.strip() and words and is_day(words[0]) and not _FROM.match(goal):
            return True
    return False


def expenses(texts: list[str]) -> list[str]:
    return [part for text in texts for part in parts(text)[0]]


def separate(action: Action, text: str) -> bool:
    """An item stated outside the wish, with its own price. Word prices still go through the amount check."""
    entries, goals = parts(text)
    return bool(goals) and any(find_name(action.item or "", part) and (
        action.amount_paise in exact(spoken_numbers([part])) or not spoken_numbers([part])
        and action.amount_paise not in exact(spoken_numbers(goals))) for part in entries)


def goal_date(actions: list[Action], speech: Speech) -> bool:
    """A new expense defaults to today. An earlier day mentioned only for the goal cannot backdate it."""
    dated = {a.day for a in actions if a.type == "add" and a.day != speech.today}
    if not dated:
        return False
    entries, goals = parts(speech.text)
    return bool(dated & (days_said(goals, speech.today) - days_said(entries, speech.today)))
