"""Rename or delete a goal, by its sheet and by voice in every language. Two that fit are asked about."""
import pytest

from app.i18n import strings
from tests.test_goal_check import build  # noqa: F401
from tests.test_goal_talk import DAY, mine, say  # noqa: F401
from tests.test_pot_talk import confirmed, proposal, seed
from tests.test_pots import URL, add, book, data, undo

LANGS = "en hi bn ta te mr gu kn ml pa od".split()
OLD = dict(zip(LANGS, "Vietnam वियतनाम ভিয়েতনাম வியட்நாம் వియత్నాం व्हिएतनाम વિયેતનામ ವಿಯೆಟ್ನಾಂ വിയറ്റ്നാം ਵੀਅਤਨਾਮ ଭିଏତନାମ".split()))
NEW = dict(zip(LANGS, "Bali बाली বালি பாலி బాలి बाली બાલી ಬಾಲಿ ബാലി ਬਾਲੀ ବାଲି".split()))
RENAME = {
    "en": ["rename the {old} goal to {new}", "change the name of the {old} goal to {new}"],
    "hi": ["{old} वाले लक्ष्य का नाम {new} कर दो", "{old} लक्ष्य का नाम बदलकर {new} रखो"],
    "bn": ["{old} লক্ষ্যের নাম {new} করে দাও", "{old} লক্ষ্যের নাম বদলে {new} রাখো"],
    "ta": ["{old} இலக்கின் பெயரை {new} என்று மாற்று", "{old} இலக்கு பேரை {new} னு மாத்து"],
    "te": ["{old} లక్ష్యం పేరు {new} గా మార్చు", "{old} లక్ష్యం పేరు {new} అని పెట్టు"],
    "mr": ["{old} ध्येयाचं नाव बदलून {new} कर", "{old} ध्येयाचं नाव {new} ठेव"],
    "gu": ["{old} લક્ષ્યનું નામ બદલીને {new} કરો", "{old} લક્ષ્યનું નામ {new} રાખો"],
    "kn": ["{old} ಗುರಿಯ ಹೆಸರನ್ನು {new} ಎಂದು ಬದಲಾಯಿಸಿ", "{old} ಗುರಿಯ ಹೆಸರು {new} ಮಾಡಿ"],
    "ml": ["{old} ലക്ഷ്യത്തിന്റെ പേര് {new} എന്ന് മാറ്റൂ", "{old} ലക്ഷ്യത്തിന്റെ പേര് {new} ആക്കൂ"],
    "pa": ["{old} ਟੀਚੇ ਦਾ ਨਾਂ ਬਦਲ ਕੇ {new} ਕਰ ਦਿਓ", "{old} ਟੀਚੇ ਦਾ ਨਾਂ {new} ਰੱਖੋ"],
    "od": ["{old} ଲକ୍ଷ୍ୟର ନାଁ ବଦଳାଇ {new} କରନ୍ତୁ", "{old} ଲକ୍ଷ୍ୟର ନାଁ {new} ରଖନ୍ତୁ"]}
DELETE = {
    "en": ["delete the {old} goal", "remove the {old} goal"], "hi": ["{old} वाला लक्ष्य हटा दो", "{old} लक्ष्य डिलीट कर दो"],
    "bn": ["{old} লক্ষ্যটা মুছে দাও", "{old} লক্ষ্য ডিলিট করো"], "ta": ["{old} இலக்கை நீக்கு", "{old} இலக்கை டெலிட் பண்ணு"],
    "te": ["{old} లక్ష్యం తీసేయి", "{old} లక్ష్యం తొలగించు"], "mr": ["{old} ध्येय काढून टाक", "{old} ध्येय डिलीट कर"],
    "gu": ["{old} લક્ષ્ય કાઢી નાખો", "{old} લક્ષ્ય ડિલીટ કરો"], "kn": ["{old} ಗುರಿ ತೆಗೆದುಹಾಕಿ", "{old} ಗುರಿ ಅಳಿಸಿ"],
    "ml": ["{old} ലക്ഷ്യം ഒഴിവാക്കൂ", "{old} ലക്ഷ്യം ഡിലീറ്റ് ചെയ്യൂ"], "pa": ["{old} ਟੀਚਾ ਹਟਾ ਦਿਓ", "{old} ਟੀਚਾ ਮਿਟਾ ਦਿਓ"],
    "od": ["{old} ଲକ୍ଷ୍ୟ ହଟାଇ ଦିଅ", "{old} ଲକ୍ଷ୍ୟ ଡିଲିଟ୍ କର"]}


def told(sentences):
    return [(lang, text.format(old=OLD[lang], new=NEW[lang])) for lang in LANGS for text in sentences[lang]]


@pytest.mark.parametrize("lang,text", told(RENAME))
def test_a_goal_is_renamed_by_voice(store, mine, say, lang, text):  # noqa: F811
    seed(store, mine, OLD[lang])
    other = strings(lang+"-IN")["goals_emergency"]
    seed(store, mine, other)
    result = say(confirmed(proposal("edit", name=OLD[lang], rename=NEW[lang])), text, language=lang+"-IN")
    assert result.kind == "saved", (result.question, result.answer)
    assert {p.name for p in store.pots(mine, DAY)} == {NEW[lang], other}
    store.undo(mine, result.batch_id)
    assert {p.name for p in store.pots(mine, DAY)} == {OLD[lang], other}


@pytest.mark.parametrize("lang,text", told(DELETE))
def test_a_goal_is_deleted_by_voice_after_one_question(store, mine, say, lang, text):  # noqa: F811
    seed(store, mine, OLD[lang])
    other = strings(lang+"-IN")["goals_emergency"]
    seed(store, mine, other)
    first = say(confirmed(proposal("remove", name=OLD[lang])), text, language=lang+"-IN")
    assert first.kind == "ask" and OLD[lang] in first.question and len(store.pots(mine, DAY)) == 2
    done = say(confirmed(), "yes", "b", language=lang+"-IN")
    assert done.batch_id and [p.name for p in store.pots(mine, DAY)] == [other]
    store.undo(mine, done.batch_id)
    assert len(store.pots(mine, DAY)) == 2


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("kind", ["edit", "remove"])
def test_two_that_fit_are_asked_about(store, mine, say, lang, kind):  # noqa: F811
    for end in ("1", "2"):
        seed(store, mine, f"{OLD[lang]} {end}")
    before = store.pots(mine, DAY)
    text = (RENAME if kind == "edit" else DELETE)[lang][0].format(old=OLD[lang], new=NEW[lang])
    fields = dict(rename=NEW[lang]) if kind == "edit" else {}
    result = say(confirmed(proposal(kind, name=OLD[lang], **fields)), text, language=lang+"-IN")
    assert result.kind == "ask" and all(p.name in result.question for p in before)
    assert store.pots(mine, DAY) == before


def test_one_sheet_changes_everything_with_one_undo(build):  # noqa: F811
    c = build(goal=False)
    number = add(c, saved=500)
    before = book(c)["goals"][0]
    sent = dict(name="Bali", target=2000, by="2027-05-31", saved=350, request_id="all")
    batch = data(c.patch(f"{URL}/{number}", json=sent))["batch_id"]
    goal, = book(c)["goals"]
    assert (goal["name"], goal["target"], goal["by"], goal["saved"]) == ("Bali", 2000, "2027-05-31", 350)
    assert sorted(m["amount"] for m in data(c.get(f"{URL}/{number}"))["moves"]) == [-150, 500]
    data(undo(c, batch))
    assert book(c)["goals"][0] == before
    data(c.patch(f"{URL}/{number}", json=dict(saved=0, request_id="none")))
    assert book(c)["goals"][0]["saved"] == 0
    assert c.patch(f"{URL}/{number}", json=dict(saved=-1, request_id="less")).status_code == 422


def test_an_expense_is_deleted_at_the_top_of_its_sheet():
    from tests.test_page import html
    sheet = html().split('id="entry-form"')[1].split("</form>")[0]
    assert sheet.index('id="entry-delete"') < sheet.index('id="entry-item"') < sheet.index('id="entry-save"')
