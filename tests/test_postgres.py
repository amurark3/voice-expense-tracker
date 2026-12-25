"""What only Postgres can get wrong: real parallel writers, lost connections and access from outside."""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import schema
from app.config import Settings, load_settings
from app.database import Unavailable, connection_options
from app.main import create_app
from app.rules import Action
from app.store import Store, UndoConflict
from tests.calls import BASE, code, join, record
from tests.fakes import CHAI, FakeSarvam, done
from tests.test_store import DAY, add, edit

TABLES = {"lists", "accounts", "visitors", "entries", "batches", "talks", "results", "usage", "daily_keys", "spoken"}


def at_once(count, work):
    """Runs work(0), work(1)... at the same moment and returns the results or errors."""
    start = threading.Barrier(count)

    def run(n):
        start.wait()
        try:
            return work(n)
        except Exception as error:
            return error

    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(run, range(count)))


@pytest.fixture
def mine(postgres):
    return postgres.create_visitor("hi-IN")[1]


def test_parallel_saves_keep_every_entry_and_rising_batch_numbers(postgres, mine):
    results = at_once(8, lambda n: postgres.apply(mine, [add(f"i{n}", category=f"C{n}", by_user=True)] * 2, f"r{n}"))
    assert len({batch for batch, _ in results}) == 8
    assert len(postgres.entries(mine, DAY)) == 16 and postgres.edits(mine) == 8
    entries = [change.after for batch, changes in results for change in changes]
    assert all(entry.chosen == batch for batch, changes in results for entry in (c.after for c in changes))
    latest = max(entries, key=lambda e: e.chosen)
    assert list(postgres.learned(mine))[-1] == latest.item


def test_batch_numbers_follow_the_order_of_saving(postgres, server, mine):
    """The number is taken only once the list is locked."""
    with psycopg.connect(server.url) as other, ThreadPoolExecutor(1) as pool:
        other.execute("SELECT 1 FROM expenses.lists WHERE id=%s FOR UPDATE", (mine,))
        waiting = pool.submit(postgres.apply, mine, [add()], "late")
        time.sleep(0.2)
        early = other.execute("INSERT INTO expenses.batches (list_id, request_id, changes, day)"
                              " VALUES (%s,'early','[]','2026-12-25') RETURNING id", (mine,)).fetchone()[0]
        other.commit()
        assert waiting.result()[0] > early


def test_parallel_edits_of_one_entry_lose_nothing(postgres, mine):
    entry = postgres.apply(mine, [add()], "r")[1][0].after
    at_once(8, lambda n: postgres.apply(mine, [edit(entry.id, amount_paise=100 + n)], f"r{n}"))
    assert postgres.entry(mine, entry.id).version == 9


def test_undo_against_a_parallel_edit_never_overwrites_it(postgres, mine):
    for n in range(10):
        batch, [change] = postgres.apply(mine, [add()], f"a{n}")
        undone, _ = at_once(2, lambda k: postgres.undo(mine, batch) if k == 0 else
                            postgres.apply(mine, [edit(change.after.id, amount_paise=1)], f"e{n}"))
        left = [e for e in postgres.entries(mine, DAY) if e.id == change.after.id]
        assert (isinstance(undone, UndoConflict), len(left)) in ((True, 1), (False, 0))


def test_parallel_uses_cannot_pass_any_limit(postgres):
    limits = [("own", "1", 9), ("all", "", 3)]
    assert at_once(10, lambda _: postgres.use_all(limits, DAY)).count(True) == 3
    assert [postgres.use("own", "1", DAY, 9) for _ in range(7)] == [True] * 6 + [False]
    assert at_once(10, lambda _: postgres.use("one", "", DAY, 3)).count(True) == 3


def test_one_failure_gives_one_free_retry_to_parallel_requests(postgres):
    postgres.allow_retry("r", DAY)
    assert at_once(8, lambda _: postgres.use_all([("own", "1", 0)], DAY, "r")).count(True) == 1


def test_parallel_ends_of_one_conversation_keep_one(postgres, mine):
    at_once(6, lambda n: postgres.end_turn(mine, f"r{n}", 0, {"kind": "saved"}, None, [add()]))
    kinds = [postgres.result(mine, f"r{n}")["kind"] for n in range(6)]
    assert sorted(kinds) == ["cancelled"] * 5 + ["saved"]
    assert len(postgres.entries(mine, DAY)) == 1 and postgres.talk_version(mine) == 1


def test_everyone_gets_the_same_daily_key(postgres):
    assert len(set(at_once(8, lambda _: postgres.daily_key(DAY)))) == 1


def test_a_look_back_sees_result_and_batch_of_one_moment(postgres, mine):
    stop = threading.Event()

    def look():
        seen = []
        while not stop.is_set():
            seen += [postgres.outcome(mine, f"r{n}") for n in range(20)]
        return seen

    with ThreadPoolExecutor(1) as pool:
        looking = pool.submit(look)
        for n in range(20):
            postgres.end_turn(mine, f"r{n}", n, {"kind": "saved"}, None, [add()])
        stop.set()
        assert all((result is None) == (batch is None) for result, batch in looking.result())


def test_several_servers_can_start_together(server):
    def prepare(_):
        with psycopg.connect(server.url, autocommit=True) as db:
            db.execute(schema.POSTGRES)

    for _ in range(5):
        server.run("DROP SCHEMA IF EXISTS expenses CASCADE")
        assert at_once(6, prepare) == [None] * 6


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_the_public_roles_can_do_nothing(postgres, server, mine, role):
    found = server.run("SELECT relname, relrowsecurity FROM pg_class WHERE relnamespace='expenses'::regnamespace"
                       " AND relkind='r'")
    assert TABLES <= {name for name, _ in found} and all(secured for _, secured in found)
    assert server.run("SELECT count(*) FROM pg_policies") == [(0,)]
    for table, _ in found:
        for sql in (f"SELECT * FROM expenses.{table}", f"INSERT INTO expenses.{table} DEFAULT VALUES",
                    f"DELETE FROM expenses.{table}"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                server.run(sql, user=role)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        server.run("CREATE TABLE expenses.x (a int)", user=role)


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_rights_given_by_mistake_are_taken_back_and_rows_stay_hidden(postgres, server, mine, role):
    server.run(f"GRANT USAGE ON SCHEMA expenses TO {role}; GRANT ALL ON ALL TABLES IN SCHEMA expenses TO {role}")
    assert server.run("SELECT * FROM expenses.lists", user=role) == []
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        server.run("INSERT INTO expenses.lists (language) VALUES ('hi-IN')", user=role)
    Store("", server.url).close()
    left = server.run("SELECT relname FROM pg_class WHERE relnamespace='expenses'::regnamespace AND"
                      f" relkind='r' AND has_table_privilege('{role}', oid, 'SELECT, INSERT, UPDATE, DELETE')")
    assert left == []
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        server.run("SELECT * FROM expenses.lists", user=role)


def test_columns_have_real_types(postgres, server):
    types = server.run("SELECT table_name, column_name, data_type FROM information_schema.columns"
                       " WHERE table_schema='expenses'")
    assert {kind for _, column, kind in types if column == "day"} == {"date"}
    assert ("spoken", "audio", "bytea") in types and ("daily_keys", "key", "bytea") in types


def client_of(store, sarvam=None):
    return TestClient(create_app(Settings(), store, sarvam or FakeSarvam()), base_url=BASE)


def test_dropped_connections_are_not_noticed(postgres, server):
    client = client_of(postgres, FakeSarvam(replies=[done(CHAI)]))
    join(client)
    at_once(8, lambda _: client.get("/api/week"))
    for request in (lambda: client.get("/api/week"), lambda: record(client), lambda: join(client)):
        server.cut_connections()
        assert request().status_code == 200
    server.cut_connections()
    assert postgres.create_visitor("hi-IN")[1] == 2
    server.cut_connections()
    assert postgres.use("k", "", DAY, 1)


def test_an_unreachable_database_is_reported_and_recovered_from(server, caplog, monkeypatch):
    monkeypatch.setattr("app.database.WAIT_SECONDS", 1)
    caplog.set_level(logging.DEBUG)
    server.run("DROP SCHEMA IF EXISTS expenses CASCADE")
    server.stop()
    try:
        store = Store("", server.url.replace("postgres@", "postgres:private-word@"))
        client = client_of(store)
        assert code(client.get("/api/week"), 503) == "unavailable"
    finally:
        server.start()
    deadline = time.monotonic() + 5
    while client.get("/api/week").status_code != 200:
        assert time.monotonic() < deadline
    join(client)
    server.stop()
    try:
        assert code(client.get("/api/week"), 503) == "unavailable"
    finally:
        server.start()
    store.close()
    assert "Unavailable on /api/week" in caplog.text
    assert "private-word" not in caplog.text and server.folder not in caplog.text


def test_a_slow_statement_is_stopped(postgres, server, mine):
    with postgres._db() as db:
        assert db.execute("SHOW statement_timeout").fetchone()[0] == "10s"
        db.execute("SET statement_timeout='100ms'")
        with pytest.raises(Unavailable), postgres._db():
            db.execute("SELECT pg_sleep(5)")
        db.execute("SET statement_timeout='10s'")


@pytest.mark.parametrize("url", ["postgresql://u:private-word@h:port/db", "private-word", "mysql://private-word@h/db"])
def test_a_bad_address_stops_the_start_without_showing_it(url):
    with pytest.raises(ValueError) as error:
        Store("", url)
    assert "private-word" not in str(error.value) and error.value.__cause__ is None
    assert error.value.__suppress_context__


@pytest.mark.parametrize("host,mode", [
    ("db.example.com", "require"), ("localhost", None), ("127.0.0.1", None), ("/tmp/x", None),
    ("localhost,db.example.com", "require")])
def test_encryption_is_required_except_on_this_computer(host, mode):
    options = connection_options(f"postgresql://u:p@/db?host={host}&sslmode=disable")
    assert options["sslmode"] == (mode or "disable") and options["connect_timeout"] == 10
    assert connection_options("postgresql://u:p@h.com/db?sslmode=verify-full")["sslmode"] == "verify-full"


def test_the_address_comes_from_the_settings_and_stays_hidden(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:private-word@h/db")
    settings = load_settings()
    assert settings.database_url.endswith("@h/db") and "private-word" not in repr(settings)


def test_round_trips_stay_few(postgres, monkeypatch):
    """Every one costs time when the database is in another building."""
    trips = []
    wait = psycopg.Connection.wait
    monkeypatch.setattr(psycopg.Connection, "wait", lambda *a, **k: trips.append(1) or wait(*a, **k))
    client = client_of(postgres, FakeSarvam(replies=[done(CHAI)]))
    join(client)

    def count(request):
        trips.clear()
        assert request().status_code == 200
        return len(trips)

    count(lambda: client.get("/api/week"))
    counts = {"recording": count(lambda: record(client)), "week": count(lambda: client.get("/api/week")),
              "edit": count(lambda: client.patch("/api/entries/1", json={"amount": 5, "request_id": "m"}))}
    assert counts["week"] <= 4 and counts["edit"] <= 13 and counts["recording"] <= 30
