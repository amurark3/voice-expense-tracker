from tests.test_goal_check import build  # noqa: F401
from tests.test_habits import seed, URL
from tests.test_habit_tries import TRIES, start, week, read, later
from tests.test_pots import data, undo, add


def test_no_goal_yearly_kept_and_one_undo(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    page = read(c)
    assert page["ask_goal"] and page["emergency"] == 2000
    f = page["findings"][0]
    assert f["yearly"] == 7680 and "7,680" in f["text"]
    assert page["goal"] is page["path"] is None
    data(c.patch(URL, json={"ask_goal": False}))
    assert not read(c)["ask_goal"]
    t = data(start(c))
    week(c)
    later(monkeypatch, 6)
    assert not read(c)["ask_goal"]
    later(monkeypatch, 7)
    page = read(c)
    assert page["ask_goal"] and page["done"]["kept_amount"] == 300.5
    path = f'{TRIES}/{t["id"]}/put'
    body = dict(name="Phone", icon="phone", target=20000, request_id="p")
    assert c.post(path, json=dict(body, target=-1)).status_code == 422
    move = data(c.post(path, json=body))
    assert data(c.post(path, json=body)) == move
    goal, = data(c.get("/api/goals"))["goals"]
    assert goal["saved"] == 300.5 and goal["name"] == "Phone" and goal["target"] == 20000
    assert not read(c)["ask_goal"] and read(c)["done"]["put"] == 300.5
    data(undo(c, move["batch_id"]))
    assert not data(c.get("/api/goals"))["goals"] and read(c)["done"]["put"] == 0


def test_no_second_question_until_another_kept_week(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    add(c, saved=1000)
    assert read(c)["ask_goal"] and not read(c)["goal"]
    data(c.patch(URL, json=dict(ask_goal=False)))
    later(monkeypatch, 9)
    assert not read(c)["ask_goal"]
    assert c.patch(URL, json=dict(ask_goal=True)).status_code == 422


def test_a_new_goal_between_offer_and_put_does_not_redirect_it(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    t = data(start(c))
    week(c)
    later(monkeypatch, 7)
    add(c)
    path = f'{TRIES}/{t["id"]}/put'
    assert c.post(path, json=dict(name="Phone", icon="phone", target=20000, request_id="p")).status_code == 422
    assert data(c.get("/api/goals"))["goals"][0]["saved"] == 0


def test_stale_goal_or_amount_cannot_move_under_the_lock(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    add(c)
    t = data(start(c))
    week(c)
    later(monkeypatch, 7)
    path = f'{TRIES}/{t["id"]}/put'
    body = dict(request_id="p", expected_goal=read(c)["goal"]["id"], expected_saved=300.5)
    for field in ("expected_goal", "expected_saved"):
        assert c.post(path, json={**body, field: 99}).status_code == 422
    receipt = data(c.post(path, json=body))
    assert read(c)["try"]["put"]
    data(undo(c, receipt["batch_id"]))
    assert read(c)["try"]["put"] and read(c)["done"]["put"] == 0


def test_just_keep_it_does_not_ask_again_in_the_try_text(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    data(start(c))
    week(c)
    later(monkeypatch, 7)
    assert "Start a pot" in read(c)["try"]["text"]
    data(c.patch(URL, json={"ask_goal": False}))
    assert not read(c)["ask_goal"] and "?" not in read(c)["try"]["text"]
    assert read(c)["done"]["kept_amount"] == 300.5
