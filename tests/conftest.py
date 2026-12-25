from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.store import Store
from tests.calls import BASE
from tests.fakes import FakeSarvam


@pytest.fixture
def make(tmp_path):
    def build(sarvam=None, **settings):
        path = str(tmp_path / "t.db")
        app = create_app(replace(Settings(db_path=path), **settings), Store(path), sarvam or FakeSarvam())
        return TestClient(app, base_url=BASE)
    return build
