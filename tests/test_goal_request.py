"""Telling wishes from expenses, and using only amounts that were said."""
import json

import pytest

from app.goal_request import GoalRequest, answered
from app.goal_signs import may_wish, names_a_goal, never_mind, wishes
from app.instructions import SCHEMA
from app.interpret import NotUnderstood, interpret
from app.sarvam import SarvamUnavailable
from app.store import Entry
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, off_topic, wish
from tests.test_interpret import TODAY, run

SHOES = dict(type="add", item="shoes", amount=1500, category="clothes_shopping")
GOLD = dict(type="add", item="gold", amount=2000, category="savings_gold")
WAITING = GoalRequest("set", saving=200_000)


def test_the_schema_stays_small():
    goal = SCHEMA["properties"]["goal"]["anyOf"][0]
    assert goal["required"] == ["kind"] and "goal" not in SCHEMA["required"]


@pytest.mark.parametrize("text", [
    "chai 40", "auto ko 120 diye", "चाय के 40 रुपये, ऑटो के 120", "bachche ki fees 2000", "बच्चों की फीस 5000 दी",
    "চা 20 টাকা, রিকশা 120 টাকা", "டீ 15 ரூபாய், ஆட்டோவுக்கு 120", "టీకి 20, ఆటోకి 120 అయ్యింది", "चहाला 20 रुपये, रिक्षाला 120 झाले",
    "ચાના 20 રૂપિયા, રિક્ષાના 120", "ಕಾಫಿಗೆ 20, ಆಟೋಗೆ 120 ಆಯ್ತು", "ചായയ്ക്ക് 15, ഓട്ടോയ്ക്ക് 120 രൂപ", "ਚਾਹ ਦੇ 20, ਆਟੋ ਦੇ 120 ਰੁਪਏ",
    "ଚା 10 ଟଙ୍କା, ଅଟୋ 120 ଟଙ୍କା", "how much did I spend today", "SIP 2000", "బ్రెడ్ తెచ్చాను 40",
    "ఆటోకి 50 ఇచ్చాను", "ఇంటికి వచ్చాను ఆటో 60", "ఆటోలో వచ్చా 60", "নেবু ২০ টাকা", "পারিবারিক খাবার 500", "সেমাই 40", "சேமியா 40",
    "ତେଲ ଡବା 150", "ବିସ୍କୁଟ ଡବା 60", "ദാമോദരന് 500 കൊടുത്തു", "ദാമോദരൻ 500", "goalkeeper gloves 500", "budget hotel 900",
    "saveetha hospital 500", "gold mein 2000 bachaye", "घर का राशन 500", "बच्चों के जूते 900 के लिए", "शाकाहारी थाळी 120",
    "கடையில வாங்கினேன் 200", "ಹಾಲು ತಂದೆ 50", "പാൽ വാങ്ങി 30", "ਦਵਾਈ ਲਈ 200", "દવા લીધી 200", "ଔଷଧ ଆଣିଲି 200", "ఉల్లిపాయలు కొన్నాను 80", "ਬੱਚਿਆਂ ਦੀ ਫੀਸ 900 ਦਿੱਤੀ"])
def test_ordinary_sentences_cost_no_check(text):
    assert not may_wish(text) and not names_a_goal(text)


def test_an_ordinary_expense_is_one_request():
    sarvam = FakeSarvam(replies=[done(CHAI)])
    assert run(sarvam).actions and (len(sarvam.asked), sarvam.decided) == (1, [])


@pytest.mark.parametrize("text", [
    "is mahine 2000 bachane hain", "इस महीने 2000 रुपये बचाने हैं", "এই মাসে 2000 টাকা জমাতে চাই", "இந்த மாசம் 2000 ரூபாய் சேமிக்கணும்",
    "ఈ నెల 2000 రూపాయలు దాచాలి", "या महिन्यात 2000 रुपये वाचवायचे आहेत", "આ મહિને 2000 રૂપિયા બચાવવા છે", "ಈ ತಿಂಗಳು 2000 ರೂಪಾಯಿ ಉಳಿಸಬೇಕು",
    "ഈ മാസം 2000 രൂപ സമ്പാദിക്കണം", "ਇਸ ਮਹੀਨੇ 2000 ਰੁਪਏ ਬਚਾਉਣੇ ਹਨ", "ଏ ମାସରେ 2000 ଟଙ୍କା ସଞ୍ଚୟ କରିବି", "can I spend 1500 on shoes",
    "1500 ke joote le sakta hoon", "क्या मैं 1500 के जूते ले सकता हूँ", "আমি কি 1500 টাকার জুতো কিনতে পারি", "1500 ரூபாய்க்கு செருப்பு வாங்கலாமா",
    "1500 పెట్టి చెప్పులు కొనొచ్చా", "मी 1500 चे बूट घेऊ शकतो का", "હું 1500 ના બૂટ લઈ શકું", "1500 ರೂಪಾಯಿ ಶೂ ತಗೋಬಹುದಾ", "1500 രൂപയുടെ ചെരിപ്പ് വാങ്ങാമോ",
    "ਮੈਂ 1500 ਦੇ ਬੂਟ ਲੈ ਸਕਦਾ ਹਾਂ", "ମୁଁ 1500 ଟଙ୍କାର ଜୋତା କିଣିପାରିବି କି", "How is my piggy bank", "2000 rakhne hain",
    "2000 जमा करने हैं", "इस महीने 2000 जोड़ने हैं", "put aside 2000", "keep 2000 this month", "2000 টাকা রাখতে চাই", "2000 எடுத்து வைக்கணும்",
    "2000 వెనకేయాలి", "2000 बाजूला ठेवायचे आहेत", "2000 ଟଙ୍କା ରଖିବି", "2000 રાખવા છે", "2000 ಎತ್ತಿಡಬೇಕು", "2000 മാറ്റിവെക്കണം", "2000 ਰੱਖਣੇ ਹਨ",
    "जूते लेने हैं 1500 के", "want to buy shoes 1500", "is it ok to buy shoes for 1500", "is 1500 too much for shoes",
    "1500 টাকার জুতো কেনা যাবে", "joote lene hain 1500 ke"])
def test_wishes_are_noticed_in_every_language(text):
    assert wishes(text) or names_a_goal(text)


@pytest.mark.parametrize("text,paid,looks", [
    ("can I buy shoes for 1500", 0, True), ("can I buy shoes for 1500", 0.5, True), ("can I buy shoes for 1500", 0.9, False),
    ("shoes 1500?", 0, True), ("shoes 1500", 0, False)])
def test_an_add_that_may_only_be_a_wish_is_looked_at_again(text, paid, looks):
    replies = [done(SHOES)] + ([{"paid": paid}] if text != "shoes 1500" else [])
    replies += [wish("afford", price=1500, item="shoes", category="clothes_shopping")] if looks else []
    result = run(FakeSarvam(replies=replies), text=text)
    assert (bool(result.goal), bool(result.actions)) == (looks, not looks)


@pytest.mark.parametrize("text,reply", [
    ("can I buy shoes for 1500", wish("afford", SHOES, price=1500, item="shoes")),
    ("can I buy shoes for 1500", wish("afford", {**SHOES, "amount": 1500}, item="shoes")),
    ("is mahine 2000 bachane hain", wish("set", GOLD, saving=2000)),
    ("I have 2000 till the 31st", wish("set", GOLD, money=2000))])
def test_the_wish_itself_is_never_saved_beside_its_goal(text, reply):
    result = run(FakeSarvam(replies=[reply, {"planned": 1, "said": 1, "paid": 1}]), text=text)
    assert result.goal and result.actions == []


@pytest.mark.parametrize("check", [{"paid": 0.2}, SarvamUnavailable("down")])
def test_an_add_beside_a_wish_without_a_price_is_not_saved_unchecked(check):
    both = wish("afford", SHOES, item="joote")
    result = run(FakeSarvam(replies=[both, check, both, ask("Did you buy them?")]), text="kya main 1500 ke joote le sakta hoon")
    assert result.actions == [] and result.question


def test_a_question_that_becomes_a_purchase_is_checked():
    sarvam = FakeSarvam(replies=[ask("Which shoes?"), done(SHOES), {"paid": 0.1}, ask("Did you buy them?")])
    assert run(sarvam, text="can I buy shoes for 1500").actions == []


CHECKED = {"correction": 0.95, "other": 0.95, "same": 0.05, "named": 1, "about_expense": 1}
BREAD = Entry(3, 1, "bread", 4000, "groceries", TODAY, False, 1)


@pytest.mark.parametrize("text,first,checks", [
    ("bread knife hata sakte ho", ask("Kya hatana hai?"), 1), ("can we remove the bread knife", off_topic(), 1),
    ("bread knife 90 hata sakte ho", done(dict(type="add", item="bread knife", amount=90)), 1),
    ("gullak ki bread knife hata do", ask("Kya hatana hai?"), 1)])
def test_no_removal_gets_past_the_check_of_names(text, first, checks):
    delete = done(dict(type="delete", entry_id=3, said_item="bread"))

    class Answering(FakeSarvam):
        """Its checks all say that something else than the bread is meant."""
        def decide(self, state, questions):
            self.decided.append((state, questions))
            return {key: float({**CHECKED, "paid": 0}[key.split("_")[0] if key != "about_expense" else key]) for key in questions}

    sarvam = Answering(replies=[first, *[delete] * 1, ask("Kaunsa?"), ask("Kaunsa?")])
    try:
        result = interpret(sarvam, text, "hi-IN", [BREAD], [], {}, [], TODAY)
    except NotUnderstood:
        return
    assert result.actions == []


@pytest.mark.parametrize("text", ["బ్రెడ్ తెచ్చాను 40", "నేను బ్రెడ్ 40 కి కొనగలిగాను", "chai 40?", "could we stop, chai 40"])
def test_an_ordinary_expense_is_saved_while_the_check_is_down(text):
    add = done({**CHAI, "item": "chai"})
    assert run(FakeSarvam(replies=[add, SarvamUnavailable("down")]), text=text).actions


@pytest.mark.parametrize("check", [{"paid": 0}, SarvamUnavailable("down")])
def test_can_i_afford_never_saves_even_when_the_model_insists(check):
    sarvam = FakeSarvam(replies=[done(SHOES), check, done(SHOES), ask("Did you buy them?")])
    result = run(sarvam, text="can I buy shoes for 1500")
    assert result.actions == [] and result.question == "Did you buy them?"


def test_what_was_bought_beside_a_wish_is_saved():
    both = done(CHAI, SHOES)
    apart = wish("afford", CHAI, price=1500, item="shoes", category="clothes_shopping")
    result = run(FakeSarvam(replies=[both, {"paid": 0.1}, apart]), text="chai 40 rupees, can I buy shoes for 1500 rupees")
    assert [a.item for a in result.actions] == ["chai"] and result.goal.price == 150_000


def test_the_amounts_of_a_goal_are_no_forgotten_prices():
    sarvam = FakeSarvam(replies=[wish("set", CHAI, saving=2000), {"planned": 1}])
    result = run(sarvam, text="chai 40 rupees, and save 2000 rupees")
    assert result.goal.saving == 200_000 and len(sarvam.asked) == 1


def test_money_put_into_gold_is_an_expense():
    sarvam = FakeSarvam(replies=[wish("set", saving=2000), {"planned": 0.05}, done(GOLD)])
    result = run(sarvam, text="gold mein 2000 bachaye")
    assert result.goal is None and result.actions[0].category == "savings_gold"


@pytest.mark.parametrize("reply,checks", [
    (done(dict(type="add", item="gullak", amount=150, category="home_items")), {"paid": 0.95}),
    (wish("set", saving=150), {"planned": 0.05}), (wish("status"), {"paid": 0.95}), (wish("afford", price=150), {"paid": 0.95})])
def test_a_gullak_that_was_bought_is_an_expense(reply, checks):
    bought = done(dict(type="add", item="gullak", amount=150, category="home_items"))
    text = "mitti ka dabba 150" if '"afford"' in reply else "gullak kharida 150"
    result = run(FakeSarvam(replies=[reply, checks, bought]), text=text)
    assert result.goal is None and result.actions[0].amount_paise == 15_000


@pytest.mark.parametrize("named", ["Daaru", "Alcohol", "alcohol"])
def test_an_own_category_is_known_by_the_name_on_the_page(named):
    sarvam = FakeSarvam(replies=[wish("afford", price=500, item="Alcohol", category=named)])
    goal = interpret(sarvam, "can I spend 500 on Alcohol", "en-IN", [], ["Daaru"], {}, [], TODAY,
                     shown={"Daaru": "Alcohol"}).goal
    assert (goal.category, goal.price) == ("Daaru", 50_000)


def test_gold_taken_for_an_expense_at_once_is_saved_after_one_check():
    sarvam = FakeSarvam(replies=[done(GOLD), {"paid": 0.95}])
    assert run(sarvam, text="gold mein 2000 bachaye").actions and len(sarvam.asked) == 1


def test_a_goal_is_kept_while_the_check_is_down():
    result = run(FakeSarvam(replies=[wish("set", saving=2000), SarvamUnavailable("down")]), text="save 2000")
    assert result.goal.saving == 200_000


@pytest.mark.parametrize("first", [off_topic(), ask("How much do you have?")])
def test_a_wish_found_off_topic_or_asked_about_is_looked_at_again(first):
    checks = [{"correction": 0, "named": 0}] if "off_topic" in first else []
    result = run(FakeSarvam(replies=[first, *checks, wish("set")]), text="I want to save money")
    assert result.goal == GoalRequest("set")


@pytest.mark.parametrize("text,fields,said,kept", [
    ("save 2000", dict(saving=2000), {}, (200_000, None)),
    ("save 2000", dict(saving=2000, money=10000), dict(said=0), (200_000, None)),
    ("mujhe bachana hai", dict(saving=2000), dict(said=0.4), (None, None)),
    ("do hazaar bachane hain", dict(saving=2000), dict(said=0.9), (200_000, None)),
    ("saadhe 3 hazaar bachane hain", dict(saving=3500), {}, (350_000, None)),
    ("save 2000", dict(saving=2000, money=2000), {}, (200_000, None))])
def test_only_amounts_that_were_said_are_used(text, fields, said, kept):
    sarvam = FakeSarvam(replies=[wish("set", **fields), {"planned": 1, "named": 1, **said}])
    goal = run(sarvam, text=text).goal
    assert (goal.saving, goal.money) == kept


def test_an_unheard_amount_is_dropped_while_the_check_is_down():
    sarvam = FakeSarvam(replies=[wish("afford", price=1500), SarvamUnavailable("down")])
    assert run(sarvam, text="can I buy shoes").goal.price is None


@pytest.mark.parametrize("raw", ["set", {"kind": "buy"}, {}, {"kind": "set", "saving": -5}, {"kind": "set", "money": 10 ** 9},
                                 {"kind": "set", "saving": "lots"}])
def test_a_goal_that_makes_no_sense_is_asked_for_again(raw):
    reply = json.dumps({**json.loads(done()), "goal": raw})
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=[reply, reply]), text="save 2000")


def test_stray_fields_are_left_out():
    reply = wish("status", saving=2000, item="x", price=5)
    assert run(FakeSarvam(replies=[reply]), text="piggy bank").goal == GoalRequest("status")


def test_a_lookup_stays_a_lookup():
    result = run(FakeSarvam(replies=[done(lookup=looking("2026-12-25", "2026-12-25"))]), text="how much did I save today")
    assert result.lookup and result.goal is None


@pytest.mark.parametrize("text,paise", [
    ("10000", 1_000_000), ("10,000 rupees", 1_000_000), ("₹10,000.", 1_000_000), ("10 हज़ार", 1_000_000), ("10 hazaar 500", 1_050_000),
    ("10000 रुपये", 1_000_000), ("10000 ரூபாய்", 1_000_000), ("10000 টাকা।", 1_000_000), ("chai 40", None), ("10000 hain", None),
    ("5000 6000", None), ("ten thousand", None), ("", None), ("0", None), ("99999999", None)])
def test_a_bare_amount_answers_the_question(text, paise):
    found = answered(text, WAITING)
    assert (found and found.money) == paise and (found is None or found.saving == 200_000)
    assert answered(text, None) is None


@pytest.mark.parametrize("text", ["rehne do", "Never mind.", "no", "रहने दो", "থাক", "வேண்டாம்", "వద్దు", "राहू द्या", "રહેવા દો", "ಬೇಡ", "വേണ്ട",
                                  "ਰਹਿਣ ਦਿਓ", "ଥାଉ"])
def test_never_mind(text):
    assert never_mind(text) and not never_mind(f"{text} chai 40")
