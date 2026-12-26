"""An entry is touched only when the thing the person named is that entry, name against name."""
import json
from datetime import date

import pytest

from app.instructions import ACTION_SCHEMA
from app.interpret import interpret
from app.names import find_name, phrases
from app.sarvam import SarvamUnavailable
from app.store import Entry
from tests.fakes import FakeSarvam, ask, done, looking, not_found, off_topic, same

TODAY = date(2026, 12, 25)
BREAD = Entry(1, 1, "bread", 4000, "groceries", TODAY, False, 1)
KNIFE = Entry(2, 1, "bread knife", 15000, "home_items", TODAY, False, 1)
MILK = Entry(3, 1, "milk", 6600, "milk_dairy", TODAY, False, 1)
WHICH = "Kaunsa?"
DOWN = SarvamUnavailable("down")


def said(text, *replies, entries=(BREAD, MILK), talk=(), language="hi-IN"):
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, language, list(entries), [], {}, list(talk), TODAY)
    assert sarvam.replies == []
    return sarvam, result


def delete(thing, entry_id=1):
    return done(dict(type="delete", entry_id=entry_id, said_item=thing))


def cost(thing, amount, entry_id=1):
    return done(dict(type="change", entry_id=entry_id, amount=amount, said_item=thing))


def add(item, amount):
    return done(dict(type="add", item=item, amount=amount))


# The same thing with an ending, and a longer name that starts with it.
IN_EVERY_LANGUAGE = [
    ("hi-IN", "ब्रेड वाली हटा दो", "ब्रेड", "ब्रेड"), ("bn-IN", "পাউরুটিটা মুছে দাও", "পাউরুটি", "পাউরুটিটা"),
    ("ta-IN", "பிரெட்டை நீக்கு", "பிரெட்", "பிரெட்டை"), ("te-IN", "పాలను తీసేయి", "పాలు", "పాలను"),
    ("mr-IN", "भाजीचा खर्च काढ", "भाजी", "भाजीचा"), ("gu-IN", "બ્રેડનો ખર્ચ કાઢી નાખો", "બ્રેડ", "બ્રેડનો"),
    ("kn-IN", "ಹಾಲಿನ ಖರ್ಚು ತೆಗೆದುಹಾಕಿ", "ಹಾಲು", "ಹಾಲಿನ"), ("ml-IN", "പാലിന്റെ ചെലവ് കളയൂ", "പാൽ", "പാലിന്റെ"),
    ("pa-IN", "ਬ੍ਰੈੱਡ ਹਟਾ ਦਿਓ", "ਬ੍ਰੈੱਡ", "ਬ੍ਰੈੱਡ"), ("od-IN", "ପାଉଁରୁଟିଟା ହଟାଅ", "ପାଉଁରୁଟି", "ପାଉଁରୁଟିଟା"),
    ("en-IN", "delete the Breads", "bread", "breads")]


@pytest.mark.parametrize("language,text,name,spoken", IN_EVERY_LANGUAGE)
def test_a_name_is_found_as_it_was_spoken(language, text, name, spoken):
    assert find_name(name, text) == spoken


@pytest.mark.parametrize("name,text", [
    ("juice", "bread hata do"), ("bread knife", "bread aur knife"), ("ब्रेड", "bread hata do"), ("", "bread"), ("?", "bread?")])
def test_a_name_that_was_not_said_is_not_found(name, text):
    assert find_name(name, text) == ""


def test_a_name_may_hold_a_full_stop():
    assert find_name("Dr. Rao", "Dr. Rao fees hatao") == "dr rao"
    assert phrases("dr rao", "Dr. Rao fees hatao") == ["dr rao fees", "dr rao fees hatao"]


def test_the_exact_word_comes_before_one_with_an_ending():
    assert find_name("bread", "breadstick aur bread") == "bread"


@pytest.mark.parametrize("name,text,expected", [
    ("bread", "bread", []), ("bread", "bread 40 nahi 45", []), ("bread", "kal bread, 40", []),
    ("bread", "delete the bread knife please", ["the bread", "bread knife", "bread knife please"]),
    ("butter", "peanut butter hatao", ["peanut butter", "butter hatao"]),
    ("bread", "bread 40, bread knife 90", ["bread knife"])])
def test_phrases_that_could_be_a_longer_name(name, text, expected):
    assert phrases(name, text) == expected


def test_the_model_names_the_thing_before_it_picks_an_entry():
    assert list(ACTION_SCHEMA["properties"])[:3] == ["type", "said_item", "entry_id"]
    assert ACTION_SCHEMA["required"] == ["type", "said_item"]
    assert "said_item" in said("bread", delete("bread"))[0].asked[0][0]["content"]


def test_names_are_compared_without_the_sentence():
    sarvam, result = said("delete the bread knife", delete("bread knife"), same(0.0))
    assert result.not_found and len(sarvam.asked) == 1
    state, questions = sarvam.decided[0]
    assert "message" not in state and '"bread knife"' in questions["same_1"] and '"bread"' in questions["same_1"]


@pytest.mark.parametrize("language,text,name,spoken", IN_EVERY_LANGUAGE)
@pytest.mark.parametrize("chance", [0.0, 0.5, 0.89, 1.0])
def test_only_a_clear_yes_touches_an_entry(language, text, name, spoken, chance):
    rest = [ask(f"{text.split()[0]}?")] if 0 < chance < 0.9 else []
    entry = Entry(1, 1, "listed", 4000, "other", TODAY, False, 1)
    _, result = said(text, delete(name), same(chance), *rest, entries=[entry], language=language)
    assert (bool(result.actions), result.not_found, bool(result.question)) == (
        chance == 1.0, chance == 0.0, bool(rest))


@pytest.mark.parametrize("longer,saved", [(0.0, True), (0.49, True), (0.5, False), (1.0, False)])
def test_a_name_cut_short_by_the_model_is_asked_about(longer, saved):
    rest = [] if saved else [ask(WHICH)]
    sarvam, result = said("delete the bread knife", delete("bread"), same(1.0, longer=longer), *rest)
    assert bool(result.actions) is saved
    questions = sarvam.decided[0][1]
    assert any('"bread knife"' in question for key, question in questions.items() if key.startswith("longer_1"))


def test_a_word_that_only_points_is_neither_missing_nor_enough():
    pointing = same(0.0, nameless=0.95)
    assert said("last entry hata do", delete("last entry", 3), pointing, ask(WHICH))[1].question == WHICH
    unclear = same(0.0, nameless=0.95, naming=0.6)
    assert said("last entry hata do", delete("last entry", 3), unclear, ask(WHICH))[1].question == WHICH


def test_the_next_thing_to_remove_is_not_part_of_the_name():
    both = done(*(dict(type="delete", entry_id=entry.id, said_item=entry.item) for entry in (BREAD, MILK)))
    sarvam, _ = said("bread aur milk hatao", both, same(1.0, 1.0))
    asked = " ".join(sarvam.decided[0][1].values())
    assert '"bread aur"' in asked and '"bread aur milk"' not in asked
    sarvam, _ = said("bread milk hatao", both, same(1.0, 1.0))
    assert '"bread milk"' in " ".join(sarvam.decided[0][1].values())


def test_another_listed_name_is_never_overlooked():
    both = (BREAD, KNIFE)
    assert said("bread knife hata do", delete("bread"), same(1.0), ask(WHICH), entries=both)[1].question == WHICH
    assert said("bread hata do", delete("bread", 2), same(1.0), ask(WHICH), entries=both)[1].question == WHICH


def test_the_whole_listed_name_counts_when_the_model_gives_a_part():
    sarvam, result = said("bread knife hata do", delete("knife", 2), same(0.0), entries=[KNIFE])
    assert result.actions[0].entry_id == 2 and "same_1" not in sarvam.decided[0][1]


def test_a_different_thing_with_the_same_old_amount_is_not_touched():
    assert said("the juice was 45, not 40", cost("juice", 45), same(0.0))[1].not_found
    contradicting = same(0.0, nameless=0.92, naming=0.9)
    assert said("the juice was 45, not 40", cost(None, 45), contradicting, ask(WHICH))[1].question == WHICH


@pytest.mark.parametrize("thing,text", [("juice", "bread hata do"), (None, "bread hata do"), ("ब्रेड", "bread hata do")])
def test_a_missing_or_invented_name_is_looked_at_once_more_and_then_asked_about(thing, text):
    sarvam, result = said(text, delete(thing), delete(thing), ask(WHICH))
    assert result.question == WHICH and "said_item" in sarvam.asked[1][-1]["content"]
    assert said(text, delete(thing), delete("bread"), same(1.0))[1].actions[0].entry_id == 1


def test_a_name_from_earlier_counts_only_while_the_message_names_nothing_else():
    talk = [{"role": "user", "content": "bread galat hai"}, {"role": "assistant", "content": "Kitna tha?"}]
    assert said("50", cost("bread", 50), same(1.0, nameless=1.0), talk=talk)[1].actions
    assert said("chhodo, juice 50", cost("bread", 50), same(1.0), ask(WHICH), talk=talk)[1].question == WHICH
    assert said("50", cost("bread", 50), DOWN, ask(WHICH), talk=talk)[1].question == WHICH


@pytest.mark.parametrize("chance,looks", [(0.0, False), (0.49, False), (0.5, True), (1.0, True)])
def test_off_topic_is_looked_at_again_when_something_is_to_be_changed(chance, looks):
    rest = [not_found()] if looks else []
    sarvam, result = said("juice hata do", off_topic(), {"alters": chance}, *rest)
    assert (result.not_found, result.off_topic) == (looks, not looks)


def test_a_second_off_topic_stands_and_an_outage_changes_nothing():
    assert said("yeh gaana hata do", off_topic(), {"alters": 0.9}, off_topic())[1].off_topic
    assert said("yeh gaana hata do", off_topic(), DOWN)[1].off_topic


def test_a_second_look_at_off_topic_may_find_the_entry():
    _, result = said("bread hata do", off_topic(), {"alters": 0.9}, delete("bread"), same(1.0))
    assert result.actions[0].type == "delete"


@pytest.mark.parametrize("before", [
    [not_found()], [off_topic(), {"alters": 1.0}], [delete("juice", 99)], [delete("lassi")]])
@pytest.mark.parametrize("chance,kind", [(1.0, "not_found"), (0.8, "not_found"), (0.5, "question"), (0.2, "actions")])
def test_a_removal_never_becomes_a_purchase(before, chance, kind):
    rest = [ask(WHICH)] if kind == "question" else []
    _, result = said("juice 40 hata do", *before, add("juice", 40), {"correction": chance}, *rest)
    assert [name for name in ("not_found", "question", "actions") if getattr(result, name)] == [kind]


def test_a_purchase_is_not_added_after_a_removal_while_the_check_is_down():
    assert said("juice 40 hata do", not_found(), add("juice", 40), DOWN, ask(WHICH))[1].question == WHICH


def test_a_mixed_reply_after_a_missed_removal_is_asked_about():
    both = done(dict(type="add", item="juice", amount=40), dict(type="delete", entry_id=1, said_item="bread"))
    _, result = said("juice 40 aur bread hata do", not_found(), both, {"correction": 1.0}, ask(WHICH))
    assert result.question == WHICH


SPENT = done(lookup=looking("2026-12-25", "2026-12-25", item="petrol"))


def test_a_purchase_without_an_amount_is_not_answered_with_a_total():
    sarvam, result = said("petrol bharwaya", SPENT, {"asks": 0.2}, ask("Kitna?"))
    assert result.question == "Kitna?" and "amount" in sarvam.asked[1][-1]["content"]
    assert said("petrol bharwaya", SPENT, {"asks": 0.1}, add("petrol", 40), ask("Kitna?"))[1].question == "Kitna?"


@pytest.mark.parametrize("answer", [{"asks": 0.21}, DOWN])
def test_a_question_about_spending_is_answered_at_once(answer):
    assert said("petrol pe kitna gaya", SPENT, answer)[1].lookup.item == "petrol"


def test_names_may_be_short_in_the_reply():
    reply = json.dumps({"status": "done", "question": None, "lookup": None, "actions": [{"type": "delete", "entry_id": 1}]})
    assert said("bread hata do", reply, delete("bread"), same(1.0))[1].actions
