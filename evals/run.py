"""Scores the real model on invented phrases. Run through `op run`; it costs credits."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from app.interpret import NotUnderstood, Understood, interpret
from app.sarvam import SarvamUnavailable, connect
from app.store import Entry

TODAY = date(2026, 12, 25)
PARALLEL = 8
BUSY_WAITS = (2, 4, 8)
CUSTOMS = ["Goa trip"]
ENTRIES = [
    Entry(number, 1, item, rupees * 100, category, date(2026, 12, day), False, 1)
    for number, item, rupees, category, day in (
        (1, "chai", 40, "chai_snacks", 25), (2, "auto", 120, "local_travel", 25),
        (6, "doodh", 66, "milk_dairy", 25), (3, "sabzi", 220, "vegetables_fruit", 24),
        (4, "auto", 90, "local_travel", 24), (5, "petrol", 500, "fuel", 23),
        (7, "movie", 600, "entertainment", 22), (8, "shagun", 1100, "gifts_shaadi", 20))]


def _same_category(got: str | None, accepted: list[str]) -> bool:
    return (got or "").casefold() in {name.casefold() for name in accepted}


def _action_matches(action, want: dict) -> bool:
    if action.type != want["type"] or action.entry_id != want.get("id"):
        return False
    if action.type == "delete":
        return True
    old = next((e for e in ENTRIES if e.id == action.entry_id), None)
    paise = action.amount_paise or (old and old.amount_paise)
    day = action.day or (old and old.day)
    if paise != want["amount"] * 100 or day.isoformat() != want["date"]:
        return False
    if "category" in want:
        return _same_category(action.category, want["category"])
    return action.category is None


def _lookup_matches(lookup, want: dict) -> bool:
    if (lookup.start.isoformat(), lookup.end.isoformat()) != (want["start"], want["end"]):
        return False
    if want["about"] is None:
        return lookup.category is None and lookup.item is None
    accepted = {name.casefold() for name in want["about"]}
    given = [part.casefold() for part in (lookup.category, lookup.item) if part]
    return bool(given) and all(part in accepted for part in given)


def matches(result: Understood, want: dict) -> bool:
    if want.get("ask"):
        return result.question is not None
    if result.question is not None:
        return False
    if "lookup" in want:
        return not result.actions and result.lookup is not None and _lookup_matches(result.lookup, want["lookup"])
    wanted = want["actions"]
    return (result.lookup is None and len(result.actions) == len(wanted)
            and all(map(_action_matches, result.actions, wanted)))


def _show(result: Understood) -> str:
    if result.question is not None:
        return f"asked: {result.question}"
    parts = [f"{a.type} id={a.entry_id} item={a.item} paise={a.amount_paise} cat={a.category} day={a.day}"
             for a in result.actions]
    if result.lookup:
        look = result.lookup
        parts.append(f"lookup {look.start}..{look.end} cat={look.category} item={look.item}")
    return "; ".join(parts)


class Patient:
    """Waits and retries when 8 phrases at once hit the rate limit."""

    def __init__(self, sarvam):
        self.sarvam = sarvam

    def ask(self, messages: list[dict], schema: dict) -> str:
        for wait in BUSY_WAITS:
            try:
                return self.sarvam.ask(messages, schema)
            except SarvamUnavailable as error:
                if "TooManyRequests" not in str(error):
                    raise
                time.sleep(wait)
        return self.sarvam.ask(messages, schema)


def check(sarvam, phrase: dict) -> tuple[str | None, bool]:
    """Returns (what went wrong or None, whether a wrong change or delete was proposed)."""
    try:
        result = interpret(sarvam, phrase["say"], phrase["language"], ENTRIES, CUSTOMS, {}, [], TODAY)
    except (NotUnderstood, SarvamUnavailable) as error:
        return f"{type(error).__name__} {error}", False
    if matches(result, phrase["expect"]):
        return None, False
    return _show(result), any(a.type != "add" for a in result.actions)


def main() -> None:
    phrases = json.loads(Path(__file__).with_name("phrases.json").read_text(encoding="utf-8"))
    sarvam, started = Patient(connect()), time.monotonic()
    with ThreadPoolExecutor(PARALLEL) as pool:
        results = list(pool.map(lambda phrase: check(sarvam, phrase), phrases))
    dangerous = 0
    for phrase, (wrong, risky) in zip(phrases, results):
        if wrong is None:
            continue
        dangerous += risky
        mark = "WRONG CHANGE/DELETE" if risky else "MISS"
        print(f"{mark} [{phrase['group']} {phrase['language']}] {phrase['say']}\n    got: {wrong}")
    passed = sum(wrong is None for wrong, _ in results)
    print(f"{passed} of {len(phrases)} passed, {dangerous} wrong change/delete, "
          f"{time.monotonic() - started:.0f}s")


if __name__ == "__main__":
    main()
