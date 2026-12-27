"""Daily counts, the key that hides network addresses, and the clearing of old rows."""
import secrets
from datetime import date, datetime, time, timedelta

from app.database import Database
from app.history import cutoff
from app.rules import INDIA

FREE_RETRIES = 2
KEPT_DAYS = timedelta(days=2)
BROWSER_DAYS = timedelta(days=400)  # as long as its cookie


class _Full(Exception):
    """Undoes the uses already counted."""


def _count(db, day: date, *uses: tuple[str, str]) -> list[int]:
    """Counts one use of every (kind, key) and returns the new numbers."""
    rows = db.execute(f"INSERT INTO usage (kind, key, day, count) VALUES {','.join(['(?,?,?,1)'] * len(uses))}"
                      " ON CONFLICT (kind, key, day) DO UPDATE SET count=usage.count+1 RETURNING kind, key, count",
                      [value for kind, key in uses for value in (kind, key, day.isoformat())]).fetchall()
    counts = {(row["kind"], row["key"]): row["count"] for row in rows}
    return [counts[use] for use in uses]


def _delete_old(db, today: date) -> None:
    """After this an old batch can no longer be undone, nor an old request recognised."""
    db.execute("DELETE FROM daily_keys WHERE day<?", ((today - timedelta(1)).isoformat(),))
    db.execute("DELETE FROM chat_turns WHERE day<?", (cutoff(today),))
    for table in ("batches", "results", "usage", "spoken"):
        db.execute(f"DELETE FROM {table} WHERE day<?", ((today - KEPT_DAYS).isoformat(),))
    # Names no entry has any more, because the entry was deleted or the name was only asked about.
    db.execute("DELETE FROM shown_names WHERE tried<? AND NOT EXISTS (SELECT 1 FROM entries e"
               " WHERE e.list_id=shown_names.list_id AND shown_names.name IN (e.item, e.category))",
               (int(datetime.combine(today - KEPT_DAYS, time(), INDIA).timestamp()),))
    db.execute("DELETE FROM visitors WHERE used<?", ((today - BROWSER_DAYS).isoformat(),))


class Usage(Database):
    _latest_key: tuple[date, bytes] | None = None

    # Each count is changed and checked in one statement, so that parallel requests cannot pass a limit.

    def use(self, kind: str, key: str, day: date, limit: int) -> bool:
        if limit < 1:
            return False
        with self._db() as db:
            counted = db.execute("INSERT INTO usage (kind, key, day, count) VALUES (?,?,?,1)"
                                 " ON CONFLICT (kind, key, day) DO UPDATE SET count=usage.count+1"
                                 " WHERE usage.count<? RETURNING count", (kind, key, day.isoformat(), limit)).fetchall()
        return bool(counted)

    def use_all(self, limits: list[tuple[str, str, int]], day: date, request: str | None = None) -> bool:
        """Counts one use against every (kind, key, limit), or against none when one is full.

        A request that was allowed to retry is not counted again.
        """
        if len(limits) == 1 and request is None:
            return self.use(*limits[0][:2], day, limits[0][2])
        try:
            with self._db(write=True) as db:
                if request and self._took_free_retry(db, request, day):
                    return True
                counts = _count(db, day, *((kind, key) for kind, key, _ in limits))
                if any(count > limit for count, (_, _, limit) in zip(counts, limits)):
                    raise _Full
        except _Full:
            return False
        return True

    @staticmethod
    def _took_free_retry(db, request: str, day: date) -> bool:
        return db.execute("UPDATE usage SET count=count-1 WHERE kind='free_retry' AND key=? AND day=? AND count>0",
                          (request, day.isoformat())).rowcount > 0

    def allow_retry(self, request: str, day: date) -> None:
        with self._db(write=True) as db:
            if _count(db, day, ("failed", request))[0] <= FREE_RETRIES:
                _count(db, day, ("free_retry", request))

    def give_back(self, kind: str, key: str, day: date) -> None:
        """Takes back one use that turned out not to count."""
        with self._db(write=True) as db:
            db.execute("UPDATE usage SET count=count-1 WHERE kind=? AND key=? AND day=? AND count>0",
                       (kind, key, day.isoformat()))

    def daily_key(self, day: date) -> bytes:
        """A random key for this day. The first use each day also deletes what is too old."""
        if self._latest_key and self._latest_key[0] == day:
            return self._latest_key[1]
        key = self._find_or_make_key(day)
        self._latest_key = (day, key)
        return key

    def _find_or_make_key(self, day: date) -> bytes:
        find = "SELECT key FROM daily_keys WHERE day=?", (day.isoformat(),)
        with self._db() as db:
            row = db.execute(*find).fetchone()
        if row:
            return row[0]
        with self._db(write=True) as db:
            db.execute("INSERT INTO daily_keys (day, key) VALUES (?,?) ON CONFLICT (day) DO NOTHING",
                       (day.isoformat(), secrets.token_bytes(32)))
            _delete_old(db, day)
            return db.execute(*find).fetchone()[0]
