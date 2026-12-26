"""Only job references survive a restart. No photo, extracted text or open transaction while polling."""
import secrets
import time

from app import bill_reader
from app.bills import review
from app.database import Gone
from app.sarvam import SarvamUnavailable

LIFETIME = 60
POLL_DELAY = 3


def clock():
    return int(time.time())


def start(caller, photo, mime):
    handle = secrets.token_urlsafe(24)
    remote = bill_reader.submit(caller.sarvam, photo, mime)
    now = clock()
    with caller.store._db(write=True) as db:
        db.execute("DELETE FROM bill_jobs WHERE expires<=?", (now,))
        db.execute("INSERT INTO bill_jobs (handle,list_id,remote,expires,next_poll) VALUES (?,?,?,?,?)",
                   (handle, caller.list_id, remote, now + LIFETIME, now))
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


def check(caller, handle):
    job = _claim(caller, handle)
    if job is None:
        return {"waiting": True}
    try:
        result = bill_reader.poll(caller.sarvam, job["remote"])
    except SarvamUnavailable:
        discard(caller, handle)
        raise
    if result is None and clock() < job["expires"]:
        with caller.store._db(write=True) as db:
            db.execute("UPDATE bill_jobs SET next_poll=? WHERE handle=? AND list_id=?",
                       (clock() + POLL_DELAY, handle, caller.list_id))
        return {"waiting": True}
    discard(caller, handle)
    if clock() >= job["expires"]:
        raise Gone(handle)
    draft = review(*result, caller.today)
    if "reason" not in draft:
        owner = caller.list_id
        draft["customs"] = caller.store.customs(owner)
        remembered = caller.store.learned(owner).get(draft["shop"].casefold())
        if remembered:
            draft["category"] = remembered
            draft["check"] = [key for key in draft["check"] if key != "category"]
    return draft
