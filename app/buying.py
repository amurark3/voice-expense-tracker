"""Can I buy this: worked out from the goal, this month's income and what they usually spend. It writes nothing."""
from app.goal_talk import buying, usual_since
from app.i18n import strings
from app.money_month import this_month
from app.pot_sums import first
from app.rules import paise_of


def purchase_check(store, list_id: int, language: str, today, amount: float, thing: str | None) -> dict:
    price = paise_of(amount)
    entries = store.entries_between(list_id, usual_since(today), today)
    effect, text = buying(price, thing, entries, strings(language), today, first(store.pots(list_id, today)),
                          this_month(store, list_id, today))
    return {"goal": effect, "price": price / 100, "text": text}
