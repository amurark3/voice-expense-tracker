"""The week as the old account-keeper tells it: figures from code, put into the lines of app/stories."""
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from app.i18n import LANGUAGES, category_label, strings
from app.summary import Facts, with_names
from app.wording import fit, sentence, units, untagged

FOLDER = Path(__file__).parent / "stories"
# The story voice takes 500 characters, tags included.
LONGEST = 490
TINY = 200  # rupees
ABOUT_THE_SAME = Decimal("0.05")
# Rides may be to a hospital, and looks are private, so only these repeats are teased.
TREATS = {"chai_snacks", "eating_out", "clothes_shopping", "entertainment"}
MOST_LAUGHS = 1
# A figure takes about as long to say as this many letters. With more than MANY of them he uses his shortest words.
FIGURE, MANY = 5, 70
LONGEST_TEASED = 30  # letters, because some lines say the name twice
# His best wordings, which everyone hears on their first day: his chai goes cold, and he asks for another.
FIRST_DAY = {"compare_tiny": 2, "closing": 1}
PROVERB = ("closing", 3)  # about saving, which would scold after a hard or costlier week, or a joke about a treat
PAGE_WAS_BLANK = 2  # the only wording of compare_first that is true for someone who was here before
TAG = re.compile(r"</?[a-z]+>|\[[A-Z]+\]")
Pick = Callable[[str, int], int]


@dataclass(frozen=True)
class Line:
    """One part of the story, with what goes into its gaps."""
    part: str
    numbers: dict[str, str] = field(default_factory=dict)
    names: dict[str, str] = field(default_factory=dict)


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


def was_hard(facts: Facts) -> bool:
    """This week or the one before."""
    return not (facts.everyday and facts.last_week_everyday)


def _compared(facts: Facts, mood: str) -> tuple:
    hard = was_hard(facts) or (mood == "tiny" and _rose(facts))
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


def _changed(facts: Facts, mood: str, words: dict[str, str], choose: Pick) -> tuple:
    """How much less or more it was, together with something the person bought."""
    numbers, item = {"amount": facts.change}, _teased(facts)
    if item:
        return f"compare_{mood}_repeat", {**numbers, "count": str(facts.repeat_count)}, {"item": item}
    if facts.top_amount == facts.total or choose("notable", 2) == 0:
        return f"compare_{mood}", numbers, {}
    return f"compare_{mood}_top", numbers, {"category": category_label(facts.top_category, words)}


def _notable(facts: Facts, words: dict[str, str], choose: Pick) -> tuple:
    """The one thing told besides the total. More would make the clip too long."""
    mood = mood_of(facts)
    if mood == "tiny" or (mood == "first" and facts.returning) or was_hard(facts):
        return _compared(facts, mood)
    if mood in ("less", "more"):
        return _changed(facts, mood, words, choose)
    return (_compared(facts, mood), _noticed(facts, words))[choose("notable", 2)]


def _calmer(told: list[str]) -> list[str]:
    """Only the last laugh, because more would sound false in so short a story."""
    story = "\n".join(told)
    extra = story.count("[LAUGH]") - MOST_LAUGHS
    return re.sub(r" ?\[LAUGH\]", "", story, count=extra).split("\n") if extra > 0 else told


def _fitting(part: str, lines: list[str], is_calm: bool, is_teased: bool) -> list[str]:
    """Without the laughs in a week that calls for calm, and without a lesson where it would hurt."""
    return [line for number, line in enumerate(lines)
            if not (is_calm and "[LAUGH]" in line or (is_calm or is_teased) and (part, number) == PROVERB)]


def _effort(line: str) -> int:
    """How long a line takes to say, in letters. A laugh or a sigh takes about as long as two figures."""
    return units(shown(line)) + 2 * FIGURE * line.count("[")


def _is_long(parts: list[tuple]) -> bool:
    """Whether the sums and names alone take long to say."""
    figures = sum(FIGURE * sum(map(str.isdigit, text)) for _, numbers, _ in parts for text in numbers.values())
    return figures + sum(units(name) for _, _, names in parts for name in names.values()) > MANY


def write_story(facts: Facts, language: str, pick: Pick | None = None, names: dict[str, str] | None = None,
                gullak: Line | None = None) -> str:
    """The story with its tags: a greeting, the total, one notable thing and a goodbye.

    names: how names are shown in this language. gullak: what to say of the savings goal, in place of the notable thing."""
    # Chosen by the facts as they are stored, so that a name found later changes only the name.
    choose, facts = pick or _steady(facts), with_names(facts, names or {})
    lines, words = script(language), strings(language, names)
    gentle = "" if facts.everyday else "_gentle"
    # Nobody laughs about a week that cost more, or right after a hard one.
    is_calm = _rose(facts) or was_hard(facts)

    parts = [(f"greeting{gentle}", {}, {}), ("total", {"total": facts.total}, {}),
             (gullak.part, gullak.numbers, gullak.names) if gullak else _notable(facts, words, choose),
             (f"closing{gentle}", {}, {})]
    is_long, is_teased = _is_long(parts), parts[2][0].endswith(("_repeat", "_daily", "_once", "_back"))

    def line(part: str, numbers: dict[str, str], names: dict[str, str]) -> str:
        fixed, fitting = _fixed(facts, part), _fitting(part, lines[part], is_calm, is_teased)
        if fixed is not None:
            chosen = lines[part][fixed]
        else:
            chosen = min(fitting, key=_effort) if is_long else fitting[choose(part, len(fitting))]
        return sentence(chosen, numbers, **names)

    *body, closing = _calmer([line(*part) for part in parts])
    return f"{fit(body, LONGEST - units(closing) - 1)} {closing}"


def shown(story: str) -> str:
    """The story as text on the screen, without its tags."""
    return " ".join(TAG.sub(" ", story).split())
