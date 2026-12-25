"""What the real app refuses to start with."""
import subprocess
import sys

import httpx
import pytest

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
