"""The weekly summary: figures from code, wording from the model when it keeps to them."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.i18n import category_label, strings
from app.rules import week_start
from app.store import Entry
from app.wording import Draft, Line, fit, line, money, numbers_match, plain, say

__all__ = ["Facts", "numbers_match", "week_facts", "write_summary"]

FREQUENT = 3
# Suggesting to cut medicine, school or savings would be bad advice, so only these are considered.
CAN_CUT = {"chai_snacks", "eating_out", "local_travel", "clothes_shopping", "personal_care", "entertainment"}


@dataclass(frozen=True)
class Facts:
    total: str
    last_week: str | None
    change: str | None
    top_category: str
    top_amount: str
    repeat_item: str | None = None
    repeat_count: int = 0
    repeat_total: str | None = None
    repeat_each: str | None = None
    tip_category: str | None = None
    tip_amount: str | None = None

    @property
    def allowed(self) -> frozenset[str]:
        numbers = (self.total, self.last_week, self.change, self.top_amount, self.repeat_total,
                   self.repeat_each, self.tip_amount, str(self.repeat_count) if self.repeat_count else None)
        return frozenset(number for number in numbers if number is not None)


def _paise(entries: list[Entry]) -> int:
    return sum(e.amount_paise for e in entries)


def _groups(entries: list[Entry], key) -> list[list[Entry]]:
    """Entries sharing a key, costliest group first."""
    keys = dict.fromkeys(map(key, entries))
    return sorted(([e for e in entries if key(e) == k] for k in keys), key=_paise, reverse=True)


def _suggestion(entries: list[Entry]) -> dict:
    cuttable = [e for e in entries if e.category in CAN_CUT]
    if not cuttable:
        return {}
    often = max(_groups(cuttable, lambda e: plain(e.item)), key=len)
    if len(often) < FREQUENT:
        top = _groups(cuttable, lambda e: e.category)[0]
        return {"tip_category": top[0].category, "tip_amount": money(_paise(top))}
    # The saving is spoken as "about", so whole rupees are enough.
    each = max(1, round(_paise(often) / len(often) / 100))
    return {"repeat_item": Counter(e.item for e in often).most_common(1)[0][0],
            "repeat_count": len(often), "repeat_total": money(_paise(often)), "repeat_each": str(each)}


def week_facts(entries: list[Entry], today: date) -> Facts | None:
    """Monday to today, against the same weekdays of last week."""
    start, week = week_start(today), timedelta(7)
    current = [e for e in entries if start <= e.day <= today]
    if not current:
        return None
    before = _paise([e for e in entries if start - week <= e.day <= today - week])
    top = _groups(current, lambda e: e.category)[0]
    return Facts(
        total=money(_paise(current)),
        last_week=money(before) if before else None,
        change=money(abs(_paise(current) - before)) if before else None,
        top_category=top[0].category, top_amount=money(_paise(top)), **_suggestion(current))


def _change(facts: Facts, words: dict[str, str]) -> list[Line]:
    if facts.last_week is None:
        return []
    if facts.change == "0":
        return [line(words["summary_same"])]
    more = Decimal(facts.total) > Decimal(facts.last_week)
    return [line(words["summary_more" if more else "summary_less"], {"amount": facts.change})]


def _top(facts: Facts, words: dict[str, str]) -> Line:
    label = category_label(facts.top_category, words)
    if facts.top_amount == facts.total:
        return line(words["all_on"], what=label)
    return line(words["summary_top"], {"amount": facts.top_amount}, category=label)


def _tip(facts: Facts, words: dict[str, str]) -> list[Line]:
    if facts.repeat_item:
        numbers = {"count": str(facts.repeat_count), "total": facts.repeat_total, "amount": facts.repeat_each}
        return [line(words["tip_repeat"], numbers, item=facts.repeat_item)]
    if facts.tip_category:
        label = category_label(facts.tip_category, words)
        return [line(words["tip_category"], {"amount": facts.tip_amount}, category=label)]
    return []


def write_summary(sarvam, facts: Facts, language: str) -> str:
    words = strings(language)
    when = words["period_this_week"]
    lines = [line(words["spent_total"], {"total": facts.total}, period=when),
             *_change(facts, words), _top(facts, words), *_tip(facts, words)]
    return say(sarvam, Draft(fit(lines), (when,)), language)
