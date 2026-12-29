"""Hinglish: Hindi in Latin letters on the page, and plain Hindi for the ear."""
import re
from types import SimpleNamespace as NS

import pytest

from app.chat_words import _BOOK, _valid
from app.equivalents import fitting
from app.i18n import HINGLISH, LANGUAGES, own_letters, spoken, strings
from app.insight_text import fault, view
from app.insights import _messages
from app.instructions import instructions
from app.interpret import interpret
from app.performer import VOICES, Performer
from app.sarvam import Sarvam
from app.story import script
from tests.fakes import FakeSarvam, ask
from tests.test_insights import BOOK, FINDINGS, TODAY as INSIGHT_DAY, claim, verify
from tests.test_questions import AUTO, TODAY
from tests.test_sarvam import Client

WHICH = "Kaunsa auto, 120 wala ya 90 wala?"


def test_speech_goes_to_sarvam_as_hindi():
    assert [code for code in LANGUAGES if spoken(code) != code] == [HINGLISH]
    client = Client()
    Sarvam(client).listen(b"x", "audio/webm", HINGLISH)
    Sarvam(client).speak("Is hafte 40 rupaye", HINGLISH)
    assert [call["language_code"] for call in client.calls] == ["hi-IN", "hi-IN"]


def test_the_story_voice_speaks_hindi():
    asked = []
    client = NS(text_to_speech=NS(convert=lambda **call: asked.append(call) or NS(audios=["eA=="])))
    assert Performer(client, "any", NS(use=lambda *_: True), 5).perform("Aaiye!", HINGLISH) == b"x"
    assert (asked[0]["language_code"], asked[0]["speaker"]) == ("hi-IN", VOICES["hi-IN"])


@pytest.mark.parametrize("said", ["auto hata do", "ऑटो हटा दो"])
@pytest.mark.parametrize("first,tries", [(WHICH, 1), ("कौन सा ऑटो?", 2)])
def test_questions_are_in_latin_letters_whatever_was_heard(said, first, tries):
    sarvam = FakeSarvam(replies=[ask(first), ask(WHICH)])
    assert interpret(sarvam, said, HINGLISH, AUTO, [], {}, [], TODAY).question == WHICH
    assert len(sarvam.asked) == tries


def test_the_model_is_told_to_write_latin_letters():
    order = instructions(HINGLISH, [], [], TODAY, {})
    assert own_letters(HINGLISH) in order and "in its own script" not in order
    assert "in Hindi, in its own script" in instructions("hi-IN", [], [], TODAY, {})


def test_names_and_replies_are_in_latin_letters():
    assert fitting("चाय", "Chai", HINGLISH) == "Chai" and fitting("tea", "चाय", HINGLISH) is None
    assert _BOOK[HINGLISH] == "khata" and _BOOK["hi-IN"] == "खाता"
    assert _valid("Khate mein dekhte hain.", HINGLISH, {}, False)
    assert not _valid("खाते में देखते हैं।", HINGLISH, {}, False)


def test_no_devanagari_and_one_spelling():
    told = [line for part in script(HINGLISH).values() for line in ([part] if isinstance(part, str) else part)]
    for text in (*strings(HINGLISH).values(), *told):
        assert not re.search("[\u0900-\u0d7f]", text), text
        assert not re.search(r"\b(nahin|hein|he|kia|mahiney|rupay|rupees|jyada|jyaada|zyaada|yaha|khaata|acha|bro)\b", text, re.I), text


@pytest.mark.parametrize("action,why", [
    ("Uber wale din ghar se khaakar niklein.", None), ("Uber वाले दिन घर से खाकर निकलें।", "letters of another script"),
    ("Swiggy aur Uber saath mein kam karein.", "less of both"), ("Dono thoda kam karein.", "less of both"),
    ("Shukravar ko ghar par khayein.", "an unproven day"), ("Friday ko ghar par khayein.", "an unproven day"),
    ("Swiggy par fizool kharch na karein.", "scolds"), ("Swiggy chhodkar rupaye bachayein.", "an amount of money")])
def test_the_step_of_an_insight(action, why):
    assert fault(action, verify(claim(), BOOK, FINDINGS, INSIGHT_DAY), BOOK, INSIGHT_DAY, HINGLISH) == why


def test_the_model_writes_insights_in_latin_letters():
    insight = verify(claim(), BOOK, FINDINGS, INSIGHT_DAY)
    assert own_letters(HINGLISH) in _messages(BOOK, FINDINGS, INSIGHT_DAY, HINGLISH)[0]["content"]
    assert "Devanagari" not in _messages(BOOK, FINDINGS, INSIGHT_DAY, "hi-IN")[0]["content"]
    shown = view(insight, HINGLISH)
    assert all(shown[part][0].isupper() and shown[part].isascii() for part in ("title", "fact", "action", "swap"))
