"""Puts the days of a statement right: files with the month first, and what a foreign Excel made of them."""
import re
from collections import Counter
from datetime import date, timedelta

from app.statement_rows import LIMIT, Problem, _day

SLASHED = re.compile(r"(\d{1,2})([-/.])(\d{1,2})\2(\d{4}|\d{2})\b(.*)", re.S)
ISO = re.compile(r"(\d{4})-(\d\d)-(\d\d)")


def serial(raw):
    """45749 is 2 April 2025, in a cell that Excel was not told to show as a day."""
    match = re.fullmatch(r"(\d{5})(?:\.\d+)?", raw["date"])
    if not match or not 36526 <= int(match[1]) <= 73050 or not re.search(r"[^\W\d]", raw["item"]):
        return raw
    return {**raw, "date": (date(1899, 12, 30) + timedelta(days=int(match[1]))).isoformat()}


def _turned(raw):
    """The same day with its first two numbers exchanged."""
    if match := SLASHED.fullmatch(raw["date"]):
        return {**raw, "date": f"{match[3]}/{match[1]}/{match[4]}{match[5]}"}
    if match := ISO.fullmatch(raw["date"]):
        return {**raw, "date": f"{match[1]}-{match[3]}-{match[2]}"}
    return raw


def _in_order(rows):
    days = [_day(row["date"]) for row in rows]
    return None not in days and (days == sorted(days) or days == sorted(days, reverse=True))


def _month_first(rows):
    """The rows with the right days, for one table. Only the order of the rows is weak evidence, so those are to be checked."""
    pairs = [(int(m[1]), int(m[3])) for row in rows if (m := SLASHED.fullmatch(row["date"]))]
    if not pairs:
        return rows
    day_first, month_first = any(a > 12 for a, _ in pairs), any(b > 12 for _, b in pairs)
    if month_first and not day_first:
        return [_turned(row) if SLASHED.fullmatch(row["date"]) else row for row in rows]
    real = [int(m[3]) for row in rows if (m := ISO.fullmatch(row["date"]))]
    if real and max(real) <= 12 and all(a > 12 for a, _ in pairs):
        return [_turned(row) if ISO.fullmatch(row["date"]) else row for row in rows]
    if not day_first and len(pairs) == len(rows) > 2 and not _in_order(rows):
        turned = [_turned(row) for row in rows]
        if _in_order(turned):
            return [{**row, "check": True} for row in turned]
    return rows


def _new(rows, seen):
    """Some workbooks show a payment again, on a sheet for the month or for its kind."""
    counts, result = Counter(), []
    for row in rows:
        key = tuple(sorted((k, v) for k, v in row.items() if k not in ("bill", "holder")))
        counts[key] += 1
        if counts[key] > seen[key]:
            result.append(row)
    seen |= counts
    return result


def arranged(tables):
    """The payments of all sheets, each of them once and the months in a row."""
    seen, about, sheets = Counter(), {}, []
    for rows in tables:
        for row in rows[:1]:
            about = {k: row[k] for k in ("bill", "holder") if k in row} | about
        rows = [{k: v for k, v in row.items() if k not in ("bill", "holder")} for row in rows]
        if rows := _new(_month_first(rows), seen):
            sheets.append(rows)
        if sum(map(len, sheets)) > LIMIT:
            raise Problem("limit")
    spans = [[d for row in rows if (d := _day(row["date"]))] for rows in sheets]
    down = next((days[0] > days[-1] for days in spans if days and days[0] != days[-1]), False)
    order = sorted(range(len(sheets)), key=lambda i: min(spans[i], default=date.min), reverse=down)
    result = [row for i in order for row in sheets[i]]
    return [{**result[0], **about}, *result[1:]] if result else []
