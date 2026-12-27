"""Whom a payment went to, from the line a bank prints. Never a number, a payment address or a reference."""
import re
import unicodedata

from app.rules import MAX_ITEM
from app.statement_shops import BUSINESS, COMPANIES, NOISE, ONLINE, SHOPS

ACRONYMS = frozenset("irctc kfc emi hdfc icici sbi lic bsnl pvr hpcl bpcl iocl sms atm amc sip rd fd".split())
# How the money went, which says nothing about whom it went to.
_CHANNEL = re.compile(r"x+|upi|dr|cr|pos|imps|neft|rtgs|p2[amp]|p2pm|ref|utr|txn|transfer|vpa|inr|purchase|payment|to|by|from|"
                      r"ach|nach|ecs|d|bil|onl|ib|inb|billpay|ecom|dc|si|chq|atw|mandate|autopay|achdr|achcr|nachdr|nachcr", re.I)
# Only at the very start of a line, because a shop may be called MB Stores.
_START = re.compile(r"\W*(?:(?:wdl tfr|dep tfr|to transfer|by transfer|by debit card|debit card|debit|othpg|othpos|mmt|inf|inft|"
                    r"infx?|vps|vsi|ips|pcd|pci|mb|mob|tpt|upiar|upiab|upi mandate|upi autopay|ecom pur|pur|prcr|bbps|bpay|"
                    r"rtp|nfs|chq paid|micr cts|sent|recd|me dc si|(?:neft|imps|upi)[ _](?:in|out))\b\W*)+", re.I)
_REMARK = re.compile(
    r"payment (?:from|fr|for|on|via|using)\b.*|paid (?:via|using|through|for)\b.*|sent (?:from|using|via)\b.*|"
    r"pay(?: to\b.*| via\b.*| for\b.*| bill| request)?|no remarks?|upi(?: (?:intent|payment|transaction|mandate|collect))?|na|nil|"
    r"null|none|collect(?: request)?|mandate ?(?:request|execute|execution)?|monthly autopay|autopay|oid|qr|in app|"
    r"request from\b.*|yes bank ptybl?|(?:deb|cred)it|wdl|tfr|rent payment|purchase|mob|mb", re.I)
_BANK_CODE = re.compile(r"yesb|utib|icic|sbin|hdfc|punb|barb|cnrb|ubin|kkbk|idfb|indb|airp|pytm|jiop|ioba|idib|bkid|cbin|mahb|"
                        r"fdrl|ucba|psib|ratn|aubl|dbss|citi|scbl|hsbc|nspb|kvbl|sibl|dlxb|jaka|bdbl|esfb|usfb|ujvn", re.I)
_BANK = re.compile(r"(?:(?:yes|hdfc|icici|axis|kotak(?: mahindra)?|idfc(?: first)?|indusind|canara|union|federal|rbl|bandhan|"
                   r"indian|paytm payments?|airtel payments?|punjab national|central|uco|au small finance|city union|karur vysya|"
                   r"south indian|jio payments?|fino payments?|india post payments?) ban?k?|state bank(?: of ?i?n?d?i?a?)?|bank of \w+|"
                   r"hdfcbank|icicibank|axisbank|yesbank)(?: (?:of india|ltd|limited|li?m?))*", re.I)
_CASH = re.compile(r"\W*(?:atw|nwd|eaw|atl|nfs\W+cash|cwdr|(?:cash|csh) w(?:dl?|dr|ithdrawal))\b", re.I)
_BANK_ITSELF = (
    (re.compile(r"\bint(?:erest)?\.?\s*(?:pd|paid|cr(?:edit)?|credited)\b|\bcredit interest\b", re.I), "Interest"),
    (re.compile(r"\batm\s*card\W*(?:amc|annual)|\bdebit card (?:annual|amc)|\bdcardfee\b", re.I), "Debit Card Fee"),
    (re.compile(r"\bsms (?:alert )?(?:charges?|chgs?|chrgs?)\b", re.I), "SMS Charges"),
    (re.compile(r"\bconsolidated charges\b|\b(?:bank|service|min(?:imum)? bal(?:ance)?) (?:charges?|chgs?|chrgs?)\b|"
                r"\bnon maint\w*", re.I), "Bank Charges"))
AFTER = re.compile(r"(?<=\S)\s*\b(?:upi transaction id|upi ref|transaction id|txn id|order id|utr|paid by|debited from|"
                    r"credited to)\b.*", re.I | re.S)


def _shown(word):
    if word.casefold() in ACRONYMS:
        return word.upper()
    return word.capitalize() if word.isupper() or word.islower() else word


def _name(part):
    words = []
    for word in part.split():
        if re.search(r"[\d@]", word) or _CHANNEL.fullmatch(word):
            continue
        clean = "".join(c for c in word if unicodedata.category(c)[0] in "LM")
        if clean and len(clean) <= 30:
            words.append(_shown(clean))
    name = " ".join(words[:5])[:MAX_ITEM].strip()
    if len(name) < 2 or _BANK_CODE.fullmatch(name):
        return ""
    return _brand(name)


def _brand(name):
    """One name for one shop, or its payments never add up to a habit."""
    low = name.casefold()
    for company, shop in COMPANIES.items():
        if low.startswith(company):
            return shop
    first, *rest = name.split() or [""]
    if first.casefold() == "swiggylimited":
        return "Swiggy"
    if first.casefold() in ONLINE:
        while rest and rest[-1].casefold() in NOISE:
            rest.pop()
        return " ".join([_shown(first), *rest])
    return name


def _of_the_shop(rest, shop):
    """ola.money@ybl is Ola, but ola.kumar@ybl and jio9876543210@ybl are people."""
    if re.search(r"\d{8}", rest):
        return False
    return len(shop) >= 6 or set(re.findall("[a-z]+", rest.casefold())) <= BUSINESS


def _known_shop(text):
    """A shop's name in a payment address. Only a known one, because others may name a person."""
    for address in re.findall(r"([^/|:;\s@]+)@", text):
        for local in (address, address.rpartition("-")[2]):
            letters = re.match("[a-z]*", local, re.I)[0].casefold()
            shop = letters if letters in SHOPS else next(
                (s for s in SHOPS if len(s) >= 6 and letters.startswith(s)), None)
            if shop and _of_the_shop(local[len(shop):], shop):
                return _shown(shop)
    return ""


def _transfer(text):
    """Two banks print the person's remark before the name."""
    match = (re.match(r"\W*(?:MMT/)?IMPS/\d+/[^/]*/([^/]+)/[^/]*$", text, re.I)
             or re.match(r"\W*\d+\W*TPT-[^-]*-([^-]+)$", text, re.I))
    return _name(match[1]) if match else ""


def merchant(text):
    text = unicodedata.normalize("NFKC", text[:512])
    if _CASH.match(text):
        return "ATM"
    for pattern, name in _BANK_ITSELF:
        if pattern.search(text):
            return name
    if name := _transfer(text):
        return name
    shop = _known_shop(text)
    sent = re.search(r"\b(?:upi|imps|neft|rtgs)", text, re.I)
    text = _START.sub("", AFTER.sub("", text), count=1) if _START.match(text) else AFTER.sub("", text)
    text = re.sub(r"[^/|:;\s]*@[^/|:;\s]*", " ", re.sub(r"\ba/c\b(?: no\b)?", " ", text, flags=re.I).replace("-", "/"))
    text = re.sub(r"\b(?:to transfer|by transfer|paid to|(?:money )?sent to|(?:money )?received from|payment to|me dc si)\b", "", text,
                  flags=re.I)
    parts = [" ".join(part.split()) for part in re.split(r"[/|:;*#<>]", text)]
    alone = len(parts) == 1 and " " not in parts[0]
    names = [name for name in map(_name, (p for p in parts if alone or not _REMARK.fullmatch(p))) if name]
    if sent:  # The other side's bank is not the one who was paid.
        names = [name for name in names if not _BANK.fullmatch(name)]
    if shop and not (names and names[0].casefold().startswith(shop.casefold())):
        return shop
    return names[0] if names else ""
