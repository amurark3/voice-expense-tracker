"""The weekly summary: figures from code, put into sentence templates."""
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from app.i18n import category_label, strings
from app.rules import CATEGORIES, week_start
from app.store import Entry
from app.wording import fit, money, plain, sentence

FREQUENT = 3
# Suggesting to cut medicine, school or savings would be bad advice, so only these are considered.
CAN_CUT = {"chai_snacks", "eating_out", "local_travel", "clothes_shopping", "personal_care", "entertainment"}
# In a week with anything else, such as medicine, a wedding or a name the user made up, he is only kind.
EVERYDAY = CAN_CUT | {"groceries", "vegetables_fruit", "milk_dairy", "fuel", "recharge_internet", "home_items"}


@dataclass(frozen=True)
class Facts:
    total: str
    last_week: str | None
    change: str | None
    top_category: str
    top_amount: str
    purchases: int
    everyday: bool
    last_week_everyday: bool = True
    returning: bool = False  # has entries from before this week
    repeat_item: str | None = None
    repeat_count: int = 0
    repeat_total: str | None = None
    repeat_each: str | None = None
    repeat_category: str | None = None
    tip_category: str | None = None
    tip_amount: str | None = None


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
            "repeat_count": len(often), "repeat_total": money(_paise(often)), "repeat_each": str(each),
            "repeat_category": often[0].category}


def _everyday(entries: list[Entry]) -> bool:
    return all(e.category in EVERYDAY for e in entries)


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
        top_category=top[0].category, top_amount=money(_paise(top)),
        purchases=len(current), everyday=_everyday(current),
        last_week_everyday=_everyday([e for e in entries if start - week <= e.day < start]),
        returning=any(e.day < start for e in entries), **_suggestion(current))


def _change(facts: Facts, words: dict[str, str]) -> list[str]:
    if facts.last_week is None:
        return []
    if facts.change == "0":
        return [sentence(words["summary_same"])]
    more = Decimal(facts.total) > Decimal(facts.last_week)
    return [sentence(words["summary_more" if more else "summary_less"], {"amount": facts.change})]


def _top(facts: Facts, words: dict[str, str]) -> str:
    label = category_label(facts.top_category, words)
    if facts.top_amount == facts.total:
        return sentence(words["all_on"], what=label)
    return sentence(words["summary_top"], {"amount": facts.top_amount}, category=label)


def _tip(facts: Facts, words: dict[str, str]) -> list[str]:
    if facts.repeat_item:
        numbers = {"count": str(facts.repeat_count), "total": facts.repeat_total, "amount": facts.repeat_each}
        return [sentence(words["tip_repeat"], numbers, item=facts.repeat_item)]
    if facts.tip_category == facts.top_category:
        return [words["tip_top"]]
    if facts.tip_category:
        label = category_label(facts.tip_category, words)
        return [sentence(words["tip_category"], {"amount": facts.tip_amount}, category=label)]
    return []


def told_names(facts: Facts) -> list[str]:
    """The names a text about the week may use, besides the app's own categories."""
    custom = facts.top_category if facts.top_category not in CATEGORIES else None
    return [name for name in (facts.repeat_item, custom) if name]


def with_names(facts: Facts, names: dict[str, str]) -> Facts:
    """The item as the page shows it. Categories stay keys and get their names from strings()."""
    return replace(facts, repeat_item=names.get(facts.repeat_item, facts.repeat_item))


def write_summary(facts: Facts, language: str, names: dict[str, str] | None = None, gullak: str | None = None) -> str:
    """names: how names are shown in this language. gullak: what to say of the savings goal, in place of the tip."""
    words, facts = strings(language, names), with_names(facts, names or {})
    total = sentence(words["spent_total"], {"total": facts.total}, period=words["period_this_week"])
    return fit([total, *_change(facts, words), _top(facts, words), *([gullak] if gullak else _tip(facts, words))])
