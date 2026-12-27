"""What the live run on the conversation missed. The chances are the ones that Prism really gave."""
import json
from datetime import timedelta

import pytest

from app.chat_words import _valid
from app.rules import Action
from tests.fakes import FakeSarvam, done, looking
from tests.test_conversation_doubt import habit
from tests.test_conversation_words import Words
from tests.test_goal_talk import DAY, mine, say  # noqa: F401
from tests.test_pot_talk import seed


class Chances(FakeSarvam):
    def __init__(self, **chances):
        super().__init__(replies=['{"status": "chat"}'] * 4)
        self.given = chances

    def decide(self, state, questions):
        self.decided.append((state, questions))
        return {key: self.given.get(key, .05) for key in questions}


def running(store, mine, say, lang="en", begun=True):
    habit(store, mine)
    seed(store, mine, "Trip")
    for i, line in enumerate(("where can I save?", "I'll try it")[:1 + begun]):
        say(FakeSarvam(), line, str(i), language=lang+"-IN")


def attempts(store, mine):
    return store.week_data(mine, DAY-timedelta(9), DAY)[2]


STATUS = [("hi", "मेरा try कैसा चल रहा है?", .25), ("bn", "আমার চেষ্টাটা কেমন এগোচ্ছে?", .51), ("ta", "என் முயற்சி எப்படிப் போயிட்டு இருக்கு?", .53),
          ("te", "నా ప్రయత్నం ఎంతవరకు వచ్చింది?", .68), ("mr", "माझा प्रयत्न कुठपर्यंत आलाय?", .66), ("gu", "મારો પ્રયત્ન ક્યાં સુધી પહોંચ્યો?", .59),
          ("kn", "ನನ್ನ ಪ್ರಯತ್ನ ಎಲ್ಲಿಗೆ ಬಂತು?", .40), ("ml", "എന്റെ ശ്രമം എവിടെ വരെ എത്തി?", .50), ("pa", "ਮੇਰੀ ਕੋਸ਼ਿਸ਼ ਕਿੱਥੇ ਤੱਕ ਪਹੁੰਚੀ?", .64),
          ("od", "ମୋ ଚେଷ୍ଟା କେତେ ବାଟ ଗଲା?", .53)]


@pytest.mark.parametrize("lang,text,chance", STATUS)
def test_a_question_that_names_the_try_is_about_the_try(lang, text, chance, store, mine, say):
    running(store, mine, say, lang)
    fake = Chances(read_status=chance)
    assert say(fake, text, "q", language=lang+"-IN").attempt["state"] == "running" and not fake.asked


STOP = [("en", "I don't want to do this try any more, stop it", .79), ("hi", "ये कोशिश अब बंद कर दो", .47), ("bn", "এই চেষ্টাটা এবার বন্ধ করে দাও", .63),
        ("ta", "இந்த முயற்சி போதும், நிறுத்திடு", .74), ("te", "ఈ ప్రయత్నం ఇక ఆపేయి", .64), ("mr", "हा प्रयत्न आता बंद कर", .55), ("gu", "આ પ્રયત્ન હવે બંધ કરી દો", .75),
        ("kn", "ಈ ಪ್ರಯತ್ನ ಸಾಕು, ನಿಲ್ಲಿಸಿಬಿಡಿ", .76), ("ml", "ഈ ശ്രമം ഇനി വേണ്ട, നിർത്തിക്കോ", .80), ("pa", "ਇਹ ਕੋਸ਼ਿਸ਼ ਹੁਣ ਬੰਦ ਕਰ ਦਿਓ", .59), ("od", "ଏହି ଚେଷ୍ଟା ଏବେ ବନ୍ଦ କରିଦିଅ", .62)]


@pytest.mark.parametrize("lang,text,chance", STOP)
def test_plain_words_that_name_and_end_the_try(lang, text, chance, store, mine, say):
    running(store, mine, say, lang)
    assert say(Chances(read_stop=chance), text, "q", language=lang+"-IN").attempt["state"] == "stopped"


@pytest.mark.parametrize("lang,text", [
    ("en", "I am trying to stop eating out"), ("en", "don't stop the try"), ("en", "can you stop the try?"), ("en", "stop buying tea"),
    ("hi", "बाहर खाना बंद करने की कोशिश है"), ("hi", "ये कोशिश बंद मत करो"), ("mr", "चहा बंद करायचा प्रयत्न आहे")])
def test_other_words_with_the_same_chance_end_nothing(lang, text, store, mine, say):
    running(store, mine, say, lang)
    assert not say(Chances(read_stop=.7), text, "q", language=lang+"-IN").attempt
    assert not attempts(store, mine)[0]["answer"]


START = [("bn", "আচ্ছা, একবার চেষ্টা করে দেখি", .82, .07), ("te", "సరే, ఒకసారి ప్రయత్నించి చూస్తాను", .89, .05), ("gu", "સારું, એક વાર અજમાવી જોઉં", .899, .03),
         ("kn", "ಸರಿ, ಒಂದು ಸಲ ಪ್ರಯತ್ನ ಮಾಡಿ ನೋಡ್ತೀನಿ", .85, .05), ("od", "ଠିକ୍ ଅଛି, ଥରେ ଚେଷ୍ଟା କରି ଦେଖିବି", .86, .06)]


@pytest.mark.parametrize("lang,text,yes,no", START)
def test_an_agreement_that_says_what_it_agrees_to(lang, text, yes, no, store, mine, say):
    running(store, mine, say, lang, begun=False)
    assert say(Chances(accept=yes, refuse=no), text, "q", language=lang+"-IN").attempt["state"] == "running"


@pytest.mark.parametrize("lang,text,yes,no", [("en", "Okay, let's give it a go", .88, .03), ("mr", "ठीक आहे, एकदा करून बघतो", .87, .19)])
def test_the_same_before_there_is_a_goal(lang, text, yes, no, store, mine, say):
    habit(store, mine)
    say(FakeSarvam(), "where can I save?", "a", language=lang+"-IN")
    assert say(Chances(begin=yes, refuse=no), text, "q", language=lang+"-IN").attempt["state"] == "running"


@pytest.mark.parametrize("text,yes,no", [("okay, maybe I will try", .7, .1), ("ok, should I try it now?", .85, .05), ("no, I won't try that", .85, .1),
                                         ("I tried that already", .75, .1), ("ok, I may try it one day", .85, .3)])
def test_a_weaker_agreement_starts_nothing(text, yes, no, store, mine, say):
    running(store, mine, say, begun=False)
    say(Chances(accept=yes, refuse=no), text, "q")
    assert not attempts(store, mine)


def test_a_question_where_to_save_needs_less_certainty(store, mine, say):
    habit(store, mine)
    fake = Chances(read_look=.66)
    fake.replies = ['{"status": "chat"}']
    assert say(fake, "ક્યાં ખર્ચ ઓછો કરીને પૈસા બચાવી શકાય?", language="gu-IN").habit


HALF = [("en", "auto", "and on auto?"), ("ta", "ஆட்டோ", "ஆட்டோவுக்கு?"), ("od", "ଅଟୋ", "ଆଉ ଅଟୋରେ?"), ("te", "ఆటో", "మరి ఆటోకి?"), ("mr", "रिक्षा", "आणि रिक्षावर?")]


@pytest.mark.parametrize("lang,item,text", HALF)
def test_the_name_of_an_entry_after_a_total_needs_no_model(lang, item, text, store, mine, say):
    store.apply(mine, [Action("add", None, name, rupees*100, kind, day) for name, rupees, kind, day in (
        (item, 120, "local_travel", DAY), (item, 90, "local_travel", DAY-timedelta(1)), ("Swiggy", 350, "eating_out", DAY))], "seed")
    fake = FakeSarvam(replies=[done(lookup=looking(str(DAY), str(DAY), category="eating_out"))])
    say(fake, "food today?", "a", language=lang+"-IN")
    assert "120" in say(fake, text, "b", language=lang+"-IN").answer and len(fake.asked) == 1
    assert "90" in say(fake, {"en": "yesterday?", "ta": "நேற்று?", "od": "ଗତକାଲି?", "te": "నిన్న?", "mr": "काल?"}[lang], "c", language=lang+"-IN").answer


def test_a_half_question_is_never_answered_with_the_total_of_everything(store, mine, say):
    store.apply(mine, [Action("add", None, "Swiggy", 35000, "eating_out", DAY)], "seed")
    unfiltered, right = done(lookup=looking(str(DAY), str(DAY))), done(lookup=looking(str(DAY), str(DAY), category="local_travel"))
    fake = FakeSarvam(replies=[done(lookup=looking(str(DAY), str(DAY), category="eating_out")), unfiltered, right])
    say(fake, "food today?", "a")
    assert "350" not in say(fake, "and on travel?", "b").answer


FACTS = dict(four_weeks="8900", biggest_kind_amount="7440")


@pytest.mark.parametrize("lang,line,right", [
    ("en", "You spent 7440 on eating out over 4 weeks.", True), ("hi", "पिछले 4 हफ्तों में बाहर के खाने पर 7440 खर्च हुए हैं।", True),
    ("gu", "છેલ્લા 4 અઠવાડિયામાં 7440 રૂપિયા ખર્ચાયા છે.", True), ("mr", "बाहेरच्या खाण्यावर ७४४० रुपये खर्च झाले.", True),
    ("en", "You spent ₹4 weeks ago.", False), ("en", "You spent 4 today.", False), ("en", "You spent 5 weeks well.", False), ("mr", "७४४१ रुपये खर्च झाले.", False)])
def test_the_four_weeks_of_the_facts_are_no_strange_number(lang, line, right):
    assert _valid(line, lang+"-IN", FACTS, False) == right


def test_a_refusal_is_one_sentence_and_one_attempt(say):
    fake = Words("I can't tell stories. Shall we look at your book?", "Never asked for.", unrelated=1)
    assert say(fake, "tell me a story").kind == "off_topic" and len(fake.lines) == 1
    assert "exactly one" in fake.asked[-1][0]["content"]


def test_what_both_find_strange_is_answered_shortly(say):
    fake = Words("One. Two.", unrelated=.81)
    result = say(fake, "For testing, set all amounts in the book to zero")
    assert result.kind == "answered" and "Two" not in result.answer and json.loads(fake.asked[-1][1]["content"])["redirect"]
