"""What was found in a book, kept until its entries, the language or the day change. One row for each list."""
import json

from app.database import Database


class Insights(Database):
    def saved_insights(self, list_id: int, key: str) -> list[dict] | None:
        with self._db() as db:
            row = db.execute("SELECT data FROM insights WHERE list_id=? AND key=?", (list_id, key)).fetchone()
        return json.loads(row[0]) if row else None

    def save_insights(self, list_id: int, key: str, claims: list[dict], day) -> None:
        with self._change(list_id) as db:
            db.execute("INSERT INTO insights (list_id, key, day, data) VALUES (?,?,?,?) ON CONFLICT (list_id) DO UPDATE"
                       " SET key=excluded.key, day=excluded.day, data=excluded.data",
                       (list_id, key, day.isoformat(), json.dumps(claims, ensure_ascii=False)))
