"""The week as the old account-keeper tells it: figures from code, put into the lines of app/stories."""
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from app.i18n import LANGUAGES, category_label, strings
from app.summary import FREQUENT, Facts
from app.wording import fit, sentence, units, untagged

FOLDER = Path(__file__).parent / "stories"
# The story voice takes 500 characters, tags included.
LONGEST = 490
TINY = 200  # rupees
ABOUT_THE_SAME = Decimal("0.05")
# Rides may be to a hospital, and looks are private, so only these repeats are teased.
TREATS = {"chai_snacks", "eating_out", "clothes_shopping", "entertainment"}
MOST_LAUGHS = 2
# His best wordings, which everyone hears on their first day: his chai goes cold, and he asks for another.
FIRST_DAY = {"compare_tiny": 2, "closing": 1}
PAGE_WAS_BLANK = 2  # the only wording of compare_first that is true for someone who was here before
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
    return "less" if total < before else "more"


def _steady(facts: Facts) -> Pick:
    """The same facts always choose the same lines."""
    def pick(part: str, count: int) -> int:
        seed = json.dumps([part, asdict(facts)], sort_keys=True)
        return int(hashlib.sha256(seed.encode()).hexdigest(), 16) % count
    return pick


def _fixed(facts: Facts, part: str) -> int | None:
    """The wording that these facts call for, where only one will do."""
    if facts.returning:
        return PAGE_WAS_BLANK if part == "compare_first" else None
    return FIRST_DAY.get(part) if facts.last_week is None else None


def _teased(facts: Facts) -> str:
    """The item bought again and again, when it may be teased about."""
    if not facts.everyday or facts.repeat_category not in TREATS:
        return ""
    return untagged(facts.repeat_item)


def _compared(facts: Facts, mood: str) -> tuple:
    gentle = "" if facts.everyday and facts.last_week_everyday else "_gentle"
    return f"compare_{mood}{gentle}", {"amount": facts.change} if mood in ("less", "more") else {}, {}


def _noticed(facts: Facts, item: str, label: str) -> list[tuple]:
    if item:
        return [("notice_repeat", {"count": str(facts.repeat_count), "total": facts.repeat_total}, {"item": item})]
    if not label:
        return []
    if facts.top_amount == facts.total:
        return [("notice_all" if facts.everyday else "notice_all_gentle", {}, {"category": label})]
    return [("notice_top", {"amount": facts.top_amount}, {"category": label})]


def _advice(facts: Facts, mood: str, item: str, words: dict[str, str]) -> tuple:
    if not facts.everyday:
        return "advice_gentle", {}, {}
    if mood == "tiny" or facts.purchases < FREQUENT:
        return "advice_tiny", {}, {}
    if item:
        return "advice_repeat", {"amount": facts.repeat_each}, {}
    if facts.tip_category is None:
        return "advice_kind", {}, {}
    if facts.tip_category == facts.top_category:
        return "advice_top", {}, {}
    return "advice_category", {}, {"category": category_label(facts.tip_category, words)}


def _calmer(told: list[str]) -> list[str]:
    """Only the last laughs, because more would sound false."""
    story = "\n".join(told)
    extra = story.count("[LAUGH]") - MOST_LAUGHS
    return re.sub(r" ?\[LAUGH\]", "", story, count=extra).split("\n") if extra > 0 else told


def write_story(facts: Facts, language: str, pick: Pick | None = None) -> str:
    """The story with its tags."""
    choose, lines, words, mood = pick or _steady(facts), script(language), strings(language), mood_of(facts)
    gentle = "" if facts.everyday else "_gentle"
    item = _teased(facts)
    label = untagged(category_label(facts.top_category, words))

    def line(part: str, numbers: dict[str, str], names: dict[str, str]) -> str:
        fixed = _fixed(facts, part)
        return sentence(lines[part][choose(part, len(lines[part])) if fixed is None else fixed], numbers, **names)

    parts = [(f"greeting{gentle}", {}, {}), ("total", {"total": facts.total}, {}), _compared(facts, mood),
             *_noticed(facts, item, label), _advice(facts, mood, item, words)]
    *body, closing = _calmer([line(*part) for part in (*parts, (f"closing{gentle}", {}, {}))])
    return f"{fit(body, LONGEST - units(closing) - 1)} {closing}"


def shown(story: str) -> str:
    """The story as text on the screen, without its tags."""
    return " ".join(TAG.sub(" ", story).split())
