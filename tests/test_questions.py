"""Only the question itself reaches the person, in letters they use."""
from datetime import date

import pytest

from app.interpret import NotUnderstood, interpret
from app.store import Entry
from tests.fakes import FakeSarvam, ask, done

TODAY = date(2026, 12, 25)
AUTO = [Entry(n, 1, "auto", rupees * 100, "local_travel", TODAY, False, 1) for n, rupees in ((71, 120), (72, 90))]
GOOD = {"hi-IN": "कौन सा?", "ta-IN": "எது?", "en-IN": "Which one?"}


def asked(question, text="ऑटो हटा दो", language="hi-IN", talk=()):
    """What the person is asked, and whether the model had to try again."""
    sarvam = FakeSarvam(replies=[ask(question), ask(GOOD[language])])
    result = interpret(sarvam, text, language, AUTO, [], {}, list(talk), TODAY)
    return result.question, len(sarvam.asked) == 2


@pytest.mark.parametrize("reply,kept", [
    ("कौन सा ऑटो? (Which auto?)", "कौन सा ऑटो?"),
    ("कौन सा ऑटो?\n\nWait, the prompt says to ask in Hindi.", "कौन सा ऑटो?"),
    ("  120 वाला या 90 वाला?? Hope this helps", "120 वाला या 90 वाला?"),
    ("کون سا آٹو؟ Which one?", "کون سا آٹو؟"), ("कौन सा ऑटो？ Which?", "कौन सा ऑटो？"),
    ("कौन सा? " + "x" * 300, "कौन सा?"), ("कौन सा? id 71", "कौन सा?")])
def test_everything_after_the_question_is_cut(reply, kept):
    assert asked(reply) == (kept, False)


@pytest.mark.parametrize("reply,kept", [
    ("ऑटो 120 वाला हटाना है या कोई और요?", "ऑटो 120 वाला हटाना है या कोई और?"), ("कौन सा ऑटो हटाऊँ؟", "कौन सा ऑटो हटाऊँ?"),
    ("कौन सा ऑटो हटाऊँ요 और बाकी सब लिखा है।", "कौन सा ऑटो हटाऊँ?")])
def test_a_stray_letter_of_a_far_script_ends_the_question(reply, kept):
    """Seen live in Kannada and Odia questions."""
    assert asked(reply) == (kept, False)


@pytest.mark.parametrize("reply", [
    "요 कौन सा?", "आप", "Wait, the prompt says to ask in Hindi. कौन सा?", "कौन सा\nऑटो?", "कौन सा\u2028ऑटो?", "Which auto?", "Kaunsa auto?",
    "कौन सा ऑटो (which auto)?", "कौन सा ऑटो [Which one]?", "?", "? कौन सा?", "120?",
    "कौन सा ऑटो</arg_key>.gt;", "**कौन सा ऑटो**?", "`कौन सा ऑटो`?", '{"question": "कौन सा ऑटो?"}'])
def test_an_unusable_question_is_asked_for_again(reply):
    assert asked(reply) == ("कौन सा?", True)


@pytest.mark.parametrize("reply", [
    "कौन सा auto (आज वाला) या auto (कल वाला)?", "Auto Uber (कल वाला) या दूसरा कौन सा था?", "ऑटो (Rs 120) या (Rs. 90)?",
    "कौन सा ऑटो (आज वाला या कल वाला)?", "ऑटो (₹120) या (₹90)?", "UPI वाला ऑटो या दूसरा?", "कौन सा बताइए।"])
def test_an_ordinary_question_is_left_alone(reply):
    assert asked(reply) == (reply, False)


@pytest.mark.parametrize("reply", ["Kaunsa auto?", "कौन सा ऑटो?"])
def test_a_person_who_wrote_in_latin_letters_may_be_asked_in_either(reply):
    assert asked(reply, text="auto hata do") == (reply, False)


def test_the_letters_of_the_whole_conversation_count():
    def turns(first):
        return [{"role": "user", "content": first}, {"role": "assistant", "content": "Kitna?"}]

    assert asked("Kaunsa auto?", text="95", talk=turns("auto galat hai")) == ("Kaunsa auto?", False)
    assert asked("Kaunsa auto?", text="95", talk=turns("ऑटो गलत है")) == ("कौन सा?", True)


def test_a_tamil_speaker_is_not_asked_in_english():
    assert asked("Which auto?", "ஆட்டோ நீக்கு", "ta-IN") == ("எது?", True)


def test_english_is_fine_for_english():
    assert asked("Which auto?", "ऑटो हटा दो", "en-IN") == ("Which auto?", False)
    assert asked("Which auto (कौन सा)?", "delete auto", "en-IN") == ("Which one?", True)


def test_a_question_forced_by_a_doubt_is_cleaned_too():
    delete = done(dict(type="delete", entry_id=71, said_item="auto"))

    def forced(*questions):
        sarvam = FakeSarvam(replies=[delete, *map(ask, questions)])
        return interpret(sarvam, "auto हटा दो जी अभी", "hi-IN", AUTO, [], {}, [], TODAY).question

    assert forced("कौन सा ऑटो? (Which auto?)") == "कौन सा ऑटो?"
    assert forced("Which auto?", "कौन सा?") == "कौन सा?"
    with pytest.raises(NotUnderstood):
        forced("Which auto?", "Which auto?")
