"""Durable, list-local pages of conversation. Never a source of instructions for the engine."""
import json
from datetime import timedelta

from app.chat_undo import newest, undoable
from app.entries import _goal_notes, _load, _net
from app.goals import _read
from app.income_book import card, note, superseded
from app.pots import can_undo_pot, pot_versions
from app.rules import today_india

PAGE = 30
KEEP = 500
DAYS = 90
MAX_TEXT = 1000


def cutoff(today):
    return (today - timedelta(days=DAYS - 1)).isoformat()


def _text(text):
    return text and text[:MAX_TEXT]


def remember(db, owner, request, result, batch, details, day):
    """Inside end_turn's list lock. Keep before/after even when the undo log is gone."""
    day = day or today_india()
    data = {key: _text(result.get(key)) for key in ("kind", "transcript", "question", "answer")}
    batch_id = batch[0] if batch else None
    # One statement, because each costs a trip to a database that is far away.
    db.execute("INSERT INTO chat_turns (list_id, request_id, day, data, batch_id, changes) VALUES (?,?,?,?,?,"
               " COALESCE((SELECT changes FROM batches WHERE list_id=? AND id=?), '[]'))",
               (owner, request, day.isoformat(), json.dumps({**data, **details}), batch_id, owner, batch_id))


def prune(db, today):
    """Once a day: turns that are too old, and all but the last ones of each list."""
    db.execute("DELETE FROM chat_turns WHERE day<?", (cutoff(today),))
    db.execute("DELETE FROM chat_turns WHERE id IN (SELECT id FROM (SELECT id, ROW_NUMBER() OVER"
               " (PARTITION BY list_id ORDER BY id DESC) AS place FROM chat_turns) ranked WHERE place>?)", (KEEP,))


def complete(db, owner, request, answer, details):
    """A mixed turn is answered after the save. Clearing it in the meantime must win."""
    row = db.execute("SELECT data FROM chat_turns WHERE list_id=? AND request_id=?", (owner, request)).fetchone()
    if row:
        data = {**json.loads(row[0]), "answer": _text(answer), **details}
        db.execute("UPDATE chat_turns SET data=? WHERE list_id=? AND request_id=?",
                   (json.dumps(data), owner, request))


def _entry(entry):
    return entry and dict(id=entry.id, item=entry.item, category=entry.category, date=entry.day.isoformat(),
                          amount=entry.amount_paise / 100)


def _goal(goal):
    return goal and dict(saving=goal["saving"] / 100, money=goal["money"] / 100, first=goal["first"], last=goal["last"])


def _versions(db, owner, changes):
    ids = {c.after.id for group in changes for c in group if c.after}
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    return {row[0]: row[1] for row in db.execute(
        f"SELECT id, version FROM entries WHERE list_id=? AND id IN ({marks})", (owner, *ids)).fetchall()}


def _pot(row):
    if row:
        return dict(id=row["id"], name=row["name"], saved=row["saved"] / 100, target=row["target"] / 100,
                    by=row["due"], fixed=bool(row["fixed"]), first=bool(row["pinned"]))


def _status(row, changes, versions, goal, current, pot, pots):
    if not row["batch_id"]:
        return "undone" if row["undone"] else None
    if row["undone"] or row["reversed"]:
        return "undone"
    if any(c.after and versions.get(c.after.id) != c.after.version for c in changes):
        return "changed"
    if goal and (goal["after"] or {}).get("batch") != (current and current.batch):
        return "changed"
    if pot and not can_undo_pot(pots, pot):
        return "changed"
    return "undo" if row["live"] else "expired"


def _turn(row, changes, versions, current, pot, pots, attempt):
    notes = _goal_notes(row["changes"])
    goal = notes[0] if notes else None
    data = json.loads(row["data"])
    return {**data, "try_undo": undoable(data, row["undone"], attempt), "id": row["id"], "day": row["day"], "batch_id": row["batch_id"],
            "changes": [dict(before=_entry(c.before), after=_entry(c.after)) for c in changes if c.before or c.after],
            "goal": goal and {side: _goal(value) for side, value in goal.items()},
            "pot": pot and dict(kind=pot["kind"], before=_pot(pot["before"][0]), after=_pot(pot["after"])),
            "status": _status(row, changes, versions, goal, current, pot, pots)}


def history(store, owner, today, before):
    with store._db() as db:
        rows = db.execute("SELECT h.*, b.id AS live, b.undone AS reversed FROM chat_turns h"
                          " LEFT JOIN batches b ON b.list_id=h.list_id AND b.id=h.batch_id"
                          " WHERE h.list_id=? AND h.day>=? AND h.id<? ORDER BY h.id DESC LIMIT ?",
                          (owner, cutoff(today), before or 2**63 - 1, PAGE + 1)).fetchall()
        changes = [_net(_load(row["changes"])) for row in rows[:PAGE]]
        versions = _versions(db, owner, changes)
        current = _read(db, owner)
        notes = [next((item["pot"] for item in json.loads(r["changes"]) if "pot" in item), None) for r in rows[:PAGE]]
        pots = pot_versions(db, owner) if any(notes) else {}
        attempt = newest(db, owner) if any('"try_was"' in r["data"] for r in rows[:PAGE]) else None
        income = [note(row["changes"]) for row in rows[:PAGE]]
        changed = superseded(db, owner) if any(income) else set()
    turns = [_turn(row, group, versions, current, pot, pots, attempt) for row, group, pot in zip(rows, changes, notes)]
    for turn, change in zip(turns, income):
        if change:
            turn["income"] = card(change)
            if turn["batch_id"] in changed and turn["status"] == "undo":
                turn["status"] = "changed"
    return {"turns": turns, "next": turns[-1]["id"] if len(rows) > PAGE else None}
