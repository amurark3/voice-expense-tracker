from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.store import Store
from tests.calls import BASE
from tests.fakes import FakeSarvam
from tests.postgres import INSTALLED, Server


@pytest.fixture(scope="session")
def server():
    if not INSTALLED:
        pytest.skip("Postgres is not installed (initdb and pg_ctl were not found)")
    server = Server()
    yield server
    server.remove()


@pytest.fixture
def postgres(server):
    """A store in an empty database."""
    server.run("DROP SCHEMA IF EXISTS expenses CASCADE")
    store = Store("", server.url)
    yield store
    store.close()


@pytest.fixture(params=["sqlite", "postgres"])
def store(request, tmp_path):
    if request.param == "postgres":
        return request.getfixturevalue("postgres")
    return Store(str(tmp_path / "t.db"))


@pytest.fixture
def make(store):
    """Several clients of one test share the store, as they do in the real app."""
    def build(sarvam=None, **settings):
        app = create_app(replace(Settings(), **settings), store, sarvam or FakeSarvam())
        return TestClient(app, base_url=BASE)
    return build
