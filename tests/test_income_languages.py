import pytest

from app.i18n import strings
from tests.fakes import FakeSarvam
from tests.test_goal_talk import DAY, mine, say  # noqa: F401
from tests.test_income_talk import receipts, reply
from tests.test_pot_talk import confirmed


@pytest.mark.parametrize("lang,received,question,refused", [
    ("en", "I got my salary of 7800", "How much came in this month?", "Salary hasn't arrived"),
    ("hi", "आज वेतन ७८०० आया", "इस महीने कितने पैसे आए?", "तनख़्वाह नहीं आई"),
    ("bn", "বেতন পেলাম ৭৮০০ টাকা", "এই মাসে কত টাকা এসেছে?", "বেতন পাইনি"),
    ("ta", "சம்பளம் 7800 வந்தது", "இந்த மாதம் எவ்வளவு பணம் வந்தது?", "சம்பளம் வரவில்லை"),
    ("te", "జీతం 7800 వచ్చింది", "ఈ నెల ఎంత వచ్చింది?", "జీతం రాలేదు"),
    ("mr", "पगार ७८०० आला", "या महिन्यात किती पैसे आले?", "पगार आला नाही"),
    ("gu", "પગાર ૭૮૦૦ આવ્યો", "આ મહિને કેટલા આવ્યા?", "પગાર નથી આવ્યો"),
    ("kn", "ಸಂಬಳ 7800 ಬಂತು", "ಈ ತಿಂಗಳು ಎಷ್ಟು ಬಂತು?", "ಸಂಬಳ ಬಂದಿಲ್ಲ"),
    ("ml", "ശമ്പളം 7800 കിട്ടി", "ഈ മാസം എത്ര കിട്ടി?", "ശമ്പളം കിട്ടിയില്ല"),
    ("pa", "ਤਨਖਾਹ ੭੮੦੦ ਆਈ", "ਇਸ ਮਹੀਨੇ ਕਿੰਨੇ ਪੈਸੇ ਆਏ?", "ਤਨਖਾਹ ਨਹੀਂ ਆਈ"),
    ("od", "ଦରମା ୭୮୦୦ ମିଳିଲା", "ଏ ମାସରେ କେତେ ଆସିଲା?", "ଦରମା ମିଳିନି")])
def test_add_question_refusal(lang, received, question, refused, say, store, mine):
    code = lang + "-IN"
    result = say(confirmed(reply(amount=7800)), received, language=code)
    assert result.kind == "saved" and "7,800" in result.answer
    lookup = reply(None, None, "in", month="2026-12")
    answer = say(confirmed(lookup), question, "lookup", language=code)
    assert "7,800" in answer.answer and strings(code)["income_partial"] in answer.answer
    assert say(confirmed(reply(amount=7800)), refused, "no", language=code).question
    assert len(receipts(store, mine)) == 1


@pytest.mark.parametrize("text", ["salary arrived", "salary arrived on 30 November", "salary received yesterday",
                                  "salary arrived on 2026-10-10", "salary received 1.234", "salary received 2 or 3"])
def test_no_invented_amount_even_with_check(text, say, store, mine):
    assert say(confirmed(reply(amount=30)), text).question
    assert not receipts(store, mine)


def test_cancelled_missing_amount(store, mine, say):
    assert say(confirmed(reply(amount=None)), "salary came in yesterday").question
    assert not say(FakeSarvam(), "never mind", "stop").batch_id
    assert not receipts(store, mine)


def test_old_lookup_cannot_write_even_if_a_model_changes_its_mind(monkeypatch, say, store, mine):
    from app.income_talk import IncomeStep
    from app.reply import OFF_TOPIC, Understood
    from tests.fakes import done, looking
    assert say(FakeSarvam(replies=[done(lookup=looking(str(DAY), str(DAY)))]), "spent today?").answer
    fake = IncomeStep(dict(op="add", kind="salary", item="Salary", amount=2000, date=str(DAY)))
    replies = iter([Understood([], None, None, income=fake), OFF_TOPIC])  # read with the old total first
    monkeypatch.setattr("app.recording.interpret", lambda *a, **kw: next(replies))
    assert not say(FakeSarvam(), "and last month?", "past").batch_id
    assert not receipts(store, mine)


@pytest.mark.parametrize("text,kind", [
    ("पापा को 5000 दिए", "gift"), ("मैंने पापा को 5000 दिए", "gift"), ("papa ne 5000 liye", "gift"),
    ("dad gave the shop 5000", "gift"), ("my salary hasn't arrived 5000", "salary"),
    ("has my salary arrived 5000", "salary"), ("salary would have arrived 5000", "salary"),
    ("salary came in 5000 but don't record it", "salary"), ("salary received 5000, put it into Goa", "salary"),
    ("salary 5000 arrives next month", "salary"), ("got a phone from the shop for 5000", "business"),
    ("salary arrived 5000 last week", "salary"), ("salary credited 5000 on the 1st", "salary"),
    ("salary credited 5000, salary was not 4000", "salary")])
def test_ambiguous_direction_and_dates(text, kind, say):
    assert not say(confirmed(reply(kind, 5000)), text).batch_id


@pytest.mark.parametrize("text,kind", [
    ("पापा ने मुझे 5000 दिए", "gift"), ("बाबांनी 5000 दिले", "gift"),
    ("বাবা 5000 টাকা দিলেন", "gift"), ("அப்பா 5000 கொடுத்தார்", "gift"),
    ("నాన్న 5000 ఇచ్చారు", "gift"), ("પપ્પાએ 5000 આપ્યા", "gift"),
    ("ಅಪ್ಪ 5000 ಕೊಟ್ಟರು", "gift"), ("അച്ഛൻ 5000 രൂപ തന്നു", "gift"),
    ("ਪਾਪਾ ਨੇ 5000 ਦਿੱਤੇ", "gift"), ("ବାପା 5000 ଟଙ୍କା ଦେଲେ", "gift"),
    ("Dad gave me 5000", "gift"), ("I received five thousand as salary", "salary")])
def test_source_or_amount_in_words(text, kind, say):
    assert say(confirmed(reply(kind, 5000)), text).batch_id


def test_wrong_order_cannot_reverse_a_correction(say):
    say(confirmed(reply(amount=43000)), "salary received 43000")
    result = say(confirmed(reply(amount=42000, old=43000, op="change")), "salary was 43000, not 42000", "b")
    assert not result.batch_id


def test_calendar_names_are_not_substrings_of_other_words():
    from app.income_talk import _month
    from app.wording import plain
    from app.i18n import LANGUAGES
    suffixes = ("में", "মাসে", "மாதம்", "లో", "मध्ये", "માં", "ತಿಂಗಳಲ್ಲಿ", "മാസം", "ਵਿੱਚ", "ରେ", "in", "mein")
    for lang, suffix in zip(LANGUAGES, suffixes, strict=True):
        for m in range(1, 13):
            text = strings(lang)[f"month_{m}"] + " " + suffix
            assert _month(plain(text), DAY) == DAY.replace(month=m, day=1)
    assert _month("maybe", DAY) is None
    assert _month("इस महीने में", DAY) == DAY.replace(day=1)
