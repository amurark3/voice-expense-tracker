"""Translates en-IN.json into the other languages, adding only what is missing.

Strings already in a file are kept, because people correct them by hand.
  python -m tools.make_translations                  fill in what is missing
  python -m tools.make_translations --redo undo,save translate these again
  python -m tools.make_translations --only ta-IN     just these languages
"""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.i18n import FOLDER, LANGUAGES, placeholders, strings
from app.interpret import LANGUAGE_NAMES
from app.sarvam import SarvamUnavailable, connect

BATCH = 25
AT_ONCE = 2
RETRY_SECONDS = 15
SOURCE = "en-IN"

INSTRUCTIONS = """Translate the texts of a phone app where people in India speak their daily expenses.
Reply with one JSON object: the same keys, each with its text in {language}, in {language} script.
- Write what a friend would say aloud: short, warm, everyday words. Respectful "you" (like aap), never official
  or bookish wording. Use the English word people really say (mic, petrol, recharge), in {language} script.
- Keep every {{placeholder}} exactly, with its English name. Put it where it sounds natural. A placeholder may
  hold any name, so do not attach endings to it and do not make words agree with its gender.
- Texts starting with a placeholder are spoken aloud. Rupees is the word for rupees, not a symbol.
- period_ texts are used inside a sentence and must say when: "on 5 May", "in May". date_short is just the date.
- Buttons (one to three words in English) stay as short as the English.
- first_example and typed_example: do not translate them. Write what a {language} speaker would really say
  about small daily purchases at home, with amounts in digits 0-9.
- cat_ texts are names of kinds of spending. month_ texts are month names as people say them."""


def _checked(reply: str, wanted: dict[str, str]) -> dict[str, str]:
    data = json.loads(reply)
    if not isinstance(data, dict):
        raise ValueError("not an object")
    for key, english in wanted.items():
        text = data.get(key)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{key} is missing")
        if sorted(placeholders(text)) != sorted(placeholders(english)):
            raise ValueError(f"{key} has other placeholders")
    return {key: data[key].strip() for key in wanted}


def _schema(keys) -> dict:
    return {"type": "object", "properties": {key: {"type": "string"} for key in keys},
            "required": list(keys), "additionalProperties": False}


def _batch(sarvam, language: str, wanted: dict[str, str], wait: float) -> dict[str, str]:
    messages = [{"role": "system", "content": INSTRUCTIONS.format(language=LANGUAGE_NAMES[language])},
                {"role": "user", "content": json.dumps(wanted, ensure_ascii=False)}]
    try:
        return _checked(sarvam.ask(messages, _schema(wanted), 60), wanted)
    except (SarvamUnavailable, ValueError):
        time.sleep(wait)
        return _checked(sarvam.ask(messages, _schema(wanted), 60), wanted)


def translate(sarvam, language: str, english: dict[str, str], existing: dict[str, str],
              redo: set[str] = frozenset(), wait: float = RETRY_SECONDS) -> dict[str, str]:
    """The full set of strings, keeping existing ones unless they are named in redo."""
    wanted = [key for key in english if key in redo or key not in existing]
    made = {}
    for start in range(0, len(wanted), BATCH):
        part = {key: english[key] for key in wanted[start:start + BATCH]}
        made = {**made, **_batch(sarvam, language, part, wait)}
    return {key: made.get(key) or existing[key] for key in english}


def update(sarvam, language: str, english: dict[str, str], path: Path,
           redo: set[str] = frozenset(), wait: float = RETRY_SECONDS) -> None:
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    result = translate(sarvam, language, english, existing, redo, wait)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--redo", default="", help="comma-separated keys to translate again")
    parser.add_argument("--only", default="", help="comma-separated language codes")
    args = parser.parse_args()
    english = strings(SOURCE)
    redo, only = ({part for part in value.split(",") if part} for value in (args.redo, args.only))
    if redo - english.keys() or only - (LANGUAGES.keys() - {SOURCE}):
        parser.error("unknown key or language")
    codes = [code for code in LANGUAGES if code != SOURCE and (not only or code in only)]
    sarvam = connect()

    def run(code: str) -> str:
        try:
            update(sarvam, code, english, FOLDER / f"{code}.json", redo)
            return f"{code}: ok"
        except (SarvamUnavailable, ValueError) as error:
            return f"{code}: failed, file left as it was ({error})"

    with ThreadPoolExecutor(AT_ONCE) as pool:
        for outcome in pool.map(run, codes):
            print(outcome)


if __name__ == "__main__":
    main()
