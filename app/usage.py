"""Daily counts, the key that hides network addresses, and the clearing of old rows."""
import secrets
from datetime import date, timedelta

from app.database import Database

FREE_RETRIES = 2
KEPT_DAYS = timedelta(days=2)


def _used(db, kind: str, key: str, day: date) -> int:
    row = db.execute("SELECT count FROM usage WHERE kind=? AND key=? AND day=?",
                     (kind, key, day.isoformat())).fetchone()
    return row[0] if row else 0


def _add(db, kind: str, key: str, day: date) -> None:
    db.execute("INSERT INTO usage (kind, key, day, count) VALUES (?,?,?,1)"
               " ON CONFLICT (kind, key, day) DO UPDATE SET count=usage.count+1", (kind, key, day.isoformat()))


def _delete_old(db, today: date) -> None:
    """After this an old batch can no longer be undone, nor an old request recognised."""
    db.execute("DELETE FROM daily_keys WHERE day<?", ((today - timedelta(1)).isoformat(),))
    for table in ("batches", "results", "usage", "spoken"):
        db.execute(f"DELETE FROM {table} WHERE day<?", ((today - KEPT_DAYS).isoformat(),))


class Usage(Database):
    def use(self, kind: str, key: str, day: date, limit: int) -> bool:
        return self.use_all([(kind, key, limit)], day)

    def use_all(self, limits: list[tuple[str, str, int]], day: date, request: str | None = None) -> bool:
        """Counts one use against every (kind, key, limit), or against none when one is full.

        A request that was allowed to retry is not counted again.
        """
        with self._db(write=True) as db:
            if request and _used(db, "retry", request, day) < min(_used(db, "failed", request, day), FREE_RETRIES):
                _add(db, "retry", request, day)
                return True
            if any(_used(db, kind, key, day) >= limit for kind, key, limit in limits):
                return False
            for kind, key, _ in limits:
                _add(db, kind, key, day)
        return True

    def allow_retry(self, request: str, day: date) -> None:
        with self._db(write=True) as db:
            _add(db, "failed", request, day)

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
