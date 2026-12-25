"""Daily counts, the key that hides network addresses, and the clearing of old rows."""
import secrets
from datetime import date, timedelta

from app.database import Database

FREE_RETRIES = 2
KEPT_DAYS = timedelta(days=2)


class _Full(Exception):
    """Undoes the uses already counted."""


def _count(db, kind: str, key: str, day: date) -> int:
    return db.execute("INSERT INTO usage (kind, key, day, count) VALUES (?,?,?,1) ON CONFLICT (kind, key, day)"
                      " DO UPDATE SET count=usage.count+1 RETURNING count", (kind, key, day.isoformat())).fetchone()[0]


def _delete_old(db, today: date) -> None:
    """After this an old batch can no longer be undone, nor an old request recognised."""
    db.execute("DELETE FROM daily_keys WHERE day<?", ((today - timedelta(1)).isoformat(),))
    for table in ("batches", "results", "usage", "spoken"):
        db.execute(f"DELETE FROM {table} WHERE day<?", ((today - KEPT_DAYS).isoformat(),))


class Usage(Database):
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
                if any(_count(db, kind, key, day) > limit for kind, key, limit in limits):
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
            if _count(db, "failed", request, day) <= FREE_RETRIES:
                _count(db, "free_retry", request, day)

    def daily_key(self, day: date) -> bytes:
        """A random key for this day. The first use each day also deletes what is too old."""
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
