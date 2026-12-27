"""Two homes: one copy that keeps running (Render), or several that are frozen between requests (Vercel)."""
import json
import threading
from dataclasses import replace
from pathlib import Path

import pytest

from fastapi.testclient import TestClient

from app.config import Settings, load_settings
from app.database import BEGIN_WITH_SETTINGS, Unavailable, connection_options
from app.main import create_app
from app.store import Store
from tests.calls import BASE, join, write
from tests.fakes import CHAI, FakeSarvam, done
from tests.old_limit import limit_of

ROOT = Path(__file__).parents[1]


def test_vercel_is_recognised_and_starts_in_tokyo(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    assert load_settings().many_copies and not Settings().many_copies
    config = json.loads((ROOT / "vercel.json").read_text())
    assert config["regions"] == ["hnd1"]
    assert all((ROOT / path).exists() for path in config["functions"])


def test_the_old_address_leads_to_the_new_one(make):
    client = make(moved_to="https://bahi-khata.example")
    for ask in (client.get, client.head):
        answer = ask("/", follow_redirects=False)
        assert answer.status_code == 307 and answer.headers["location"] == "https://bahi-khata.example"
        assert "no-cache" in answer.headers["cache-control"]
    assert client.get("/static/loader.css").status_code == 200


@pytest.mark.parametrize("address", ["http://example.com", "https://example.com/?next=x", "javascript:alert(1)"])
def test_a_wrong_new_address_stops_the_start(address, monkeypatch):
    monkeypatch.setenv("MOVED_TO", address)
    with pytest.raises(ValueError):
        load_settings()


@pytest.fixture
def copies(server):
    server.run("DROP SCHEMA IF EXISTS expenses CASCADE")
    server.cut_connections()
    stores = [Store("", server.url, many_copies=True) for _ in range(5)]
    yield stores
    for store in stores:
        store.close()


def test_a_connection_that_forgets_everything_still_finds_the_book(copies, server):
    """The transaction pooler hands out another connection each time, without the settings of the last."""
    for store in copies:
        pool = store._engine._pool
        for _ in range(3):
            assert limit_of(store, 1) is None
            with pool.connection() as connection:
                assert connection.execute("SHOW search_path").fetchone()[0] != "expenses"
                connection.execute("DISCARD ALL")


def test_a_slow_statement_is_stopped_here_too(copies, monkeypatch):
    monkeypatch.setattr("app.database.BEGIN_WITH_SETTINGS", BEGIN_WITH_SETTINGS.replace("statement_timeout TO '10s'",
                                                                                         "statement_timeout TO '100ms'"))
    assert BEGIN_WITH_SETTINGS.count("SET LOCAL") == 3
    with pytest.raises(Unavailable):
        with copies[0]._db() as db:
            db.execute("SELECT pg_sleep(3)")
    assert limit_of(copies[0], 1) is None


def test_only_the_first_copy_of_a_release_goes_through_the_tables(copies, server, monkeypatch):
    monkeypatch.setattr("app.database.schema.POSTGRES", "SELECT 'again';")
    one = Store("", server.url, many_copies=True)
    mark = server.run("SELECT obj_description('expenses'::regnamespace, 'pg_namespace')")[0][0]
    two = Store("", server.url, many_copies=True)
    assert mark == server.run("SELECT obj_description('expenses'::regnamespace, 'pg_namespace')")[0][0]
    assert limit_of(one, 1) is None and limit_of(two, 1) is None
    one.close(), two.close()


def test_the_right_pooler_is_chosen_from_the_same_address():
    url = "postgresql://u:private-word@h.pooler.supabase.com:5432/postgres"
    assert connection_options(url)["port"] == "5432"
    assert connection_options(url, many_copies=True)["port"] == "6543"
    assert connection_options("postgresql://u:p@localhost:5433/x", many_copies=True)["port"] == "5433"


def test_one_request_that_reaches_two_copies_is_saved_once(copies):
    apps = [TestClient(create_app(replace(Settings(), many_copies=True), store,
                                  FakeSarvam(replies=[done(CHAI)] * 4)), base_url=BASE) for store in copies[:2]]
    join(apps[0])
    apps[1].cookies.update(apps[0].cookies)
    start = threading.Barrier(2)

    def send(client):
        start.wait()
        write(client, "chai 40", "same")
    threads = [threading.Thread(target=send, args=(client,)) for client in apps]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for client in apps:
        assert len(client.get("/api/week").json()["data"]["entries"]) == 1
