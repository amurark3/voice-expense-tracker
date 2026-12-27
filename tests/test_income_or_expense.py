"""Words such as "salary" or "aaya" only raise a doubt. They stand in many plain expenses."""
import pytest

from app.sarvam import SarvamUnavailable
from tests.fakes import FakeSarvam, done
from tests.test_goal_talk import mine, say  # noqa: F401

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
