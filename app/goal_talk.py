"""What is said about how the money stands, and about something they may buy. Code does every sum and writes every sentence."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, timedelta

from app.goal_request import GoalRequest
from app.i18n import strings
from app.pot_page import comparison, how_far
from app.store import Entry
from app.summary import EVERYDAY
from app.wording import fit, grouped_money, money, sentence

# How far back to look for what someone usually spends, and how much there must be to call it usual.
USUAL_DAYS, LEAST_DAYS, LEAST_WRITTEN = 28, 14, 7


@dataclass(frozen=True)
class Step:
    """What a request leads to: a question or an answer. It never changes anything."""
    question: str | None = None
    answer: str | None = None
    which_entry: bool = False  # the question is whether an entry is meant
    waiting: GoalRequest | None = None  # what is known while the question is open
    change: None = None


def _say(words: dict[str, str], key: str, **paise: int) -> str:
    return sentence(words[key], {name: money(amount) for name, amount in paise.items()})


def _income(book: dict | None, words: dict[str, str], today: date) -> list[str]:
    """What came in this month and what is left of it, only when something was written down as income."""
    if not book or not book["income"]:
        return []
    month = words["month_year"].format(month=words[f"month_{today.month}"], year=today.year)
    left = book["stayed"]
    return [sentence(words["income_in"], amount=grouped_money(book["income"]), month=month),
            sentence(words["income_stayed" if left >= 0 else "income_short"], amount=grouped_money(abs(left)), month=month)]


def how_it_goes(book: dict | None, language: str, today: date, pot=None) -> str:
    """The month as the book has it, and the goal. There is no limit to count from."""
    words = strings(language)
    spent = sentence(words["spent_total"], {"total": money(book["spent"] if book else 0)}, period=words["period_this_month"])
    return fit([spent, *_income(book, words, today), *([how_far(pot, today, words)] if pot else [])])


def _usual(entries: list[Entry], today: date) -> int | None:
    """What everyday things cost a day, or None when the book does not hold enough to tell."""
    if not entries:
        return None
    count = (today - min(e.day for e in entries)).days + 1
    if count < LEAST_DAYS or len({e.day for e in entries}) < LEAST_WRITTEN:
        return None
    return sum(e.amount_paise for e in entries if e.category in EVERYDAY) // count // 100 * 100 or None


def _beside_usual(price: int, entries: list[Entry], words: dict[str, str], today: date) -> list[str]:
    usual = _usual(entries, today)
    if usual is None:
        return []
    count = round(price / usual)
    compared = (sentence(words["goal_usual_days"], {"count": str(count)}) if count > 1
                else words["goal_usual_same" if price >= usual else "goal_usual_less"])
    return [f"{_say(words, 'goal_usual', amount=usual)} {compared}"]


def _of_income(price: int, book: dict | None, words: dict[str, str]) -> list[str]:
    """What this purchase would leave of this month's income."""
    if not book or not book["income"]:
        return []
    left = book["stayed"] - price
    return [_say(words, "goal_after" if left >= 0 else "goal_more", amount=left if left >= 0 else price - max(0, book["stayed"]))]


def usual_since(today: date) -> date:
    return today - timedelta(USUAL_DAYS - 1)


def buying(price: int, item: str | None, entries, words: dict[str, str], today: date, pot=None, book=None):
    """(what it does to the goal, the sentences), from the goal, this month's income and what they usually spend."""
    effect, told = None, []
    if pot:
        effect, text = comparison(pot, price, today, words, item)
        told = [text]
    told += _of_income(price, book, words)
    if not pot:
        told = [*_beside_usual(price, entries, words, today), *told]
    return effect, fit(told or [words["goal_not_sure"], words["hpage_detail"]])


# A conversation remembers the thing but deliberately forgets its price. Pass the validated
# price to the current HTTP response alone, without saving it or parsing the transcript again.
_purchase: ContextVar[dict | None] = ContextVar("purchase", default=None)


@contextmanager
def current_purchase():
    found = {}
    token = _purchase.set(found)
    try:
        yield found
    finally:
        _purchase.reset(token)


def _affording(request: GoalRequest, entries, words, today: date, pot, book) -> Step:
    if request.price is None:
        return Step(words["goal_ask_price"], waiting=request)
    _, answer = buying(request.price, request.item, entries, words, today, pot, book)
    found = _purchase.get()
    if found is not None:
        found.update(answer=answer, order={"amount": request.price / 100, "thing": request.item, "category": request.category})
    return Step(answer=answer)


def called_off(language: str) -> Step:
    return Step(answer=strings(language)["goal_never_mind"])


def which_box(item: str, language: str) -> Step:
    """Whether to remove a named goal, or a money box that they bought."""
    return Step(question=sentence(strings(language)["goal_which"], item=item), which_entry=True)


def respond(request: GoalRequest, entries: list[Entry], language: str, today: date, pot=None, book=None) -> Step:
    """entries: those since usual_since(). book: this month's sums. A wish to save alone is answered from their habits,
    see recording. Beside expenses that were just saved it gets how the month stands."""
    words = strings(language)
    if request.kind == "afford":
        return _affording(request, entries, words, today, pot, book)
    if request.kind == "remove":
        return Step(answer=words["habits_unchanged"])
    return Step(answer=how_it_goes(book, language, today, pot))
