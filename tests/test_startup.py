"""What the real app refuses to start with."""
import subprocess
import sys

import httpx
import pytest

from app.config import Settings, load_settings
from app.database import Postgres
from app.startup import check_environment
from tests.calls import code, join, record
from tests.fakes import CHAI, FakeSarvam, done

DATABASE = {"DATABASE_URL": "postgresql://u:private@h/db"}
SUPABASE = {"SUPABASE_URL": "https://private.test", "SUPABASE_PUBLISHABLE_KEY": "private"}


@pytest.mark.parametrize("env", [DATABASE, {"EXPENSES_DB": "data/x.db"}, {**DATABASE, **SUPABASE},
                                 {**DATABASE, "SUPABASE_URL": "", "SUPABASE_PUBLISHABLE_KEY": ""}])
def test_complete_settings_are_accepted(env):
    check_environment(env)


@pytest.mark.parametrize("env,named", [
    ({}, "DATABASE_URL"), ({"DATABASE_URL": "", "EXPENSES_DB": ""}, "EXPENSES_DB"),
    ({**DATABASE, "SUPABASE_URL": "https://private.test"}, "SUPABASE_PUBLISHABLE_KEY"),
    ({**DATABASE, "SUPABASE_PUBLISHABLE_KEY": "private", "SUPABASE_URL": ""}, "SUPABASE_URL")])
def test_missing_settings_are_named_without_values(env, named):
    with pytest.raises(RuntimeError, match=named) as error:
        check_environment(env)
    assert "private" not in str(error.value)


def test_the_real_app_checks_before_it_starts(tmp_path):
    run = subprocess.run([sys.executable, "-c", "import app.server"], capture_output=True, text=True,
                         env={"SARVAM_API_KEY": "not-a-key"})
    assert run.returncode != 0 and "DATABASE_URL" in run.stderr


def test_without_supabase_everything_but_sign_in_works(make, monkeypatch):
    """How the app is launched first."""
    calls = []
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda *_: calls.append(1))
    client = make(FakeSarvam(replies=[done(CHAI)]))
    join(client)
    assert record(client).status_code == 200
    shown = client.get("/api/week").json()["data"]
    assert (shown["sign_in"], shown["signed_in"], len(shown["entries"])) == (False, False, 1)
    login = {"email": "a@example.com", "password": "12345678"}
    for path in ("/api/sign-up", "/api/sign-in"):
        assert code(client.post(path, json=login), 404) == "not_found"
        assert code(client.post(path, json={}), 422) == "invalid"
    for path in ("/api/sign-out", "/api/sign-out-everywhere"):
        assert client.post(path).json() == {"success": True, "data": None, "error": None}
    assert len(client.get("/api/week").json()["data"]["entries"]) == 1
    assert client.delete("/api/me").status_code == 200
    assert client.get("/api/week").json()["data"]["entries"] == [] and calls == []


def test_the_real_app_starts_on_postgres_without_supabase(server):
    script = ("import app.server as s; from fastapi.testclient import TestClient; "
              "week = TestClient(s.app).get('/api/week').json()['data']; assert week['sign_in'] is False; "
              "s.app.state.store.close()")
    run = subprocess.run([sys.executable, "-W", "ignore", "-c", script], capture_output=True, text=True,
                         env={"SARVAM_API_KEY": "not-a-key", "DATABASE_URL": server.url})
    assert (run.returncode, run.stderr) == (0, "")


@pytest.mark.parametrize("url", ["", "  ", "\n", "postgresql://", "postgresql:///db", "postgresql://u:private@/db",
                                 "dbname=private", "postgresql://u:private@h,/db", "postgresql:///db?host=%20"])
def test_an_address_without_a_host_is_refused_before_connecting(monkeypatch, url):
    """Postgres would otherwise use whatever server runs on this computer."""
    # Nothing here may reach a real server, even while this check is broken.
    monkeypatch.setattr("app.database.ConnectionPool", lambda **_: pytest.fail("tried to connect"))
    with pytest.raises(ValueError, match="DATABASE_URL") as error:
        Postgres(url)
    assert "private" not in str(error.value)


def test_blank_settings_count_as_missing(monkeypatch):
    names = ("DATABASE_URL", "EXPENSES_DB", "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY")
    for name in names:
        monkeypatch.setenv(name, " \n")
    settings = load_settings()
    assert (settings.database_url, settings.supabase_url, settings.supabase_publishable_key) == (None, None, None)
    assert settings.db_path == Settings().db_path
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        check_environment({name: " \n" for name in names})
    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        check_environment({**DATABASE, "SUPABASE_URL": " ", "SUPABASE_PUBLISHABLE_KEY": "private"})
    monkeypatch.setenv("DATABASE_URL", " postgresql://u@h/db\n")
    assert load_settings().database_url == "postgresql://u@h/db"


@pytest.mark.parametrize("name,field", [("TRUST_PROXY", "trust_proxy"), ("SECURE_COOKIE", "secure_cookie")])
def test_switches_are_on_off_or_refused(monkeypatch, name, field):
    monkeypatch.delenv(name, raising=False)
    assert getattr(load_settings(), field) is getattr(Settings(), field)
    for text, value in (("1", True), ("true", True), (" TRUE ", True), ("0", False), ("False", False)):
        monkeypatch.setenv(name, text)
        assert getattr(load_settings(), field) is value
    for text in ("", "yes", "on", "2", "flase"):
        monkeypatch.setenv(name, text)
        with pytest.raises(ValueError, match=f"{name} must be 1, true, 0 or false"):
            load_settings()
