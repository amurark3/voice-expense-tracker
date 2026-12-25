"""The week as the old account-keeper tells it: figures from code, put into the lines of app/stories."""
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from app.i18n import LANGUAGES, category_label, strings
from app.summary import Facts
from app.wording import fit, sentence, untagged

FOLDER = Path(__file__).parent / "stories"
# The story voice takes 500 characters, tags included. The rest is a margin for letters it may count as two.
LONGEST = 490
TINY = 200  # rupees
ABOUT_THE_SAME = Decimal("0.05")
# Rides may be to a hospital, and looks are private, so only these repeats are teased.
TREATS = {"chai_snacks", "eating_out", "clothes_shopping", "entertainment"}
WITH_NEW_WEEK = {"greeting", "greeting_hard", "closing", "closing_hard"}
TAG = re.compile(r"</?[a-z]+>|\[[A-Z]+\]")
Pick = Callable[[str, int], int]


@lru_cache(maxsize=None)
def _load(code: str) -> dict:
    return json.loads((FOLDER / f"{code}.json").read_text(encoding="utf-8"))


def script(code: str) -> dict:
    if code not in LANGUAGES:
        raise KeyError(code)
    return dict(_load(code))


def mood_of(facts: Facts) -> str:
    total = Decimal(facts.total)
    if total <= TINY:
        return "tiny"
    if facts.last_week is None:
        return "first"
    before, change = Decimal(facts.last_week), Decimal(facts.change)
    if change <= before * ABOUT_THE_SAME:
        return "same"
    if total < before:
        return "less"
    return "more" if facts.everyday else "hard"


def _steady(facts: Facts, week: date) -> Pick:
    """The same facts always choose the same lines. The first and last line also change with every week."""
    def pick(part: str, count: int) -> int:
        if part in WITH_NEW_WEEK:
            return week.toordinal() // 7 % count
        seed = json.dumps([part, asdict(facts)], sort_keys=True)
        return int(hashlib.sha256(seed.encode()).hexdigest(), 16) % count
    return pick


def _teased(facts: Facts, mood: str) -> str:
    """The item bought again and again, when it may be teased about."""
    if mood == "hard" or facts.repeat_category not in TREATS:
        return ""
    return untagged(facts.repeat_item)


def _noticed(facts: Facts, item: str, label: str) -> list[tuple]:
    if item:
        return [("notice_repeat", {"count": str(facts.repeat_count), "total": facts.repeat_total}, {"item": item})]
    if not label:
        return []
    if facts.top_amount == facts.total:
        return [("notice_all", {}, {"category": label})]
    return [("notice_top", {"amount": facts.top_amount}, {"category": label})]


def _advice(facts: Facts, mood: str, item: str, words: dict[str, str]) -> tuple:
    if mood == "hard":
        return "advice_hard", {}, {}
    if item:
        return "advice_repeat", {"amount": facts.repeat_each}, {}
    if facts.tip_category is None:
        return "advice_kind", {}, {}
    if facts.tip_category == facts.top_category:
        return "advice_top", {}, {}
    return "advice_category", {}, {"category": category_label(facts.tip_category, words)}


def write_story(facts: Facts, language: str, week: date, pick: Pick | None = None) -> str:
    """The story with its tags, for the week that began on the given Monday."""
    choose, lines, words, mood = pick or _steady(facts, week), script(language), strings(language), mood_of(facts)
    ending = "_hard" if mood == "hard" else ""
    item = _teased(facts, mood)
    label = untagged(category_label(facts.top_category, words))
    change = {"amount": facts.change} if mood in ("less", "more", "hard") else {}

    def line(part: str, numbers: dict[str, str], names: dict[str, str]) -> str:
        return sentence(lines[part][choose(part, len(lines[part]))], numbers, **names)

    parts = [(f"greeting{ending}", {}, {}), ("total", {"total": facts.total}, {}), (f"compare_{mood}", change, {}),
             *_noticed(facts, item, label), _advice(facts, mood, item, words)]
    closing = line(f"closing{ending}", {}, {})
    return f"{fit([line(*part) for part in parts], LONGEST - len(closing) - 1)} {closing}"


def shown(story: str) -> str:
    """The story as text on the screen, without its tags."""
    return " ".join(TAG.sub(" ", story).split())
