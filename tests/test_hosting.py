"""Two homes: one copy that keeps running (Render), or several that are frozen between requests (Vercel)."""
import json
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest

from fastapi.testclient import TestClient

from app.config import Settings, load_settings
from app.main import create_app
from app.store import Store
from tests.calls import BASE, join, write
from tests.fakes import CHAI, FakeSarvam, done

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


def _connections(server):
    return server.run("SELECT count(*) FROM pg_stat_activity"
                      " WHERE backend_type='client backend' AND pid<>pg_backend_pid()")[0][0]


@pytest.fixture
def copies(server, monkeypatch):
    monkeypatch.setattr("app.database.GIVE_BACK", "; SET idle_session_timeout TO '300ms'")
    server.run("DROP SCHEMA IF EXISTS expenses CASCADE")
    server.cut_connections()
    stores = [Store("", server.url, many_copies=True) for _ in range(5)]
    yield stores
    for store in stores:
        store.close()


def test_frozen_copies_do_not_keep_the_connections(copies, server):
    for store in copies:
        assert store.goal(1) is None
    assert _connections(server) <= 15
    time.sleep(1.2)
    assert _connections(server) == 0
    for store in copies:  # the connection it had is dead now, and nobody notices
        assert store.goal(1) is None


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
