"""How each name on a list is shown in each language. The words that were said stay in the entries, unchanged."""
from datetime import date

from app.database import Database
from app.rules import CATEGORIES

MAX_CUSTOMS = 30
MINUTE = 60
# After a try that brought no answer, in seconds. A name that has used up all of them is never asked about again.
WAITS = (10 * MINUTE, 120 * MINUTE, 24 * 60 * MINUTE)

# One statement, because every trip to the database makes opening the page slower.
_VOCABULARY = """
SELECT 'category' AS part, category AS name, '' AS shown, MAX(id) AS latest FROM entries WHERE list_id=? GROUP BY category
UNION ALL SELECT 'name', name, shown, 0 FROM shown_names WHERE list_id=? AND language=? AND shown IS NOT NULL
  AND (name IN (SELECT item FROM entries WHERE list_id=? AND day>=?)
       OR name IN (SELECT category FROM entries WHERE list_id=?))
"""


def _marks(values: list[str]) -> str:
    return ",".join("?" * len(values))


def _may_try(row, now: int) -> bool:
    if row is None:
        return True
    tries = row["tries"]
    return row["shown"] is None and tries <= len(WAITS) and (tries < 1 or now >= row["tried"] + WAITS[tries - 1])


class ShownNames(Database):
    def vocabulary(self, list_id: int, language: str, since: date) -> tuple[list[str], dict[str, str]]:
        """The categories the person made up, the latest first, and how the names since that day are shown."""
        with self._db() as db:
            rows = db.execute(_VOCABULARY, (list_id, list_id, language, list_id, since.isoformat(), list_id)).fetchall()
        used = sorted((r for r in rows if r["part"] == "category"), key=lambda r: r["latest"], reverse=True)
        return ([r["name"] for r in used if r["name"] not in CATEGORIES][:MAX_CUSTOMS],
                {r["name"]: r["shown"] for r in rows if r["part"] == "name"})

    def shown_names(self, list_id: int, language: str, names: list[str]) -> dict[str, str]:
        """Those of the names whose form in this language is known."""
        if not names:
            return {}
        with self._db() as db:
            rows = db.execute("SELECT name, shown FROM shown_names WHERE list_id=? AND language=? AND shown IS NOT NULL"
                              f" AND name IN ({_marks(names)})", (list_id, language, *names)).fetchall()
        return {r["name"]: r["shown"] for r in rows}

    def used_names(self, list_id: int, names: list[str]) -> list[str]:
        """Those of the names that are on this list, as an item or a category."""
        if not names:
            return []
        marks = _marks(names)
        with self._db() as db:
            rows = db.execute(f"SELECT item FROM entries WHERE list_id=? AND item IN ({marks})"
                              f" UNION SELECT category FROM entries WHERE list_id=? AND category IN ({marks})",
                              (list_id, *names, list_id, *names)).fetchall()
        used = {r[0] for r in rows}
        return [name for name in dict.fromkeys(names) if name in used]

    def claim_names(self, list_id: int, language: str, names: list[str], now: int) -> list[str]:
        """Those of the names that may be asked about now. Counted at once, so that nobody else asks for them too."""
        wanted = list(dict.fromkeys(names))
        if not wanted:
            return []
        with self._change(list_id) as db:
            rows = db.execute("SELECT name, shown, tries, tried FROM shown_names WHERE list_id=? AND language=?"
                              f" AND name IN ({_marks(wanted)})", (list_id, language, *wanted)).fetchall()
            before = {r["name"]: r for r in rows}
            claimed = [name for name in wanted if _may_try(before.get(name), now)]
            if claimed:
                db.execute("INSERT INTO shown_names (list_id, name, language, tries, tried) VALUES "
                           f"{','.join(['(?,?,?,1,?)'] * len(claimed))} ON CONFLICT (list_id, name, language)"
                           " DO UPDATE SET tries=shown_names.tries+1, tried=excluded.tried",
                           [value for name in claimed for value in (list_id, name, language, now)])
        return claimed

    def release_names(self, list_id: int, language: str, names: list[str]) -> None:
        """Takes back a claim as if it had never been made. The wait before it was over already."""
        with self._change(list_id) as db:
            db.execute("UPDATE shown_names SET tries=tries-1, tried=0 WHERE list_id=? AND language=? AND tries>0"
                       f" AND name IN ({_marks(names)})", (list_id, language, *names))

    def refuse_names(self, list_id: int, language: str, names: list[str]) -> None:
        """No usable reply came for these names. They may be asked about once more, after the longest wait."""
        if not names:
            return
        with self._change(list_id) as db:
            db.execute("UPDATE shown_names SET tries=? WHERE list_id=? AND language=? AND tries<?"
                       f" AND name IN ({_marks(names)})", (len(WAITS), list_id, language, len(WAITS), *names))

    def save_names(self, list_id: int, language: str, shown: dict[str, str], now: int) -> None:
        """Keeps translations. They never replace a form the person chose."""
        self._keep(list_id, language, shown, now, by_user=False)

    def choose_names(self, list_id: int, language: str, names: list[str], now: int) -> None:
        """The person wrote these names on a page in this language, so they are shown there as they are."""
        self._keep(list_id, language, {name: name for name in names}, now, by_user=True)

    def _keep(self, list_id: int, language: str, shown: dict[str, str], now: int, by_user: bool) -> None:
        if not shown:
            return
        with self._change(list_id) as db:
            db.execute("INSERT INTO shown_names (list_id, name, language, shown, tries, tried, by_user) VALUES "
                       f"{','.join(['(?,?,?,?,1,?,?)'] * len(shown))} ON CONFLICT (list_id, name, language)"
                       " DO UPDATE SET shown=excluded.shown, by_user=excluded.by_user"
                       " WHERE excluded.by_user>=shown_names.by_user",
                       [value for name, text in shown.items() for value in (list_id, name, language, text, now, int(by_user))])
