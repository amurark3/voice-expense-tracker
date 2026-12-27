"""Read just the kept answer. The conversation owns the clip, including during a concurrent clear."""
import json
import re
from collections import Counter

from app.entries import _load, _net
from app.equivalents import LATIN, SCRIPTS
from app.errors import ApiError
from app.history import cutoff
from app.i18n import strings
from app.limits import count
from app.wording import fit, grouped_money, untagged

KEPT = 20


def _legacy_language(text, current):
    # Before language was stored with each turn, only the script survives.
    scripts = Counter({code: len(re.findall(f"[{chars or LATIN}]", text)) for code, (_, chars) in SCRIPTS.items()})
    best = max(scripts, key=scripts.get)
    if scripts[current] == scripts[best]:
        return current
    return "mr-IN" if best == "hi-IN" and re.search("आहे|झाले|तुम्ह|केले|खर्चाचे", text) else best


def _text(row, current):
    data = json.loads(row["data"])
    said = " ".join(filter(None, (data.get("answer"), data.get("question"))))
    lang = data.get("language") or _legacy_language(said, current)
    if not said:
        words = strings(lang)
        if data.get("kind") == "gave_up":
            return words["gave_up"], lang
        lines = []
        for c in _net(_load(row["changes"])):
            entry = c.after or c.before
            if entry:
                key = "changed" if c.after and c.before else "added" if c.after else "deleted"
                lines.append(f'{words["change_"+key]} · {untagged(entry.item)} ₹{grouped_money(entry.amount_paise)}.')
        said = fit(lines, 400) if lines else ""
    if not said:
        raise ApiError("not_found")
    return untagged(said), lang


def _read(db, caller, number):
    row = db.execute("SELECT h.data,h.changes,a.audio FROM chat_turns h LEFT JOIN chat_audio a ON a.turn_id=h.id"
                     " WHERE h.list_id=? AND h.id=? AND h.day>=?",
                     (caller.list_id, number, cutoff(caller.today))).fetchone()
    if not row:
        raise ApiError("not_found")
    return _text(row, caller.language), row["audio"]


def clip(caller, number, work):
    store, owner = caller.store, caller.list_id
    with store._db() as db:
        _, audio = _read(db, caller, number)
    if audio is not None:
        return audio
    with work.one("speech", owner):
        with store._db() as db:
            (text, lang), audio = _read(db, caller, number)
        if audio is not None:
            return audio
        if len(text) > 1000:
            raise ApiError("too_large")
        count(caller, "speech", caller.settings.recordings_per_day)
        audio = caller.sarvam.speak(text, lang)
        with store._change(owner) as db:
            current, kept = _read(db, caller, number)
            if current != (text, lang):
                raise ApiError("not_found")
            if kept is not None:
                return kept
            db.execute("INSERT INTO chat_audio(turn_id,audio) VALUES(?,?)", (number, audio))
            # Hearing it again soon is free. The sound of a long conversation would fill the database.
            db.execute("DELETE FROM chat_audio WHERE turn_id IN (SELECT id FROM (SELECT h.id, ROW_NUMBER() OVER"
                       " (ORDER BY h.id DESC) AS place FROM chat_turns h JOIN chat_audio a ON a.turn_id=h.id"
                       " WHERE h.list_id=?) kept WHERE place>? AND id<>?)", (owner, KEPT, number))
        return audio
