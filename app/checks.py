"""Whether the amounts and dates in a reply are ones the person said."""
import json
import re
from collections import Counter
from datetime import date, timedelta

from app.instructions import HEARD
from app.number_words import read_all, said_in_words
from app.rules import Action
from app.speech import NOT_WORDS, NUMBER, SCALE, Speech, Spoken, exact, in_order, is_money, named, spoken_numbers, tokens
from app.wording import plain

OLD_AFTER = timedelta(days=31)
YEAR = timedelta(days=365)
# Between two prices, these too say that the first one was wrong.
OOPS = NOT_WORDS | tokens(["sorry oops wait rather matlab arre maaf galti sori मतलब अरे माफ सॉरी गलती चुकून সরি মানে ভুল দাঁড়াও சாரி "
                           "மன்னிக்கவும் సారీ క్షమించండి ಸಾರಿ ಕ್ಷಮಿಸಿ സോറി ക്ഷമിക്കണം સોરી માફ ભૂલ ਮਾਫ਼ ਸੌਰੀ ਮਤਲਬ ସରି ଭୁଲ"])
HESITATING = tokens(["hmm um uh i mean no actually it was make that"])
UNSAID_PRICE = "They did not clearly say an amount you used."


def unsaid(actions: list[Action], speech: Speech) -> set[int]:
    """Amounts this reply would write that are neither among the numbers said nor already on the entry."""
    new = {a.amount_paise for a in actions if a.type == "add" or a.amount_paise != speech.entry(a).amount_paise} - {None}
    new = new - exact(speech.numbers) - speech.confirmed
    return new - said_in_words(_money_texts(speech)) if new else new


def _money_texts(speech: Speech) -> list[str]:
    """What was said, apart from what belongs to a savings goal."""
    return speech.texts if speech.expense_texts is None else list(speech.expense_texts)


def otherwise_read(actions: list[Action], speech: Speech) -> bool:
    """Whether an amount in words was read by code, and the reply has another one in its place."""
    used = {a.amount_paise for a in actions} | {speech.entry(a).amount_paise for a in actions if a.type != "add"}
    return bool(unsaid(actions, speech) and said_in_words(_money_texts(speech)) - used)


def _taken_back(texts: list[str], used: set[int]) -> set[int]:
    """The prices that were corrected at once to one that is used: the first in "120, sorry, 150"."""
    back = set()
    for text in map(plain, texts):
        found = list(NUMBER.finditer(text))
        for first, second in zip(found, found[1:]):
            # The number takes only the start of a word such as "rupaye" with it.
            after = re.sub(r"^[^\s,.;]+", "", text[first.end():second.start()])
            between = {word for word in in_order(after) if not is_money(word)}
            if between & OOPS and between <= OOPS | HESITATING and exact(spoken_numbers([second.group()])) & used:
                back |= exact(spoken_numbers([first.group()]))
    return back


def _within_words(texts: list[str], used: set[int]) -> set[int]:
    """The digits that are a part of an amount said with words, such as the 4 in "saadhe 4 sau" or "paune 4 hazaar"."""
    parts = [(word, after) for text in texts for read in read_all(text) if read.paise in used
             for word, after in zip(read.words, [*read.words[1:], ""]) if word.isdigit()]
    return {round(float(word) * 100 * times) for word, after in parts for times in (1, SCALE.get(after, 1))}


def same_again(actions: list[Action], speech: Speech) -> bool:
    """Whether a correction would write the amount that is there already, and nothing else."""
    return any(a.type == "change" and a.amount_paise is not None and a.amount_paise == speech.entry(a).amount_paise
               and a.item is None and a.category is None and a.day is None for a in actions)


def unused(actions: list[Action], speech: Speech) -> list[Spoken]:
    targets = [speech.entry(a) for a in actions if a.type != "add"]
    names = [f"{a.item or ''} {a.category or ''}" for a in actions] + [e.item for e in targets]
    used = ({a.amount_paise for a in actions if a.amount_paise is not None}
            | {e.amount_paise for e in targets} | exact(spoken_numbers(names)) | speech.elsewhere)
    if targets and len(targets) == len(actions):
        # "Remove the one for 130, keep the one for 110": the other price tells two of a name apart.
        alike = {plain(e.item) for e in targets}
        used |= {e.amount_paise for e in speech.entries if plain(e.item) in alike}
    left = [number for number in speech.numbers if not exact([number]) & used]
    if left:
        used = _taken_back(speech.texts, used) | _within_words(speech.texts, used)
    return [number for number in left if not exact([number]) & used]


def near(number: Spoken, paise: int) -> bool:
    """Whether a fraction in words could turn this number into that amount, as "saadhe" makes 3 hazaar 3500."""
    whole = max(number.values) * 100
    return number.unit and 0.75 * whole <= paise < 2 * whole


def _unexplained(actions: list[Action], speech: Speech) -> tuple[set[int], list[Spoken]]:
    """Amounts not said and numbers not used, once those a fraction explains are paired off."""
    amounts, numbers = unsaid(actions, speech), unused(actions, speech)
    for paise in sorted(amounts):
        said = next((number for number in numbers if near(number, paise)), None)
        if said:
            amounts, numbers = amounts - {paise}, [number for number in numbers if number is not said]
    return amounts, numbers


def _old_dates(actions: list[Action], speech: Speech) -> list[date]:
    """Days long past that the person did not say, for new expenses. A day over a year ago needs its year too."""
    numbers = exact(speech.numbers)

    def unsaid(day: date) -> bool:
        old = speech.today - day
        return old > OLD_AFTER and day.day * 100 not in numbers or old >= YEAR and day.year * 100 not in numbers

    return sorted({a.day for a in actions if a.type == "add" and unsaid(a.day)})


def _amount_doubt(actions: list[Action], speech: Speech, heard: float | None) -> str:
    numbers, in_words = speech.numbers, unsaid(actions, speech)
    sure = heard is not None and heard >= HEARD
    # More expenses than prices: one was probably counted for each of several things.
    read = said_in_words(_money_texts(speech)) - exact(numbers)
    repeated = sum(a.type == "add" for a in actions) > len(numbers) + (len(in_words) if sure else 0) + len(
        speech.confirmed) + len(read)
    if not actions or not (repeated or in_words and not sure or unused(actions, speech)):
        return ""
    if heard is not None and in_words and not sure and not unused(actions, speech):
        taken = ", ".join(f"{paise / 100:g}" for paise in sorted(in_words))
        likely = ", ".join(f"{paise / 100:g}" for paise in sorted(read)) if otherwise_read(actions, speech) else ""
        return (f"You took a price said in words for {taken}, which does not seem to be what they said. Work out the number "
                "words again, one after the other, and correct the amount."
                + (f" The number words seem to say {likely}." if likely else ""))
    # A number before a unit may carry a fraction, so quoting its digits would mislead.
    digits = ", ".join(f"{max(n.values):g}" for n in numbers if not n.unit)
    quoted = f"The numbers the person said include: {digits}. " if digits else ""
    return (f"{quoted}Every price they said needs its own action, except a price they took back or corrected: "
            "that is not an expense. One price for several things together is one action. Every amount you save "
            "must be one they said, in digits or in words, never added up or copied from an entry. "
            'If they said no amount for something, reply with status "ask". '
            "A quantity, weight or date is not a price. Correct your reply, or repeat it if it is right.")


def _date_doubt(actions: list[Action], speech: Speech) -> str:
    old = ", ".join(day.isoformat() for day in _old_dates(actions, speech))
    return old and (f"You dated an expense long ago: {old}. Today is {speech.today.isoformat()}. Keep that "
                    "date only if the person said it. A date said without a year is the latest past one. "
                    "Otherwise correct it; when they mentioned no day, it is today.")


def _lookup_doubt(lookup, speech: Speech) -> str:
    if lookup and lookup.guessed:
        return (f"There is no category {json.dumps(lookup.item, ensure_ascii=False)}. If they asked about a thing, set the lookup "
                "item to it and the category to null. If they asked about all their spending, set both to null.")
    if lookup is None or lookup.category or lookup.item:
        return ""
    names = sorted({name for e in speech.entries for name in speech.names(e) if named(name, speech.text)})
    if not names:
        return ""
    return (f"The question seems to name {json.dumps(names, ensure_ascii=False)}. If it asks only about "
            "that, set the lookup item or category to match. If it asks about all spending, repeat your reply.")


def not_found_doubt(speech: Speech, names: list[str]) -> str:
    """What to check again when the model finds nothing to change, though these entries or a number were said."""
    if not names and not spoken_numbers([speech.text]):
        return ""
    listed = f"The person said {json.dumps(names, ensure_ascii=False)}, which the list has. " if names else ""
    return (f"Check before they are told that it is not there. {listed}If they mean a listed entry, act on it. If they "
            "tell of something they bought or paid for, add it with the price they settled on, also when they correct "
            "that price while telling it. A different product whose name only contains a listed name is not that entry. "
            'Otherwise repeat "not_found".')


def doubts(result, speech: Speech, heard: float | None = None) -> str:
    """What the model should check again before this is used, or nothing. heard: how sure it is that every price
    that is not in digits is the one said in words, or None when nobody knows."""
    found = (_amount_doubt(result.actions, speech, heard), _date_doubt(result.actions, speech),
             _lookup_doubt(result.lookup, speech))
    return "\n".join(filter(None, found))


def _alike(action: Action, others: list[Action], speech: Speech) -> list[Action]:
    """The others that are about the same thing."""
    def name(one: Action) -> set[str]:
        return tokens([one.item or "", *(speech.names(speech.entry(one)) if one.type != "add" else [])])

    return [other for other in others if name(action) & name(other)]


def _repriced(first: list[Action], second: list[Action], speech: Speech) -> bool:
    """Whether one price is now counted twice, or one thing with a price already said got another."""
    before = Counter(a.amount_paise for a in first if a.amount_paise is not None)
    after = Counter(a.amount_paise for a in second if a.amount_paise is not None)
    if any(after[paise] > count for paise, count in before.items()):
        return True
    return not _unexplained(first, speech)[0] and any(
        a.amount_paise in after.keys() - before.keys() and _alike(a, first, speech) for a in second)


def _redated(first: list[Action], second: list[Action], speech: Speech) -> bool:
    if _old_dates(first, speech):
        return False
    for action in second:
        same = [a for a in first if a.amount_paise == action.amount_paise] + _alike(action, first, speech)
        if same and action.day not in {a.day for a in same}:
            return True
    return bool(_old_dates(second, speech))


def refusal(first: list[Action], second: list[Action], speech: Speech) -> str:
    """Why a second look must not be saved, or nothing."""
    before, after = (sorted((a.type, a.entry_id) for a in some if a.type != "add") for some in (first, second))
    if before != after or bool(first) != bool(second):
        return "It is not clear what they want saved, changed or removed."
    amounts, numbers = _unexplained(second, speech)
    # Without any digits the amount may have been said in words, but a copy must be asked about, once.
    if not exact(speech.numbers) - speech.elsewhere:
        amounts = amounts & {e.amount_paise for e in speech.entries} if not speech.talk else set()
    if amounts:
        return UNSAID_PRICE
    if same_again(second, speech):
        return "They want an amount changed, but you gave the amount that is already written down. Ask for the new amount."
    # Only the latest message counts, or a price taken back earlier would be asked about for ever.
    latest = spoken_numbers([speech.text])
    if second and any(number.marked and number in latest for number in numbers):
        return "They said a price that no action uses."
    if _repriced(first, second, speech):
        return "It is not clear which prices count, or what each one was for."
    if _redated(first, second, speech):
        return "It is not clear which day they mean."
    return ""
