"""Only job references survive a restart. No photo, extracted text or open transaction while polling."""
import secrets
import time

from app import bill_reader
from app.bills import review
from app.database import Gone
from app.sarvam import SarvamUnavailable

LIFETIME = 120
POLL_DELAY = 3


def clock():
    return int(time.time())


def start(caller, photo, mime):
    return remember(caller, bill_reader.submit(caller.sarvam, photo, mime))


def remember(caller, remote, *, size=24, lifetime=LIFETIME):
    # Separate handle lengths keep the two routes disjoint even during a rolling deploy.
    handle = secrets.token_urlsafe(size)
    now = clock()
    with caller.store._db(write=True) as db:
        db.execute("DELETE FROM bill_jobs WHERE expires<=?", (now,))
        db.execute("INSERT INTO bill_jobs (handle,list_id,remote,expires,next_poll) VALUES (?,?,?,?,?)",
                   (handle, caller.list_id, remote, now + lifetime, now))
    return {"job": handle}


def discard(caller, handle):
    with caller.store._db(write=True) as db:
        if not db.execute("DELETE FROM bill_jobs WHERE handle=? AND list_id=?", (handle, caller.list_id)).rowcount:
            raise Gone(handle)


def _claim(caller, handle):
    now = clock()
    with caller.store._change(caller.list_id) as db:
        row = db.execute("SELECT remote,expires,next_poll FROM bill_jobs WHERE handle=? AND list_id=?",
                         (handle, caller.list_id)).fetchone()
        if not row or row["expires"] <= now:
            raise Gone(handle)
        if row["next_poll"] > now:
            return None
        # A second worker may take over after a crash, but not during the normal two-call round trip.
        db.execute("UPDATE bill_jobs SET next_poll=? WHERE handle=?",
                   (now + 2 * bill_reader.SECONDS + 1, handle))
        return row


def poll(caller, handle):
    job = _claim(caller, handle)
    if job is None:
        return {"waiting": True}
    try:
        result = bill_reader.poll(caller.sarvam, job["remote"])
    except SarvamUnavailable:
        discard(caller, handle)
        raise
    now = clock()
    if now >= job["expires"]:
        discard(caller, handle)
        raise Gone(handle)
    # Keep only the reference. A lost response can be fetched again at the usual poll rate.
    with caller.store._db(write=True) as db:
        updated = db.execute("UPDATE bill_jobs SET next_poll=? WHERE handle=? AND list_id=?",
                             (now + POLL_DELAY, handle, caller.list_id))
        if not updated.rowcount:
            raise Gone(handle)
    if result is None:
        return {"waiting": True}
    return result


def check(caller, handle):
    result = poll(caller, handle)
    if isinstance(result, dict):
        return result
    fields, notes, partial = result
    draft = review(fields, notes, caller.today, partial=partial)
    if "reason" not in draft:
        owner = caller.list_id
        draft["customs"] = caller.store.customs(owner)
        remembered = caller.store.learned(owner).get(draft["shop"].casefold())
        if remembered:
            draft["category"] = remembered
            if not partial:
                draft["check"] = [key for key in draft["check"] if key != "category"]
    return draft
