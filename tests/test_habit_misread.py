"""Expenses and questions with a habit word, a yes or the name of a goal in them belong to the model."""
from datetime import timedelta

import pytest

from app.habit_words import intent
from tests.calls import join, write
from tests.fakes import done, looking, same
from tests.test_goal_check import NOW, build  # noqa: F401
from tests.test_habits import seed
from tests.test_habit_tries import later, read
from tests.test_pots import add, data

PLAIN = {
    "en": ["Habit shampoo 220", "tried a new cafe, 300 rupees", "gym 500, my new habit",
           "How much did I spend on my coffee habit?", "Bought a kids' book Good Habits for 250",
           "dosa 80, wanted to try it", "Mobile recharge 299", "phone cover 200", "trip to office 120", "ok, chai 40",
           "no sugar tea 40", "chai 40", "okay so the auto was 90", "the try at pottery class cost 450",
           "How much did my phone cost this month?"],
    "hi": ["आज कम खर्च करने की कोशिश की, चाय 40 रुपये", "कोशिश संस्था को 500 रुपये दिए", "चाय के 40 रुपये हो गए",
           "मोबाइल रिचार्ज 299", "फोन ठीक कराया 500", "ठीक है, चाय 40", "हाँ, ऑटो के 90 दिए", "यात्रा का नाश्ता 150",
           "फोन पर कितना खर्च हुआ?"],
    "bn": ["অনেক চেষ্টা করে অটো পেলাম, ১২০ টাকা", "মোবাইল রিচার্জ ২৯৯", "ফোন রিচার্জ 299", "ঠিক আছে, চা 40",
           "হ্যাঁ, রিকশা 60", "ভ্রমণের বই 250", "ফোনে কত খরচ হলো?"],
    "ta": ["முயற்சி பண்ணி ஆட்டோ கிடைச்சுது, 120 ரூபாய்", "மொபைல் ரீசார்ஜ் 299", "சரி, டீ 40",
           "ஆமா, பஸ் 30", "போன் கவர் 200", "போன் செலவு எவ்வளவு?"],
    "te": ["ప్రయత్నం చేసి ఆటో దొరికింది, 120 రూపాయలు", "ఫోన్ రీఛార్జ్ 299", "సరే, టీ 40",
           "అవును, బస్సు 30", "ఫోన్ కవర్ 200", "ఫోన్ ఖర్చు ఎంత?"],
    "mr": ["खूप प्रयत्न करून रिक्षा मिळाली, 120 रुपये", "मोबाइल रिचार्ज 299", "चहा 40 रुपये, हो",
           "हो, बस 30", "फोन कव्हर 200", "फोनवर किती खर्च झाला?"],
    "gu": ["બહુ પ્રયત્ન પછી રિક્ષા મળી, 120 રૂપિયા", "ફોન રિચાર્જ 299", "હા, ચા 40",
           "બરાબર, બસ 30", "ફોન કવર 200", "ફોન પર કેટલો ખર્ચ થયો, કેટલા રૂપિયા?"],
    "kn": ["ತುಂಬಾ ಪ್ರಯತ್ನ ಮಾಡಿ ಆಟೋ ಸಿಕ್ಕಿತು, 120 ರೂಪಾಯಿ", "ಫೋನ್ ರೀಚಾರ್ಜ್ 299", "ಸರಿ, ಚಹಾ 40",
           "ಹೌದು, ಬಸ್ 30", "ಫೋನ್ ಕವರ್ 200", "ಫೋನ್ ಖರ್ಚು ಎಷ್ಟು?"],
    "ml": ["ഒരുപാട് ശ്രമം കഴിഞ്ഞ് ഓട്ടോ കിട്ടി, 120 രൂപ", "ഫോൺ റീചാർജ് 299", "ശരി, ചായ 40",
           "അതെ, ബസ് 30", "ഫോൺ കവർ 200", "ഫോൺ ചെലവ് എത്ര?"],
    "pa": ["ਬੜੀ ਕੋਸ਼ਿਸ਼ ਨਾਲ ਆਟੋ ਮਿਲਿਆ, 120 ਰੁਪਏ", "ਫੋਨ ਰੀਚਾਰਜ 299", "ਠੀਕ ਹੈ, ਚਾਹ 40",
           "ਹਾਂ, ਬੱਸ 30", "ਫੋਨ ਕਵਰ 200", "ਫੋਨ ਤੇ ਕਿੰਨਾ ਖ਼ਰਚਾ ਹੋਇਆ?"],
    "od": ["ବହୁତ ଚେଷ୍ଟା ପରେ ଅଟୋ ମିଳିଲା, 120 ଟଙ୍କା", "ଫୋନ ରିଚାର୍ଜ 299", "ଠିକ୍ ଅଛି, ଚା 40",
           "ହଁ, ବସ 30", "ଫୋନ କଭର 200", "ଫୋନରେ କେତେ ଖର୍ଚ୍ଚ ହେଲା?"],
}
ALL = [(code, text) for code, texts in PLAIN.items() for text in texts]
LOOKUP = done(lookup=looking(str(NOW.date()), str(NOW.date())))


@pytest.mark.parametrize("code,text", ALL)
def test_the_model_reads_it_with_nothing_of_ours_added(code, text, build):
    assert intent(text, None) is None
    for goal in (True, False):
        assert intent(text, {"habit": {"goal_question": goal}}) is None
    seen = []
    c = build(*[LOOKUP]*9, goal=False)
    join(c, code+"-IN")
    fake = c.app.state.sarvam._sarvam
    seed(c)
    for number, asked_first in enumerate((False, True)):
        if asked_first:
            assert data(write(c, "where can I save?", "ask"))["question"]
        before = len(fake.asked)
        result = data(write(c, text, f"say{number}"))
        assert result["kind"] != "saved" and not result.get("habit")
        seen.append(fake.asked[before])
    assert seen[0] == seen[1]
    assert not read(c)["try"] and not read(c)["goal"]


@pytest.mark.parametrize("text", ["yes", "Mobile recharge 299", "nothing yet"])
def test_an_old_question_is_over(text, build, monkeypatch):
    c = build(*[LOOKUP]*5, goal=False)
    seed(c)
    add(c)
    data(write(c, "where can I save?", "ask"))
    monkeypatch.setattr("app.guard.arrival", lambda: NOW+timedelta(minutes=5))
    data(write(c, text, "late"))
    assert not read(c)["try"]
    later(monkeypatch, 1)
    data(write(c, text, "tomorrow"))
    assert not read(c)["try"]


REFUSED = ["yes, delete Swiggy 100", "yes, stop Swiggy 100", "yes, no Swiggy 100", "हाँ, स्विगी 100 हटा दो",
           "हाँ, स्विगी 100 मत लिखो", "হ্যাঁ, সুইগি 100 মুছে দাও", "ஆமா, ஸ்விக்கி 100 நீக்கு", "అవును, స్విగ్గీ 100 తొలగించు",
           "हो, स्विगी 100 काढून टाका", "હા, સ્વિગી 100 કાઢી નાખો", "ಹೌದು, ಸ್ವಿಗ್ಗಿ 100 ಅಳಿಸಿ", "അതെ, സ്വിഗ്ഗി 100 നീക്കൂ",
           "ਹਾਂ, ਸਵਿਗੀ 100 ਹਟਾ ਦਿਓ", "ହଁ, ସ୍ୱିଗି 100 ହଟାଅ", "yes but not now", "I'll try it tomorrow", "don't stop the try"]


@pytest.mark.parametrize("text", REFUSED)
def test_a_yes_beside_a_refusal_changes_nothing(text):
    for goal in (True, False):
        assert intent(text, {"habit": {"goal_question": goal}}) == "unclear"


SMALL = {"en": "phone 299", "hi": "मोबाइल 299", "bn": "ফোন 299", "ta": "மொபைல் 299", "te": "ఫోన్ 299", "mr": "सहल 500",
         "gu": "ફોન 299", "kn": "ಫೋನ್ 299", "ml": "ഫോൺ 299", "pa": "ਫੋਨ 299", "od": "ଫୋନ 299"}


@pytest.mark.parametrize("code", SMALL)
def test_a_small_amount_is_asked_about_and_saved_as_neither(code, build):
    from app.i18n import strings
    said = SMALL[code]
    name, amount = said.split()
    c = build(done(dict(type="add", item=name, amount=int(amount), category="recharge_internet")),
              same(correction=0), goal=False)
    join(c, code+"-IN")
    seed(c)
    expenses = read(c)["expenses"]
    data(write(c, "where can I save?", "ask"))
    result = data(write(c, said, "small"))
    assert result["question"] == strings(code+"-IN")["habits_which"].format(name=name, amount=amount)
    assert not result["batch_id"] and not read(c)["goal"] and read(c)["expenses"] == expenses
    # The question stays open for the model, with what was said before.
    saved = data(write(c, strings(code+"-IN")["goals_spending"], "expense"))
    assert saved["changes"][0]["after"]["amount"] == int(amount) and not read(c)["goal"]


GOAL = {"en": "a goal", "hi": "लक्ष्य है", "bn": "জমানোর লক্ষ্য", "ta": "இலக்கு", "te": "లక్ష్యం", "mr": "बचतीचं ध्येय",
        "gu": "લક્ષ્ય", "kn": "ಗುರಿ", "ml": "ലക്ഷ്യം", "pa": "ਟੀਚਾ ਹੈ", "od": "ଲକ୍ଷ୍ୟ"}


@pytest.mark.parametrize("code", GOAL)
def test_the_small_amount_can_still_become_a_goal(code, build):
    c = build(goal=False)
    join(c, code+"-IN")
    seed(c)
    data(write(c, "where can I save?", "ask"))
    data(write(c, SMALL[code], "small"))
    saved = data(write(c, GOAL[code], "goal"))
    assert saved["batch_id"] and saved == data(write(c, GOAL[code], "goal"))
    goal, = data(c.get("/api/goals"))["goals"]
    assert [goal["name"], str(int(goal["target"]))] == SMALL[code].split()


def test_goal_alone_means_nothing_without_the_question():
    assert intent("a goal", None) is None and intent("a goal", {"habit": {"goal_question": True}}) is None


def test_a_thousand_is_a_goal(build):
    c = build(goal=False)
    seed(c)
    data(write(c, "where can I save?", "ask"))
    assert data(write(c, "phone 1,000", "phone"))["batch_id"]


LARGE = {"en": "My sister's wedding, 40,000", "hi": "बहन की शादी के लिए 40,000", "bn": "বোনের বিয়ের জন্য 40,000 টাকা",
         "ta": "தங்கச்சி கல்யாணத்துக்கு 40,000 ரூபாய்", "te": "చెల్లి పెళ్లి కోసం 40,000", "mr": "बहिणीच्या लग्नासाठी 40,000 रुपये",
         "gu": "બહેનના લગ્ન માટે 40,000", "kn": "ತಂಗಿ ಮದುವೆಗೆ 40,000", "ml": "അനിയത്തിയുടെ കല്യാണത്തിന് 40,000 രൂപ",
         "pa": "ਭੈਣ ਦੇ ਵਿਆਹ ਲਈ 40,000 ਰੁਪਏ", "od": "ଭଉଣୀର ବାହାଘର ପାଇଁ 40,000 ଟଙ୍କା"}


@pytest.mark.parametrize("code", LARGE)
def test_a_large_answer_with_an_unknown_name_is_never_saved_as_an_expense(code, build):
    """Heard live: "My sister's wedding, 40,000" became an expense right after "what would you like it for?"."""
    c = build(goal=False)
    join(c, code+"-IN")
    seed(c)
    expenses = read(c)["expenses"]
    data(write(c, "where can I save?", "ask"))
    asked = data(write(c, LARGE[code], "large"))
    assert "40,000" in asked["question"] and not asked["batch_id"] and read(c)["expenses"] == expenses
    assert data(write(c, GOAL[code], "goal"))["batch_id"]
    goal, = data(c.get("/api/goals"))["goals"]
    assert goal["target"] == 40000 and goal["name"] in LARGE[code]
    assert not any(ch.isdigit() for ch in goal["name"])


@pytest.mark.parametrize("text", ["For a new phone, 20,000 rupees", "नए फोन के लिए 20,000 रुपये", "নতুন ফোনের জন্য 20,000 টাকা",
                                  "ಹೊಸ ಫೋನ್‌ಗೆ 20,000 ರೂಪಾಯಿ", "ନୂଆ ଫୋନ ପାଇଁ 20,000 ଟଙ୍କା"])
def test_a_purpose_with_for_and_rupees_is_an_answer(text):
    assert intent(text, {"habit": {"goal_question": True}}) in ("purpose", "which")


@pytest.mark.parametrize("text", ["chai 40, rent 9,000", "salary 42,000", "फीस 400", "how much was rent, 9,000?", "rent 4,999"])
def test_other_words_after_the_goal_question_go_to_the_model(text):
    assert intent(text, {"habit": {"goal_question": True}}) is None


def test_a_large_amount_without_the_goal_question_goes_to_the_model():
    assert intent(LARGE["en"], {"habit": {"goal_question": False}}) is None and intent(LARGE["en"], None) is None
