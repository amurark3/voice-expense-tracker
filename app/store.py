"""Everything that is stored. Every read and write is limited to one list."""
from app.accounts import Accounts
from app.database import Gone, Unavailable
from app.entries import Change, Entry, UndoConflict
from app.insight_store import Insights
from app.pots import Pots
from app.rules import today_india
from app.shown_names import ShownNames
from app.talks import Talks, _put_talk
from app.usage import Usage

__all__ = ["Change", "Entry", "Gone", "Store", "Unavailable", "UndoConflict"]


class Store(Accounts, Talks, Usage, ShownNames, Pots, Insights):
    def set_language(self, list_id: int, language: str, clear_talk=False) -> None:
        with self._change(list_id) as db:
            changed = db.execute("UPDATE lists SET language=? WHERE id=? AND language<>?",
                                 (language, list_id, language))
            if clear_talk and changed.rowcount:
                _put_talk(db, list_id, None)

    # The last audio of each kind, so that hearing it again is free

    def saved_summary(self, list_id: int, facts_hash: str) -> tuple[str, bytes] | None:
        return self._audio(list_id, "summary", facts_hash)

    def save_summary(self, list_id: int, facts_hash: str, text: str, audio: bytes) -> None:
        self._keep_audio(list_id, "summary", facts_hash, text, audio)

    def saved_speech(self, list_id: int, text_hash: str) -> bytes | None:
        saved = self._audio(list_id, "speech", text_hash)
        return saved[1] if saved else None

    def save_speech(self, list_id: int, text_hash: str, audio: bytes) -> None:
        self._keep_audio(list_id, "speech", text_hash, "", audio)

    def _audio(self, list_id: int, kind: str, key: str) -> tuple[str, bytes] | None:
        with self._db() as db:
            row = db.execute("SELECT text, audio FROM spoken WHERE list_id=? AND kind=? AND key=?",
                             (list_id, kind, key)).fetchone()
        return tuple(row) if row else None

    def _keep_audio(self, list_id: int, kind: str, key: str, text: str, audio: bytes) -> None:
        with self._change(list_id) as db:
            db.execute("INSERT INTO spoken (list_id, kind, key, day, text, audio) VALUES (?,?,?,?,?,?)"
                       " ON CONFLICT (list_id, kind) DO UPDATE"
                       " SET key=excluded.key, day=excluded.day, text=excluded.text, audio=excluded.audio",
                       (list_id, kind, key, today_india().isoformat(), text, audio))
