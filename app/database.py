"""Transactions on either database. SQLite is the default, Postgres is used when there is an address for it.

Queries are written once, with ? for values. Everything that differs between the two is here and in schema.py.
"""
import logging
import os
import sqlite3
from contextlib import contextmanager
from functools import partial

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.types.string import TextLoader
from psycopg_pool import ConnectionPool

from app import schema

log = logging.getLogger("expenses")
# Their messages name the server and the user.
for name in ("psycopg", "psycopg.pool"):
    logging.getLogger(name).disabled = True

LOCAL = ("localhost", "127.0.0.1", "::1")
CONNECTIONS = 10
CONNECT_SECONDS = 10
TRANSACTION_POOLER = 6543
# A request holds a thread while it waits for a connection, and the page itself needs threads too.
WAIT_SECONDS = 3
SETTINGS = ("SET search_path TO expenses; SET statement_timeout TO '10s';"
            " SET idle_in_transaction_session_timeout TO '10s'")
# Where several copies of the app run and are frozen between requests, as on Vercel. All of them share the
# 15 connections of Supabase's session pooler, and a frozen copy cannot give its own back, so the server does.
FEW_CONNECTIONS = 3
GIVE_BACK = "; SET idle_session_timeout TO '20s'"


class Gone(KeyError):
    """Not in this list, or a request whose changes were undone."""


class Unavailable(Exception):
    """The database cannot be reached or took too long."""


class Sqlite:
    """One writer at a time, so rows need no locks of their own."""
    row_lock = ""

    def __init__(self, path: str):
        self.path = path
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with self.session(write=False) as db:
            db.executescript(schema.SQLITE)
            db.execute("PRAGMA journal_mode=WAL")

    @contextmanager
    def session(self, write: bool):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if write:
                db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def close(self) -> None:
        """Every session closes its own connection."""


class Row(tuple):
    """Read by position or by name, like sqlite3.Row."""

    def __new__(cls, names, values):
        row = super().__new__(cls, values)
        row.names = names
        return row

    def keys(self):
        return self.names

    def __getitem__(self, key):
        return super().__getitem__(self.names.index(key) if isinstance(key, str) else key)


def _rows(cursor):
    names = [column.name for column in cursor.description or ()]
    return lambda values: Row(names, values)


def _configure(connection, settings: str = SETTINGS) -> None:
    connection.execute(settings)
    # Days arrive as text, as they do from SQLite.
    connection.adapters.register_loader("date", TextLoader)


def connection_options(url: str) -> dict:
    try:
        options = conninfo_to_dict(url)
        ports = [int(port) for port in str(options.get("port") or 5432).split(",")]
    except (psycopg.Error, ValueError):
        raise ValueError("DATABASE_URL is not a valid Postgres address") from None
    if TRANSACTION_POOLER in ports:
        raise ValueError("DATABASE_URL must use Supabase's session pooler, port 5432."
                         " The transaction pooler on port 6543 forgets the connection's settings")
    host = str(options.get("host") or "")
    if not all(name.strip() for name in host.split(",")):
        raise ValueError("DATABASE_URL must name a host. Without one, any Postgres on this computer would be used")
    encrypted = options.get("sslmode") in ("require", "verify-ca", "verify-full")
    if not (encrypted or host in LOCAL or host.startswith("/")):
        options = {**options, "sslmode": "require"}
    return {**options, "connect_timeout": CONNECT_SECONDS, "tcp_user_timeout": CONNECT_SECONDS * 1000,
            "keepalives_idle": 30, "keepalives_interval": 10, "keepalives_count": 3}


class _Session:
    """One connection. A dead one is replaced as long as no transaction depends on it."""

    def __init__(self, pool):
        self._pool = pool
        self._connection = pool.getconn(WAIT_SECONDS)
        self._in_transaction = False

    def _alone(self, sql: str, values=None):
        """Outside a transaction, so it may be sent twice. Only reads, single counts and BEGIN come here."""
        try:
            return self._connection.execute(sql, values)
        except psycopg.OperationalError:
            if not self._connection.closed:
                raise
        self._pool.putconn(self._connection)
        self._connection = None
        self._pool.check()  # the others have probably died too
        self._connection = self._pool.getconn(WAIT_SECONDS)
        return self._connection.execute(sql, values)

    def begin(self) -> None:
        self._alone("BEGIN")
        self._in_transaction = True

    def commit(self) -> None:
        self._connection.execute("COMMIT")

    def execute(self, sql: str, values=()):
        run = self._connection.execute if self._in_transaction else self._alone
        return run(sql.replace("?", "%s"), values)

    def close(self) -> None:
        """The pool rolls back what is unfinished."""
        if self._connection is not None:
            self._pool.putconn(self._connection)


class Postgres:
    row_lock = " FOR UPDATE"

    def __init__(self, url: str, many_copies: bool = False):
        # No prepared statements: behind a pooler, another client may already have used their names.
        options = {**connection_options(url), "autocommit": True, "prepare_threshold": None, "row_factory": _rows}
        sizes = dict(min_size=0, max_size=FEW_CONNECTIONS) if many_copies else dict(min_size=2, max_size=CONNECTIONS)
        settings = SETTINGS + GIVE_BACK if many_copies else SETTINGS
        self._pool = ConnectionPool(kwargs=options, **sizes, configure=partial(_configure, settings=settings),
                                    max_idle=15 if many_copies else 300, reconnect_timeout=CONNECT_SECONDS, open=True)
        self._prepared = False
        try:
            self._prepare()
        except psycopg.Error as error:
            # The first request tries again, so the app also starts while the database is away.
            log.error("%s while preparing the database", type(error).__name__)

    def _prepare(self) -> None:
        if not self._prepared:
            with self._pool.connection(WAIT_SECONDS) as connection:
                connection.execute(schema.POSTGRES)
            self._prepared = True

    @contextmanager
    def session(self, write: bool):
        try:
            self._prepare()
            session = _Session(self._pool)
            try:
                if write:
                    session.begin()
                yield session
                if write:
                    session.commit()
            finally:
                session.close()
        except (psycopg.OperationalError, psycopg.InterfaceError):
            raise Unavailable from None

    def close(self) -> None:
        self._pool.close()


class Database:
    def __init__(self, path: str, url: str | None = None, *, many_copies: bool = False):
        self._engine = Postgres(url, many_copies) if url else Sqlite(path)

    def close(self) -> None:
        self._engine.close()

    @contextmanager
    def _db(self, write: bool = False):
        with self._engine.session(write) as db:
            yield db

    def _lock_lists(self, db, *list_ids: int) -> None:
        """Raises Gone when one no longer exists."""
        # In a fixed order, so that two transactions never wait for each other.
        found = db.execute(f"SELECT id FROM lists WHERE id IN ({','.join('?' * len(list_ids))})"
                           f" ORDER BY id{self._engine.row_lock}", list_ids).fetchall()
        if len(found) < len(list_ids):
            raise Gone(list_ids)

    @contextmanager
    def _change(self, list_id: int):
        """A transaction that has this list to itself."""
        with self._db(write=True) as db:
            self._lock_lists(db, list_id)
            yield db

    @staticmethod
    def _entries_changed(db, list_id: int, *, replacing_answer=False) -> None:
        """Totals worked out before this must not be spoken any more."""
        db.execute("UPDATE lists SET edits=edits+1 WHERE id=?", (list_id,))
        if not replacing_answer:
            db.execute("UPDATE talks SET answer=NULL WHERE list_id=?", (list_id,))
