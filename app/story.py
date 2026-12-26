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
from app.summary import Facts
from app.wording import fit, sentence, units, untagged

FOLDER = Path(__file__).parent / "stories"
# The story voice takes 500 characters, tags included.
LONGEST = 490
TINY = 200  # rupees
ABOUT_THE_SAME = Decimal("0.05")
# Rides may be to a hospital, and looks are private, so only these repeats are teased.
TREATS = {"chai_snacks", "eating_out", "clothes_shopping", "entertainment"}
MOST_LAUGHS = 1
LONGEST_TEASED = 30  # letters, because some lines say the name twice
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


def _rose(facts: Facts) -> bool:
    """Whether clearly more was spent than by this day last week."""
    if facts.last_week is None:
        return False
    before = Decimal(facts.last_week)
    return Decimal(facts.total) > before and Decimal(facts.change) > before * ABOUT_THE_SAME


def _teased(facts: Facts) -> str:
    """The item bought again and again, when it may be teased about."""
    if facts.repeat_category not in TREATS:
        return ""
    item = untagged(facts.repeat_item)
    return item if units(item) <= LONGEST_TEASED else ""


def _compared(facts: Facts, mood: str) -> tuple:
    hard = not (facts.everyday and facts.last_week_everyday) or (mood == "tiny" and _rose(facts))
    return f"compare_{mood}{'_gentle' if hard else ''}", {"amount": facts.change} if mood in ("less", "more") else {}, {}


def _noticed(facts: Facts, words: dict[str, str]) -> tuple:
    item = _teased(facts)
    if item:
        return ("notice_repeat", {"count": str(facts.repeat_count), "total": facts.repeat_total,
                                  "amount": facts.repeat_each}, {"item": item})
    label = category_label(facts.top_category, words)
    if facts.top_amount == facts.total:
        return "notice_all", {}, {"category": label}
    return "notice_top", {"amount": facts.top_amount}, {"category": label}


def _notable(facts: Facts, words: dict[str, str], is_calm: bool, choose: Pick) -> tuple:
    """The one thing told besides the total. More would make the clip too long."""
    mood = mood_of(facts)
    compared = _compared(facts, mood)
    if is_calm or mood in ("tiny", "less") or (mood == "first" and facts.returning):
        return compared
    return (compared, _noticed(facts, words))[choose("notable", 2)]


def _calmer(told: list[str]) -> list[str]:
    """Only the last laugh, because more would sound false in so short a story."""
    story = "\n".join(told)
    extra = story.count("[LAUGH]") - MOST_LAUGHS
    return re.sub(r" ?\[LAUGH\]", "", story, count=extra).split("\n") if extra > 0 else told


def write_story(facts: Facts, language: str, pick: Pick | None = None) -> str:
    """The story with its tags: a greeting, the total, one notable thing and a goodbye."""
    choose, lines, words = pick or _steady(facts), script(language), strings(language)
    gentle = "" if facts.everyday else "_gentle"
    # Nobody laughs about a week that cost more, or right after a hard one.
    is_calm = _rose(facts) or not (facts.everyday and facts.last_week_everyday)

    def line(part: str, numbers: dict[str, str], names: dict[str, str]) -> str:
        fixed = _fixed(facts, part)
        fitting = [text for text in lines[part] if not (is_calm and "[LAUGH]" in text)]
        chosen = fitting[choose(part, len(fitting))] if fixed is None else lines[part][fixed]
        return sentence(chosen, numbers, **names)

    parts = [(f"greeting{gentle}", {}, {}), ("total", {"total": facts.total}, {}),
             _notable(facts, words, is_calm, choose), (f"closing{gentle}", {}, {})]
    *body, closing = _calmer([line(*part) for part in parts])
    return f"{fit(body, LONGEST - units(closing) - 1)} {closing}"


def shown(story: str) -> str:
    """The story as text on the screen, without its tags."""
    return " ".join(TAG.sub(" ", story).split())
