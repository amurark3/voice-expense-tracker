"""Words such as "salary" or "aaya" only raise a doubt. They stand in many plain expenses."""
import json

import pytest

from app.i18n import strings
from app.sarvam import SarvamUnavailable
from tests.fakes import FakeSarvam, done
from tests.test_goal_talk import DAY, mine, say  # noqa: F401

EXPENSES = ["maid ki salary 3000 di", "driver salary 3000", "bijli ka bill aaya 3000", "गैस सिलेंडर आया 3000",
            "కామ పనిమనిషి జీతం 3000 ఇచ్చాను", "aam mile 3000 ke", "income tax 3000", "station se wapas auto 3000",
            "home loan interest 3000 paid"]
SPENT = dict(type="add", item="x", amount=3000, category="other")


class Judge(FakeSarvam):
    chance = 0.0

    def decide(self, state, questions):
        if "received" not in questions:
            return super().decide(state, questions)
        if self.chance is None:
            raise SarvamUnavailable("down")
        return {"received": self.chance}


def judge(chance, text):
    fake = Judge(replies=[done(dict(SPENT, item=text.split()[0]))])
    fake.replies = fake.replies * 4
    fake.chance = chance
    return fake


@pytest.mark.parametrize("text", EXPENSES)
def test_a_plain_expense_is_saved_although_a_word_sounds_like_income(text, say):  # noqa: F811
    result = say(judge(0.03, text), text)
    assert result.kind == "saved" and [c.after.amount_paise for c in result.changes] == [300000]


@pytest.mark.parametrize("chance", [0.5, 0.97, None])
def test_in_doubt_or_without_the_check_it_asks(chance, say, store, mine):  # noqa: F811
    result = say(judge(chance, EXPENSES[0]), EXPENSES[0])
    assert result.question and not result.changes


def test_ordinary_words_need_no_extra_check(say):  # noqa: F811
    asked = []
    fake = judge(0.0, "chai 3000")
    real = fake.decide
    fake.decide = lambda state, questions: asked.extend(questions) or real(state, questions)
    say(fake, "chai 3000")
    assert "received" not in asked


def listed(chance, *actions, status="done"):
    fake = judge(chance, "x")
    raw = json.dumps({**json.loads(done(*actions)), "status": status})
    fake.replies = [raw] * 4
    return fake


@pytest.mark.parametrize("text", ["remove the shagun entry", "get rid of the shagun, I returned it"])
def test_removing_an_expense_is_no_question_about_income(text, say, store, mine):  # noqa: F811
    say(judge(0.0, "shagun 3000"), "shagun 3000", "s")
    [entry] = store.entries(mine, DAY)
    fake = listed(0.4, dict(type="delete", said_item="shagun", entry_id=entry.id))
    fake.decide = lambda state, questions: {k: 0.4 if k == "received" else 0.02 for k in questions}
    result = say(fake, text, "d")
    assert result.kind == "saved" and not store.entries(mine, DAY)


def test_a_thing_that_is_not_in_the_book_is_no_question_about_income(say):  # noqa: F811
    result = say(listed(0.45, status="not_found"), "get rid of the drill machine, I returned it")
    assert result.question != strings("en-IN")["income_clarify"]


def test_a_salary_that_is_not_in_the_book_still_is(say):  # noqa: F811
    assert say(listed(0.7, status="not_found"), "remove the 22300 salary entry").question == strings("en-IN")["income_clarify"]


@pytest.mark.parametrize("text", ["gold loan ka byaj 3000 bhara", "bijli ka bill aaya 3000 bhar diya", "कर्ज़ का ब्याज 3000 भरा"])
def test_what_was_paid_is_spent_whatever_the_check_thinks(text, say):  # noqa: F811
    result = say(judge(0.58, text), text)
    assert result.kind == "saved" and [c.after.amount_paise for c in result.changes] == [300000]
