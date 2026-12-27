"""Only a tapped Add reaches the ledger. No notification or payment address comes here."""
import re
from hashlib import sha256

from fastapi import APIRouter, Request, UploadFile

from app.caller import Visitor
from app.errors import ApiError
from app.limits import count
from app.rules import MAX_ITEM
from app.sarvam import AUDIO_TYPES
from app.usage import _count
from app.views import ok

router = APIRouter()


@router.post("/api/pay/name")
def name(request: Request, caller: Visitor, audio: UploadFile):
    """Dictate a field without sending a command to the conversation."""
    clip = audio.file.read()
    kind = (audio.content_type or "").split(";")[0].strip().lower()
    if not clip or kind not in AUDIO_TYPES:
        raise ApiError("bad_audio")
    with request.app.state.work.one("turn", caller.list_id):
        count(caller, "recording", caller.settings.recordings_per_day)
        try:
            item = caller.sarvam.listen(clip, kind, caller.language).text.strip()
        except ValueError:
            raise ApiError("bad_audio") from None
    if len(item) > MAX_ITEM or not any(map(str.isalnum, item)):
        raise ApiError("not_heard")
    return ok({"item": item})


def is_payment(request_id):
    return bool(re.fullmatch("pay:[a-f0-9]{60}", request_id))


def apply_payment(caller, action, source):
    """Share the normal entry transaction and Undo. Link the source under the same list lock."""
    owner, store = caller.list_id, caller.store
    with store._change(owner) as db:
        prior = store._batch(db, owner, source)
        if prior:
            return prior
        # Batches expire after two days. Sources survive both that cleanup and Undo.
        seen = db.execute("SELECT e.id FROM statement_sources s LEFT JOIN entries e"
                          " ON e.id=s.entry_id AND e.list_id=s.list_id WHERE s.list_id=? AND s.source=?"
                          " ORDER BY CASE WHEN e.id IS NULL THEN 1 ELSE 0 END",
                          (owner, source)).fetchone()
        if seen:
            if seen[0] is None:
                raise ApiError("not_found")
            return None, []
        [used] = _count(db, caller.today, ("by_hand", str(owner)))
        if used > caller.settings.by_hand_per_day:
            raise ApiError("limit")
        batch, changes = store._apply(db, owner, [action], source)
        db.execute("INSERT INTO statement_sources(entry_id,list_id,source) VALUES (?,?,?)",
                   (changes[0].after.id, owner, source))
        return batch, changes


def payment_source(record, row):
    """Match a labelled reference or the UPI number in the narration even with a closing balance."""
    if row["flow"] not in ("expense", "purchase"):
        return None
    ref = record.get("ref", "").strip().upper()
    embedded = re.search(r"\bUPI[/-](?:(?:DR|P2[AM])[/-])?(\d{12})\b", record.get("item", ""), re.I)
    if embedded:
        ref = embedded[1]
    if not re.fullmatch("[A-Z0-9]{6,35}", ref) or not ref.strip("0"):
        return None
    value = f"{row['amount']}|{row['date']}|{ref}"
    return "pay:" + sha256(value.encode()).hexdigest()[:60]
