"""Everything that is stored. Every read and write is limited to one list."""
import hashlib
import secrets

from app.database import Gone, Unavailable
from app.entries import Change, Entry, UndoConflict
from app.rules import today_india
from app.talks import Talks
from app.usage import Usage

__all__ = ["Change", "Entry", "Gone", "Store", "Unavailable", "UndoConflict"]


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Store(Talks, Usage):
    def create_visitor(self, language: str) -> tuple[str, int]:
        token = secrets.token_urlsafe(32)
        with self._db(write=True) as db:
            list_id = db.execute("INSERT INTO lists (language) VALUES (?) RETURNING id", (language,)).fetchone()[0]
            db.execute("INSERT INTO visitors (token_hash, list_id) VALUES (?,?)", (_hash(token), list_id))
        return token, list_id

    def visitor(self, token: str) -> tuple[int, str] | None:
        with self._db() as db:
            row = db.execute("SELECT l.id, l.language FROM visitors v JOIN lists l ON l.id=v.list_id"
                             " WHERE v.token_hash=?", (_hash(token),)).fetchone()
        return tuple(row) if row else None

    def set_language(self, list_id: int, language: str) -> None:
        with self._change(list_id) as db:
            db.execute("UPDATE lists SET language=? WHERE id=?", (language, list_id))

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
