from datetime import timedelta

import pytest

from tests.fakes import CHAI, FakeSarvam, done, wish
from tests.test_goal_talk import DAY, NOW, mine, say  # noqa: F401
from tests.test_pot_talk import confirmed, proposal, seed


@pytest.mark.parametrize("reply", [wish("set", saving=60000), proposal("create", name="phone", target=60000),
                                   done(dict(CHAI, item="phone", amount=60000))])
def test_undated_purpose_beats_monthly_limit_and_expense(reply, store, mine, say):
    result = say(confirmed(reply), "60,000 for a new phone")
    pot, = store.pots(mine, DAY)
    assert (pot.target, pot.name, pot.due) == (6000000, "new phone", None)
    assert not store.goal(mine) and not store.entries(mine, DAY)
    store.undo(mine, result.batch_id)
    assert not store.pots(mine, DAY)


@pytest.mark.parametrize("text", ["I paid 60000 for a new phone", "60000 for a new phone?",
                                  "60000 for a new phone or bike", "60000 for a new phone, tea 40"])
def test_no_goal_from_fragments(text, store, mine, say):
    assert not say(confirmed(proposal("create", name="new phone", target=60000)), text).batch_id
    assert not store.pots(mine, DAY)


def test_plan_confirm_and_deposit(store, mine, say):
    fake = FakeSarvam()
    say(fake, "60,000 for a new phone")
    plan = say(fake, "how much is that a month if I want it by June?", "p")
    assert "June" in plan.question and "new phone" in plan.answer and "₹" in plan.answer
    assert not store.pots(mine, DAY)[0].due
    assert say(fake, "yes", "y").batch_id
    assert str(store.pots(mine, DAY)[0].due) == "2027-06-30"
    result = say(fake, "put 500 in it", "d")
    assert "new phone" in result.answer and store.pots(mine, DAY)[0].saved == 50000
    store.undo(mine, result.batch_id)
    assert not store.pots(mine, DAY)[0].saved


@pytest.mark.parametrize("break_by", ["stale", "expired", "clear", "turns"])
def test_invalidated_references_cannot_write(store, mine, say, break_by):
    from app.pots import PotChange
    fake = FakeSarvam()
    i = say(fake, "60000 for a phone").batch_id
    later = NOW
    if break_by == "stale":
        store.apply(mine, [], "other", PotChange(DAY, "put", i, dict(amount=50)))
    if break_by == "expired":
        later += timedelta(minutes=30)
    if break_by == "clear":
        store.erase_history(mine)
    if break_by == "turns":
        for n in range(8):
            say(fake, "where can I save?", str(n))
    edits = store.edits(mine)
    assert say(fake, "put 500 in it", "d", later).question
    assert not say(fake, "yes", "y", later).batch_id and store.edits(mine) == edits


def test_purchase_and_its_alternative_never_buy(store, mine, say):
    fake = FakeSarvam(replies=[wish("afford", price=2000, item="shoes")])
    say(fake, "can I buy shoes for 2000?")
    result = say(fake, "and for 1000?", "b", NOW+timedelta(minutes=27))
    assert result.answer and not result.batch_id
    from app.history import history
    p = history(store, mine, DAY, None)["turns"][0]["purchase"]
    assert p["price"] == 1000 and p["item"] == "shoes"


def test_entry_choice_is_locked_and_yes_is_one_use(store, mine, say):
    fake = FakeSarvam(replies=[done(CHAI, dict(CHAI, item="bus", amount=50))])
    say(fake, "chai 40 bus 50")
    q = say(fake, "make it 30", "b")
    assert "chai" in q.question and "bus" in q.question and not q.batch_id
    assert say(fake, "yes", "c").batch_id
    assert not say(fake, "yes", "d").batch_id
    assert sorted(e.amount_paise for e in store.entries(mine, DAY)) == [3000, 4000]


def test_explain_and_correct_today(store, mine, say):
    from tests.fakes import looking
    from app.rules import Action
    store.apply(mine, [Action("add", None, "Swiggy", 25000, "eating_out", DAY-timedelta(n))
                       for n in range(1, 5)], "before")
    fake = FakeSarvam(replies=[done(dict(CHAI, item="Swiggy", amount=350, category="eating_out")),
                              done(lookup=looking(str(DAY), str(DAY), category="eating_out"))])
    say(fake, "Swiggy 350")
    say(fake, "food today?", "l")
    why = say(fake, "why so much?", "w")
    assert all(word in why.answer for word in ("Swiggy", "350", "250"))
    assert say(fake, "make the swiggy 300", "c").changes[0].after.amount_paise == 30000
    assert say(fake, "remove it", "r").changes[0].after is None


def test_findings_and_limit(store, mine, say):
    from app.rules import Action
    store.apply(mine, [Action("add", None, item, cost, cat, DAY-timedelta(n))
                       for item, cost, cat in [("Swiggy", 30000, "eating_out"), ("chai", 4000, "chai_snacks")]
                       for n in range(1, 25)], "seed")
    fake = FakeSarvam()
    say(fake, "60000 for a phone")
    assert say(fake, "where can I save?", "find").habit["name"] == "Swiggy"
    assert "Swiggy" in say(fake, "why?", "why").answer
    assert say(fake, "and chai?", "other").habit["name"] == "chai"
    assert "80" in say(fake, "what if I skip two?", "skip").answer
    assert say(fake, "ok, I'll try it", "try").attempt["name"] == "chai"
    assert say(fake, "how is it going?", "how").attempt["limit"] == 5
    assert say(fake, "actually make it two", "limit").attempt["limit"] == 2


def test_multiple_goals_ask_with_exact_offer_and_recheck(store, mine, say):
    seed(store, mine, "Trip")
    seed(store, mine, "Phone")
    fake = FakeSarvam()
    q = say(fake, "put 500 in it")
    assert "Trip" in q.question and "Phone" in q.question and "500" in q.question
    assert say(fake, "yes", "accept").batch_id
    assert [p.saved for p in store.pots(mine, DAY)] == [60000, 10000]


def test_clear_language_and_corrections(store, mine, say):
    fake = FakeSarvam(replies=[done(CHAI)])
    say(fake, "chai 40")
    store.set_language(mine, "bn-IN", clear_talk=True)
    assert not store.conversation(mine, NOW)[1]
    assert say(fake, "remove it", "remove").question
    assert len(store.entries(mine, DAY)) == 1


def test_viewed_goal_is_the_destination_and_stale_confirmation_is_not_permission(store, mine, say):
    from app.pots import PotChange
    number = seed(store, mine, "Trip")
    seed(store, mine, "Car")
    fake = confirmed(proposal("status", name="Trip"))
    assert "Trip" in say(fake, "How is Trip doing?").answer
    assert say(fake, "put 30 in that", "in").batch_id
    assert store.pots(mine, DAY)[0].saved == 13000
    assert say(fake, "how much a month by June?", "when").question
    store.apply(mine, [], "edit", PotChange(DAY, "put", number, {"amount": 100}))
    assert say(fake, "yes", "yes").question
    assert not store.pots(mine, DAY)[0].due


def test_correction_cannot_follow_an_external_edit_or_a_newer_subject(store, mine, say):
    from app.rules import Action
    fake = FakeSarvam(replies=[done(CHAI)])
    e = say(fake, "chai 40").changes[0].after
    store.apply(mine, [Action("change", e.id, None, 5000, None, None)], "elsewhere")
    assert say(fake, "make the chai 45", "b").question
    assert store.entry(mine, e.id).amount_paise == 5000
    assert say(fake, "make it 20", "c").question


def test_unqualified_confirmation_cannot_resume_a_generic_question(say, store, mine):
    from tests.fakes import ask
    fake = FakeSarvam(replies=[ask("How much?"), done(CHAI), ask("How much was the chai?")])
    say(fake, "chai")
    assert say(fake, "yes", "yes").question == "How much was the chai?" and not store.entries(mine, DAY)


def test_old_choice_cannot_cross_a_change_of_mind(store, mine, say):
    fake = FakeSarvam()
    say(fake, "60000 for a phone")
    say(fake, "how much a month by June?", "offer")
    say(fake, "thanks", "thanks")
    assert not say(fake, "yes", "yes").batch_id and not store.pots(mine, DAY)[0].due


def test_an_edited_goal_and_an_expense_of_its_name_are_ambiguous(store, mine, say):
    seed(store, mine, "Phone")
    fake = FakeSarvam(replies=[done(dict(CHAI, item="Phone"))])
    say(fake, "Phone 40")
    assert say(fake, "make the phone 60", "edit").question
    assert store.entries(mine, DAY)[0].amount_paise == 4000
