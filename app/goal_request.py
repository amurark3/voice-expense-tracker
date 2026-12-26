"""What someone wants of their savings goal, as the model understood it and code checked it."""
import re
from collections.abc import Callable
from dataclasses import dataclass, replace

from app.checks import near
from app.goal_parts import expenses, parts, separate
from app.goal_signs import may_wish, names_a_goal, never_mind, wishes
from app.goal_words import (
    ABOUT_GOAL, COUNT_ONLY, NOT_PLANNED, ONLY_PLANNED, PAID, PAID_FOR, PLANNED, PUT_AWAY, SAID, SAID_IN_ANSWER, SAYS)
from app.names import closeness, find_name
from app.plain_words import clauses
from app.rules import CATEGORIES, Action, MAX_ITEM, InvalidAction, own_category, paise_of
from app.speech import NOT_WORDS, NUMBER, Speech, exact, in_order, spoken_numbers, tokens
from app.wording import money, plain

KINDS = ("set", "remove", "status", "afford")
Decide = Callable[[dict, dict[str, str]], dict[str, float]]
# A number and nothing else, with or without the word for rupees in any of its forms.
_ONLY_NUMBERS = re.compile(rf"(?:{NUMBER.pattern}(?(rupees)[^\s\d]*)[\s.,!।]*)+")


@dataclass(frozen=True)
class GoalRequest:
    kind: str
    saving: int | None = None  # paise, like the other amounts
    money: int | None = None
    price: int | None = None
    item: str | None = None
    category: str | None = None


# What each kind cannot do without, in the order in which it is asked for.
NEEDS = {"set": ("saving", "money"), "afford": ("price",)}


def _category(value, customs: list[str], shown: dict[str, str]) -> str | None:
    """One of the app's, or one the person made up, by its stored name or by the one on the page."""
    name = value if isinstance(value, str) else ""
    return name if name in CATEGORIES else own_category(name, customs, shown)


def read_goal(raw, customs: list[str], shown: dict[str, str]) -> GoalRequest | None:
    if raw is None:
        return None
    if not isinstance(raw, dict) or raw.get("kind") not in KINDS:
        raise InvalidAction("goal")
    kind = raw["kind"]
    amounts = {name: paise_of(raw.get(name)) for name in NEEDS.get(kind, ()) if raw.get(name)}
    item = " ".join(str(raw.get("item") or "").split())[:MAX_ITEM] or None
    category = _category(raw.get("category"), customs, shown)
    return GoalRequest(kind, **amounts, **({"item": item, "category": category} if kind == "afford" else {}))


def amounts_of(goal: GoalRequest | None) -> frozenset[int]:
    return frozenset({goal.saving, goal.money, goal.price} - {None}) if goal else frozenset()


def without_wishes(actions: list[Action], goal: GoalRequest | None, text: str) -> list[Action]:
    """The actions less any purchase that is only the goal, or the thing they ask about, told a second time."""
    if goal is None:
        return actions
    return [a for a in actions if a.type != "add" or not (
        a.amount_paise in amounts_of(goal) and not separate(a, text) or goal.item and closeness(goal.item, a.item))]


def is_called_off(text: str, waiting: GoalRequest | None, goal: GoalRequest | None) -> bool:
    """Whether the answer to our question about a goal is that they do not want one now."""
    return waiting is not None and (never_mind(text) or bool(goal) and goal.kind == "remove" and not names_a_goal(text))


def joined(before: GoalRequest | None, now: GoalRequest) -> GoalRequest:
    """The request together with what was said before our question."""
    if before is None or before.kind != now.kind:
        return now
    kept = {name: getattr(before, name) for name in ("saving", "money", "price", "item", "category")
            if getattr(now, name) is None}
    return replace(now, **kept)


def retold(goal: GoalRequest) -> str:
    """The request alone, for a conversation that goes on after the expenses beside it were saved."""
    if goal.kind == "afford":
        return f"Can I afford this: {goal.item}?" if goal.item else "Can I afford something?"
    amounts = (f"I want to save {money(goal.saving)} rupees" if goal.saving else "I want to save money",
               f"I have {money(goal.money)} rupees" if goal.money else "")
    return ", ".join(filter(None, amounts))


def answered(text: str, waiting: GoalRequest | None) -> GoalRequest | None:
    """The reply to our question for an amount when it is only that amount, so that no model is needed."""
    if waiting is None or not _ONLY_NUMBERS.fullmatch(plain(text).strip()):
        return None
    numbers = spoken_numbers([text])
    missing = next((name for name in NEEDS[waiting.kind] if getattr(waiting, name) is None), None)
    if len(numbers) != 1 or missing is None:
        return None
    try:
        return replace(waiting, **{missing: paise_of(max(numbers[0].values))})
    except InvalidAction:
        return None


def beside(speech: Speech, goal: GoalRequest | None, editing: bool = False) -> Speech:
    """The speech for someone who looks at the expenses only: the amounts of the goal are not theirs to explain."""
    if not goal and not (editing and wishes(speech.text)):
        return speech
    scoped = tuple(expenses(speech.texts))
    return replace(speech, expense_texts=scoped, elsewhere=speech.elsewhere | amounts_of(goal))


def _sees(speech: Speech) -> dict:
    return {**({"earlier": speech.talk} if speech.talk else {}), "message": speech.text}


def _tells_of_a_payment(decide: Decide, goal: GoalRequest, speech: Speech) -> bool:
    """Whether a goal was heard in an expense, such as gold or a gullak that they bought."""
    if goal.kind == "set":
        return decide(_sees(speech), PLANNED).get("planned", 1) <= NOT_PLANNED
    # Nothing was paid where no amount was said, and "can I" says itself that nothing was.
    if not spoken_numbers([speech.text]) or goal.kind == "afford" and may_wish(speech.text):
        return False
    return decide(_sees(speech), PAID).get("paid", 0) > PAID_FOR


def _told_in(speech: Speech, adds: list[Action]) -> str:
    """The words the purchases come from: the message alone when it names them, or else the conversation."""
    return speech.text if all(find_name(a.item or "", speech.text) for a in adds) else speech.whole


def _only_wished(decide: Decide, result, speech: Speech, adds: list[Action]) -> bool:
    """Whether these purchases may be something they only want or ask about."""
    told = _told_in(speech, adds)
    if result.goal:
        sure = (all(separate(a, speech.text) for a in adds)
                or result.goal.kind in ("status", "remove") and not may_wish(told))
    else:
        sure = not may_wish(told) and not (result.lookup is None and "?" in speech.text)
    if sure:
        return False
    purchases = [{"item": a.item, "rupees": a.amount_paise / 100} for a in adds]
    paid = decide({**_sees(speech), "purchases": purchases}, PAID).get("paid")
    if paid is None:
        # An ordinary expense must not depend on the check, but a plain wish is never saved.
        if result.goal or wishes(told) or any(a.amount_paise in speech.elsewhere for a in adds):
            return True
        # A modal in a separate aside need not hold up "chai 40". A longer question can be a wish.
        return ("?" in speech.text and len(in_order(speech.text)) > 2
                or any(may_wish(part) and spoken_numbers([part]) for part in clauses(told)))
    return paid <= PAID_FOR


def goal_doubt(decide: Decide, result, speech: Speech) -> str:
    """What the model should look at again when it may have taken a wish for an expense, or the other way round."""
    # A price they just confirmed belongs to something that was found to be bought before we asked.
    adds = [a for a in result.actions if a.type == "add" and a.amount_paise not in speech.confirmed]
    if adds:
        return ONLY_PLANNED if _only_wished(decide, result, speech, adds) else ""
    if result.goal:
        return PUT_AWAY if not result.actions and _tells_of_a_payment(decide, result.goal, speech) else ""
    if result.not_found:
        # "Remove the gullak" may be about the goal, which is in no list of expenses.
        return ABOUT_GOAL if names_a_goal(speech.text) else ""
    asks = result.off_topic or result.question and not speech.talk
    return ABOUT_GOAL if asks and (wishes(speech.text) or names_a_goal(speech.text)) else ""


def _was_said(paise: int, speech: Speech) -> bool:
    numbers = spoken_numbers(speech.texts)
    return paise in exact(numbers) or any(near(number, paise) for number in numbers)


def _was_asked_for(name: str, goal: GoalRequest, waiting: GoalRequest | None) -> bool:
    return waiting is not None and waiting.kind == goal.kind and getattr(waiting, name) is None


def _left_out(decide: Decide, goal: GoalRequest, text: str) -> GoalRequest:
    """One price, or one saving beside the money. A number taken back belongs to neither."""
    numbers = spoken_numbers([text])
    if goal.kind == "afford" and goal.price is None:
        name = "price"
    elif goal.kind == "set" and goal.money is not None and goal.saving is None:
        name = "saving"
        # The money may have been said in words, including a fraction such as "saadhe 3 hazaar".
        if len(numbers) > 2 or len(numbers) == 1 and near(numbers[0], goal.money):
            return goal
        numbers = [number for number in numbers if goal.money not in exact([number])]
    else:
        return goal
    if len(numbers) != 1 or tokens([text]) & (NOT_WORDS | {"nai", "kadu"}):
        return goal
    if numbers[0].unit and tokens([text]) & tokens(["saadhe sadhe sava sawa paune साढ़े सवा पौने"]):
        # The digit is only part of the amount. Ask instead of proposing the whole thousands.
        return goal
    try:
        paise = paise_of(max(numbers[0].values))
    except InvalidAction:
        return goal
    # Even a lone number may be a quantity, a date or part of a name.
    key = f"said_{name}"
    question = f"{SAYS.format(amount=money(paise))} {COUNT_ONLY[name]}"
    chance = decide({"message": text}, {key: question}).get(key, 0)
    return replace(goal, **{name: paise}) if chance >= SAID else goal


def only_said(decide: Decide, goal: GoalRequest, speech: Speech, waiting: GoalRequest | None = None,
              alone: bool = True) -> GoalRequest:
    """Without the amounts that the person did not say, so that they are asked for.

    One that answers our question is believed more easily, or a price in words could be asked about for ever."""
    given = {name: getattr(goal, name) for name in NEEDS.get(goal.kind, ()) if getattr(goal, name) is not None}
    entries, goals = parts(speech.text)
    misplaced = exact(spoken_numbers(entries)) - exact(spoken_numbers(goals)) if goals else set()
    if alone and goal.kind == "afford" and misplaced and not any(find_name(goal.item or "", t) for t in entries):
        # Even a reply that omitted the expense cannot use its price for a different item.
        if goal.price is None or goal.price in misplaced:
            return replace(goal, price=None)
    if not alone and misplaced:
        goal = replace(goal, **{name: None for name, value in given.items() if value in misplaced})
        given = {name: value for name, value in given.items() if value not in misplaced}
    unheard = {name: paise for name, paise in given.items() if not _was_said(paise, speech)}
    # Said in words, perhaps. Code reads only digits.
    questions = {f"said_{name}": f"{SAYS.format(amount=money(paise))} {COUNT_ONLY[name]}" for name, paise in unheard.items()}
    chances = decide(_sees(speech), questions)
    made_up = {name: None for name in unheard
               if chances.get(f"said_{name}", 0) < (SAID_IN_ANSWER if _was_asked_for(name, goal, waiting) else SAID)}
    checked = replace(goal, **made_up)
    # One amount cannot be both, so the money is asked for.
    if checked.money is not None and checked.money == checked.saving:
        return replace(checked, money=None)
    if not alone or made_up or waiting and waiting.kind == goal.kind and waiting.saving:
        return checked
    return _left_out(decide, checked, speech.text)
