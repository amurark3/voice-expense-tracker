"""Keeping, changing, undoing and moving the savings goal, on both databases."""
from datetime import date, timedelta

import pytest

from app.goals import GoalChange
from app.store import Gone, Store, UndoConflict
from tests.test_accounts import ANNA, browser, count
from tests.test_store import DAY, add, edit

LAST = date(2026, 12, 31)
SET = GoalChange(DAY, 200_000, 1_000_000)


@pytest.fixture
def mine(store):
    return store.create_visitor("hi-IN")[1]


def spent(store, list_id):
    return store.goal(list_id)[1]


def test_no_goal(store, mine):
    assert store.goal(mine) is None


def test_a_goal_is_kept(store, mine):
    batch, changes = store.apply(mine, [], "g", SET)
    goal, days = store.goal(mine)
    assert (goal.first, goal.last, goal.money, goal.saving, goal.batch) == (DAY, LAST, 1_000_000, 200_000, batch)
    assert (changes, days) == ([], {})


def test_only_what_was_written_later_counts(store, mine):
    store.apply(mine, [add("before"), add("yesterday", day=DAY - timedelta(1))], "a")
    store.apply(mine, [], "g", SET)
    store.apply(mine, [add("after", 5000), add("late for the first day", 700), add("old", day=DAY - timedelta(1)),
                       add("next", 300, day=DAY + timedelta(1)), add("next year", day=LAST + timedelta(1))], "b")
    assert spent(store, mine) == {DAY: 5700, DAY + timedelta(1): 300}


def test_changes_to_what_was_there_before_do_not_count(store, mine):
    [old, moved] = [c.after for c in store.apply(mine, [add("old"), add("moved", day=DAY - timedelta(2))], "a")[1]]
    store.apply(mine, [], "g", SET)
    store.apply(mine, [edit(old.id, amount_paise=99_900), edit(moved.id, day=DAY)], "b")
    assert spent(store, mine) == {}
    batch, _ = store.apply(mine, [edit(old.id, type="delete")], "c")
    store.undo(mine, batch)
    assert spent(store, mine) == {}


def test_an_older_expense_that_comes_back_does_not_count(store, mine):
    entry = store.apply(mine, [add("old")], "a")[1][0].after
    gone, _ = store.apply(mine, [edit(entry.id, type="delete")], "b")
    store.apply(mine, [], "g", SET)
    store.undo(mine, gone)
    assert spent(store, mine) == {} and [e.item for e in store.entries(mine, date.min)] == ["old"]


def test_corrections_deletions_and_undo_count_at_once(store, mine):
    store.apply(mine, [], "g", SET)
    batch, [change] = store.apply(mine, [add(paise=5000)], "a")
    entry = change.after.id
    corrected, _ = store.apply(mine, [edit(entry, amount_paise=7000)], "b")
    assert spent(store, mine) == {DAY: 7000}
    store.apply(mine, [edit(entry, day=DAY - timedelta(1))], "c")
    assert spent(store, mine) == {}
    gone, _ = store.apply(mine, [edit(entry, day=DAY)], "d")
    assert spent(store, mine) == {DAY: 7000}
    store.undo(mine, gone)
    assert spent(store, mine) == {}


def test_what_was_bought_in_the_same_breath_is_no_longer_in_the_money(store, mine):
    _, changes = store.apply(mine, [add()], "g", SET)
    assert len(changes) == 1 and spent(store, mine) == {}


def test_changing_only_the_saving_keeps_the_rest(store, mine):
    store.apply(mine, [], "g", SET)
    store.apply(mine, [add(paise=5000)], "a")
    later = DAY + timedelta(2)
    second, _ = store.apply(mine, [], "h", GoalChange(later, 300_000))
    goal, days = store.goal(mine)
    assert (goal.first, goal.money, goal.saving, days) == (DAY, 1_000_000, 300_000, {DAY: 5000})
    store.apply(mine, [], "i", GoalChange(later, 100_000, 500_000))
    goal, days = store.goal(mine)
    assert (goal.first, goal.money, goal.saving, days) == (later, 500_000, 100_000, {})
    with pytest.raises(UndoConflict):
        store.undo(mine, second)
    assert store.goal(mine)[0].money == 500_000


def test_each_change_can_be_undone(store, mine):
    batches = [store.apply(mine, [], f"g{n}", change)[0] for n, change in
               enumerate((SET, GoalChange(DAY, 300_000), GoalChange(DAY)))]
    seen = [store.goal(mine)]
    for batch in reversed(batches):
        store.undo(mine, batch)
        seen.append(store.goal(mine))
        store.undo(mine, batch)  # a second tap changes nothing
        assert store.goal(mine) == seen[-1]
    assert [state and state[0].saving for state in seen] == [None, 300_000, 200_000, None]


def test_undo_puts_back_the_goal_with_its_expenses(store, mine):
    batch, _ = store.apply(mine, [add("chai", 4000)], "g", SET)
    store.undo(mine, batch)
    assert store.goal(mine) is None and store.entries(mine, DAY) == []


def test_a_conflict_leaves_everything_as_it_was(store, mine):
    batch, _ = store.apply(mine, [add("chai", 4000)], "g", SET)
    store.apply(mine, [], "h", GoalChange(DAY, 300_000))
    with pytest.raises(UndoConflict):
        store.undo(mine, batch)
    assert len(store.entries(mine, DAY)) == 1 and store.goal(mine)[0].saving == 300_000


def test_the_same_request_changes_it_once(store, mine):
    assert store.apply(mine, [], "g", SET) == store.apply(mine, [], "g", GoalChange(DAY, 1, 2))
    assert store.goal(mine)[0].saving == 200_000


@pytest.mark.parametrize("change", [GoalChange(DAY, 100), GoalChange(LAST + timedelta(1), 100)])
def test_only_a_goal_that_runs_can_be_adjusted(store, mine, change):
    if change.today > LAST:
        store.apply(mine, [], "g", SET)
    before = store.goal(mine)
    with pytest.raises(Gone):
        store.apply(mine, [], "h", change)
    assert store.goal(mine) == before and store.batch(mine, "h") is None


def test_goals_are_private(store, mine):
    batch, _ = store.apply(mine, [], "g", SET)
    other = store.create_visitor("hi-IN")[1]
    store.apply(other, [add()], "a")
    assert store.goal(other) is None and spent(store, mine) == {}
    with pytest.raises(Gone):
        store.undo(other, batch)


def test_a_changed_goal_silences_older_answers(store, mine):
    edits = store.edits(mine)
    store.end_turn(mine, "a", 0, {"kind": "answered", "answer": "310 left"}, None, [], edits)
    assert store.last_answer(mine) == "310 left"
    store.apply(mine, [], "g", SET)
    assert store.last_answer(mine) is None


def test_the_goal_goes_with_the_list(store):
    token, mine = browser(store, "chai")
    store.apply(mine, [], "g", SET)
    store.forget(mine, None)
    assert count(store, "goals") == 0


def test_signing_in_brings_the_goal_along(store):
    store.sign_in(ANNA, browser(store, "chai")[0])
    token, theirs = browser(store)
    store.apply(theirs, [], "g", SET)
    store.apply(theirs, [add(paise=5000)], "a")
    account = store.visitor(store.sign_in(ANNA, token)).list_id
    assert account != theirs and spent(store, account) == {DAY: 5000}
    assert count(store, "goals") == 1


@pytest.mark.parametrize("newer", ["account", "browser"])
def test_the_goal_set_last_stays_when_lists_merge(store, newer):
    account = store.visitor(store.sign_in(ANNA, browser(store)[0])).list_id
    token, theirs = browser(store)
    order = [(account, 100), (theirs, 200)] if newer == "browser" else [(theirs, 200), (account, 100)]
    for list_id, saving in order:
        store.apply(list_id, [], f"g{saving}", GoalChange(DAY, saving, 1_000_000))
    store.apply(theirs, [add(paise=700)], "a")
    store.sign_in(ANNA, token)
    goal, days = store.goal(account)
    assert goal.saving == (200 if newer == "browser" else 100) and days == {DAY: 700}
    assert count(store, "goals") == 1


def test_an_existing_database_gets_the_table(tmp_path):
    path = str(tmp_path / "old.db")
    store = Store(path)
    mine = store.create_visitor("hi-IN")[1]
    store.apply(mine, [add()], "a")
    with store._db() as db:
        db.execute("DROP TABLE goals")
    again = Store(path)
    assert again.goal(mine) is None and len(again.entries(mine, DAY)) == 1
    again.apply(mine, [], "g", SET)
    assert again.goal(mine)[0].saving == 200_000


def test_an_existing_postgres_gets_the_table(postgres, server):
    server.run("DROP TABLE expenses.goals")
    again = Store("", server.url)
    try:
        mine = again.create_visitor("hi-IN")[1]
        again.apply(mine, [], "g", SET)
        assert again.goal(mine)[0].saving == 200_000
    finally:
        again.close()
