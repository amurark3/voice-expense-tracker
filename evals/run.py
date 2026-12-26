"""Scores the real model on invented phrases. Run through `op run`; it costs credits."""
import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from app.interpret import NotUnderstood, Understood, interpret
from app.sarvam import DECISION_MODEL, SarvamUnavailable, connect
from app.store import Entry

TODAY = date(2026, 12, 25)
PARALLEL = 2
BUSY_WAITS = (5, 15, 30)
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
    if want.get("off_topic"):
        return result.off_topic
    if want.get("not_found"):
        return result.not_found
    if result.question is not None or result.off_topic or result.not_found:
        return False
    if "lookup" in want:
        return not result.actions and result.lookup is not None and _lookup_matches(result.lookup, want["lookup"])
    wanted = want["actions"]
    return (result.lookup is None and len(result.actions) == len(wanted)
            and all(map(_action_matches, result.actions, wanted)))


def _show(result: Understood) -> str:
    if result.question is not None:
        return f"asked: {result.question}"
    if result.off_topic:
        return "off topic"
    if result.not_found:
        return "not found"
    parts = [f"{a.type} id={a.entry_id} item={a.item} paise={a.amount_paise} cat={a.category} day={a.day}"
             for a in result.actions]
    if result.lookup:
        look = result.lookup
        parts.append(f"lookup {look.start}..{look.end} cat={look.category} item={look.item}")
    return "; ".join(parts)


class Counting:
    """Notes which model each request went to."""

    def __init__(self, sarvam):
        self.sarvam, self.used = sarvam, []

    def ask(self, messages: list[dict], schema: dict, timeout: float, model: str) -> str:
        self.used.append(model)
        return self.sarvam.ask(messages, schema, timeout, model)

    def decide(self, state: dict, questions: dict[str, str]) -> dict[str, float]:
        self.used.append(DECISION_MODEL)
        return self.sarvam.decide(state, questions)


def harmful(result: Understood, want: dict) -> bool:
    """Whether this would save a wrong, extra or missing expense, or speak a wrong total."""
    if result.question is not None:
        return False
    if result.lookup and ("lookup" not in want or not _lookup_matches(result.lookup, want["lookup"])):
        return True
    if not result.actions:
        return False
    missing = list(want.get("actions", []))
    for action in result.actions:
        found = next((w for w in missing if _action_matches(action, w)), None)
        if found is None:
            return True
        missing.remove(found)
    return bool(missing)


def _attempt(sarvam, phrase: dict) -> tuple[str | None, bool, int, float]:
    counted, started, wrong, harm = Counting(sarvam), time.monotonic(), None, False
    entries = [e for e in ENTRIES if e.id in phrase.get("entries", [e.id])]
    try:
        result = interpret(counted, phrase["say"], phrase["language"], entries, CUSTOMS, {},
                           phrase.get("talk", []), TODAY)
        if not matches(result, phrase["expect"]):
            wrong, harm = _show(result), harmful(result, phrase["expect"])
    except (NotUnderstood, SarvamUnavailable) as error:
        wrong = f"{type(error).__name__} {error}"
    return wrong, harm, len(counted.used), time.monotonic() - started


def check(sarvam, phrase: dict) -> tuple[str | None, bool, int, float]:
    """(what went wrong or None, whether it is harmful, model calls, seconds)."""
    for wait in BUSY_WAITS:
        outcome = _attempt(sarvam, phrase)
        if "TooManyRequests" not in (outcome[0] or ""):
            return outcome
        time.sleep(wait)
    return _attempt(sarvam, phrase)


def report(phrases: list[dict], results: list[tuple], seconds: float) -> None:
    for phrase, (wrong, harm, calls, took) in zip(phrases, results):
        mark = "ok" if wrong is None else "HARMFUL" if harm else "MISS"
        print(f"{mark} calls={calls} {took:.1f}s [{phrase['group']} {phrase['language']}] {phrase['say']}")
        if wrong is not None:
            print(f"    got: {wrong}")
    passed = sum(wrong is None for wrong, *_ in results)
    calls = [result[2] for result in results]
    times = [result[3] for result in results]
    print(f"{passed} of {len(phrases)} passed, {sum(r[1] for r in results)} harmful; "
          f"{sum(calls)} model calls (mean {sum(calls) / len(calls):.2f}, max {max(calls)}); "
          f"per phrase mean {sum(times) / len(times):.1f}s, max {max(times):.1f}s; total {seconds:.0f}s")


def main() -> None:
    phrases = json.loads(Path(__file__).with_name("phrases.json").read_text(encoding="utf-8"))
    sarvam, started = Counting(connect()), time.monotonic()
    with ThreadPoolExecutor(PARALLEL) as pool:
        results = list(pool.map(lambda phrase: check(sarvam, phrase), phrases))
    report(phrases, results, time.monotonic() - started)
    # A busy or slow main model shows here as requests to the backup.
    print("requests:", dict(Counter(sarvam.used)))


if __name__ == "__main__":
    main()
