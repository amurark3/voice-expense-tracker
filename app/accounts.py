"""Browsers, and the accounts that open one list on several of them.

Locks are always taken in the order account, browser, lists, so that two transactions never wait for each other.
"""
import hashlib
import secrets
from typing import NamedTuple

from app.database import Database, Gone
from app.goals import move_goal
from app.rules import today_india


class Browser(NamedTuple):
    list_id: int | None  # None until a new account has chosen a language
    language: str | None
    account: str | None


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _add_browser(db, list_id: int | None, account: str | None) -> str:
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO visitors (token_hash, list_id, account_id, used) VALUES (?,?,?,?)",
               (_hash(token), list_id, account, today_india().isoformat()))
    return token


def _new_list(db, language: str) -> int:
    return db.execute("INSERT INTO lists (language) VALUES (?) RETURNING id", (language,)).fetchone()[0]


def _link(db, account: str, list_id: int) -> None:
    """Also opens the list in browsers that signed in before there was one."""
    db.execute("UPDATE accounts SET list_id=? WHERE id=?", (list_id, account))
    db.execute("UPDATE visitors SET list_id=? WHERE account_id=? AND list_id IS NULL", (list_id, account))


def _delete_list(db, list_id: int) -> None:
    for table in ("entries", "batches", "talks", "results", "spoken", "shown_names", "goals"):
        db.execute(f"DELETE FROM {table} WHERE list_id=?", (list_id,))
    db.execute("DELETE FROM lists WHERE id=?", (list_id,))


class Accounts(Database):
    def create_visitor(self, language: str) -> tuple[str, int]:
        with self._db(write=True) as db:
            list_id = _new_list(db, language)
            return _add_browser(db, list_id, None), list_id

    def visitor(self, token: str) -> Browser | None:
        """Also notes, once a day, that the browser is still in use."""
        today = today_india().isoformat()
        with self._db() as db:
            row = db.execute("SELECT v.list_id, l.language, v.account_id, v.used FROM visitors v"
                             " LEFT JOIN lists l ON l.id=v.list_id WHERE v.token_hash=?", (_hash(token),)).fetchone()
            if row and row["used"] < today:
                db.execute("UPDATE visitors SET used=? WHERE token_hash=?", (today, _hash(token)))
        return Browser(row["list_id"], row["language"], row["account_id"]) if row else None

    def sign_in(self, account: str, token: str) -> str:
        """Signs this browser in to the account and returns its new token. The old one stops working.

        An anonymous list becomes the account's list, or moves into the one the account has.
        A list that belongs to an account is never moved: the browser just leaves it.
        """
        with self._db(write=True) as db:
            db.execute("INSERT INTO accounts (id) VALUES (?) ON CONFLICT (id) DO NOTHING", (account,))
            theirs = self._list_of(db, account)
            mine = self._anonymous_list(db, token)
            db.execute("DELETE FROM visitors WHERE token_hash=?", (_hash(token),))
            if mine is None:
                return _add_browser(db, theirs, account)
            if theirs is None:
                _link(db, account, mine)
                return _add_browser(db, mine, account)
            self._merge(db, mine, theirs)
            return _add_browser(db, theirs, account)

    def _list_of(self, db, account: str) -> int | None:
        """Holds the account until the transaction ends."""
        row = db.execute(f"SELECT list_id FROM accounts WHERE id=?{self._engine.row_lock}", (account,)).fetchone()
        if row is None:
            raise Gone(account)
        return row[0]

    def _anonymous_list(self, db, token: str) -> int | None:
        row = db.execute("SELECT list_id FROM visitors WHERE token_hash=? AND account_id IS NULL"
                         f"{self._engine.row_lock}", (_hash(token),)).fetchone()
        return row[0] if row else None

    def _merge(self, db, source: int, target: int) -> None:
        """Batch numbers rise across all lists, so the latest choice of a category still wins."""
        self._lock_lists(db, source, target)
        moved = db.execute("UPDATE entries SET list_id=? WHERE list_id=?", (target, source)).rowcount
        if move_goal(db, source, target) or moved:
            self._entries_changed(db, target)
        db.execute("INSERT INTO shown_names (list_id, name, language, shown, tries, tried, by_user)"
                   " SELECT ?, name, language, shown, tries, tried, by_user FROM shown_names WHERE list_id=?"
                   " ON CONFLICT (list_id, name, language) DO UPDATE SET shown=excluded.shown, by_user=excluded.by_user"
                   " WHERE excluded.by_user>shown_names.by_user OR shown_names.shown IS NULL", (target, source))
        _delete_list(db, source)

    def start_list(self, account: str, language: str) -> int:
        """The account's list in this language, made now if there is none."""
        with self._db(write=True) as db:
            list_id = self._list_of(db, account)
            if list_id is None:
                list_id = _new_list(db, language)
                _link(db, account, list_id)
            else:
                db.execute("UPDATE lists SET language=? WHERE id=?", (language, list_id))
        return list_id

    def sign_out(self, token: str) -> None:
        with self._db(write=True) as db:
            db.execute("DELETE FROM visitors WHERE token_hash=?", (_hash(token),))

    def sign_out_everywhere(self, account: str) -> None:
        with self._db(write=True) as db:
            self._list_of(db, account)
            db.execute("DELETE FROM visitors WHERE account_id=?", (account,))

    def forget(self, list_id: int | None, account: str | None) -> None:
        """Deletes the list, the account's link to it and every browser's access."""
        with self._db(write=True) as db:
            if account is not None:
                list_id = self._list_of(db, account)
            db.execute("SELECT 1 FROM visitors WHERE list_id=? OR account_id=? ORDER BY token_hash"
                       f"{self._engine.row_lock}", (list_id, account)).fetchall()
            if list_id is not None:
                self._lock_lists(db, list_id)
            db.execute("DELETE FROM visitors WHERE list_id=? OR account_id=?", (list_id, account))
            db.execute("DELETE FROM accounts WHERE list_id=? OR id=?", (list_id, account))
            if list_id is not None:
                _delete_list(db, list_id)
