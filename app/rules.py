"""What counts as a valid expense. The model proposes; this decides."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from app.wording import plain

INDIA = ZoneInfo("Asia/Kolkata")
MAX_RUPEES = 1_000_000
MAX_ITEM = 60
MAX_CATEGORY = 30
OTHER = "other"

# key -> what belongs there (used in the model's instructions)
CATEGORIES = {
    "chai_snacks": "chai, coffee, samosa, vada pav, pani puri, biscuits, paan",
    "eating_out": "restaurant, dhaba, tiffin, thali, Swiggy or Zomato food",
    "groceries": "kirana, ration, atta, dal, rice, oil, masala, Blinkit or DMart",
    "vegetables_fruit": "sabzi, fruit, flowers from the mandi or thela",
    "milk_dairy": "doodh, dahi, paneer, ghee, eggs",
    "local_travel": "auto, rickshaw, bus, metro, local train, Ola, Uber, Rapido, parking, FASTag",
    "fuel": "petrol, diesel, CNG, EV charging",
    "trips": "train or flight tickets, hotel, holiday, yatra",
    "recharge_internet": "mobile recharge, broadband, DTH",
    "bijli_gas_water": "electricity bill, LPG cylinder, piped gas, water tanker",
    "rent_society": "rent, society maintenance, repairs, plumber, electrician",
    "house_help": "maid, cook, driver, dhobi, watchman, car wash",
    "school_tuition": "school fees, tuition, coaching, books, stationery, uniform",
    "health": "doctor, medicine, tests, hospital, gym, health insurance",
    "clothes_shopping": "clothes, shoes, tailor, jewellery to wear, Myntra",
    "home_items": "utensils, furniture, appliances, phone, electronics",
    "puja_festivals": "puja samagri, temple, daan, Diwali, Holi, Eid, Christmas",
    "gifts_shaadi": "shagun, wedding expenses, birthday gifts",
    "family_support": "money sent home, parents, pocket money",
    "emi_loans": "EMI, loan, credit card bill, money lent or repaid",
    "savings_gold": "SIP, FD, RD, PPF, LIC, chit fund, gold bought to save",
    "personal_care": "salon, barber, parlour, cosmetics",
    "entertainment": "movie, OTT, cricket match, games, outing",
    OTHER: "alcohol, cigarettes, tobacco, and anything that fits nothing above",
}


class InvalidAction(ValueError):
    """The model or a form proposed something that must not be saved."""


@dataclass(frozen=True)
class Action:
    type: str
    entry_id: int | None
    item: str | None
    amount_paise: int | None
    category: str | None
    day: date | None
    by_user: bool = False
    said: str = ""  # what the model says the person called the thing to change or delete


def today_india() -> date:
    return datetime.now(INDIA).date()


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def paise_of(value) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise InvalidAction("amount")
    try:
        rupees = Decimal(str(value))
    except InvalidOperation as error:
        raise InvalidAction("amount") from error
    if not rupees.is_finite() or not 0 < rupees <= MAX_RUPEES:
        raise InvalidAction("amount")
    paise = int((rupees * 100).to_integral_value())
    if paise < 1:
        raise InvalidAction("amount")
    return paise


def _day(value, today: date) -> date | None:
    if value is None:
        return None
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise InvalidAction("date") from error
    if day > today:
        raise InvalidAction("future date")
    return day


def _text(value) -> str:
    if value is not None and not isinstance(value, str):
        raise InvalidAction("text")
    return " ".join((value or "").replace("\0", " ").split())


def own_category(name: str, customs: list[str], shown: dict[str, str] | None = None) -> str | None:
    """The category the person made up that has this name, as it is stored or as the page shows it.

    shown: stored name -> name on the page. When both fit, the stored name wins."""
    wanted, forms = plain(name.strip()), shown or {}
    stored = next((c for c in customs if plain(c) == wanted), None)
    return stored or next((c for c in customs if c in forms and plain(forms[c]) == wanted), None)


def _category(value, named: bool, customs: list[str], shown: dict[str, str] | None) -> str | None:
    name = _text(value)
    if not name:
        return None
    key = name.casefold().replace(" ", "_")
    if key in CATEGORIES:
        return key
    short = name[:MAX_CATEGORY].strip()
    known = own_category(name, customs, shown) or own_category(short, customs)
    if known:
        return known
    return short if named else None


def _one(raw: dict, allowed: set[int], customs: list[str], today: date,
         shown: dict[str, str] | None) -> Action:
    if not isinstance(raw, dict):
        raise InvalidAction("action")
    kind = raw.get("type")
    if kind not in ("add", "change", "delete"):
        raise InvalidAction("type")
    entry_id = None
    if kind != "add":
        entry_id = raw.get("entry_id")
        if type(entry_id) is not int or entry_id not in allowed:
            raise InvalidAction("unknown entry")
    said = _text(raw.get("said_item"))
    if kind == "delete":
        return Action("delete", entry_id, None, None, None, None, said=said)

    named = raw.get("user_named_category") is True
    item = _text(raw.get("item"))[:MAX_ITEM] or None
    amount = paise_of(raw.get("amount"))
    category = _category(raw.get("category"), named, customs, shown)
    day = _day(raw.get("date"), today)
    by_user = named and category is not None

    if kind == "add":
        if item is None or amount is None:
            raise InvalidAction("incomplete")
        return Action("add", None, item, amount, category or OTHER, day or today, by_user)
    if (item, amount, category, day) == (None, None, None, None):
        raise InvalidAction("nothing to change")
    return Action("change", entry_id, item, amount, category, day, by_user, said)


def validate(raw: list[dict], allowed_ids: set[int], customs: list[str], today: date,
             shown: dict[str, str] | None = None) -> list[Action]:
    """shown: how the page shows the person's own categories, so that they are found by that name too."""
    if not isinstance(raw, list):
        raise InvalidAction("actions")
    return [_one(action, allowed_ids, customs, today, shown) for action in raw]
