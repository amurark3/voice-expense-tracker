"""Finds the transactions in a table: which column is which, and which lines are not transactions."""
import re

from app.money_statement import bill_info, metadata
from app.statement_dates import serial
from app.statement_rows import LIMIT, Problem, _day, _money

MAX_LINES, MAX_COLUMNS = 5000, 128
TEXT = 8 * 1024 * 1024  # a small workbook can repeat one long text in every cell
# In each list, the name that says most comes first.
HEADINGS = {
    "date": "transactiondate|txndate|trandate|transdate|dateoftransaction|transactiondatetime|transactiondateandtime|"
            "txndatetime|dateandtime|datetime|date|transactiondt|txndt|trandt|postingdate|postdate|valuedate|valuedt",
    "item": "narration|transactionremarks|transactiondetails|transactiondetail|description|transactiondescription|"
            "particulars|transactionparticulars|paidto|paidtoname|merchantname|merchant|merchantdetails|payee|"
            "payeeoriginalname|recipient|paidtofrom|details|remarks|name|title|paidby|transaction",
    "debit": "dr|debit|debitamount|withdrawal|withdrawals|withdrawalamount|withdrawalamt|debitamt|moneyout|paidout|"
             "withdrawaldr|debitdr|withdrawalamountdr|withdrawaldramount|dramount|dramt|debits",
    "credit": "cr|credit|creditamount|deposit|deposits|depositamount|depositamt|creditamt|moneyin|paidin|depositcr|"
              "creditcr|depositamountcr|depositcramount|cramount|cramt|credits",
    "amount": "transactionamount|txnamount|amount|amountrs|amountdrcr|amountinrdrcr|amountcrdr|withdrawaldrdepositcr|withdrawaldeposit|amt|value",
    "kind": "drcr|crdr|debitcredit|creditdebit|drcrflag|drc|debitcreditindicator|drcrindicator|transactiontype|txntype|type",
    "status": "status|transactionstatus|txnstatus",
    "balance": "balance|closingbalance|runningbalance|availablebalance|balanceaftertransaction|bal|closingbal|balanceamount|"
               "accountbalance|balancedrcr|balancecrdr",
    "ref": "transactionid|upitransactionid|utr|utrno|upirefno|upireferenceno|bankreferenceid|referenceno|referencenumber|"
           "refno|refnochequeno|chequerefno|chqrefno|chqrefnumber|chequenoreferenceno|chequeno|chqno|chequenumber|txnid|txnno",
}
RANKS = {name: {key: n for n, key in enumerate(keys.split("|"))} for name, keys in HEADINGS.items()}
SIDES = HEADINGS["kind"].split("|")[:8]  # columns that say Dr or Cr
# Lines about the account, not payments. Whole cells only, because a shop may be called Total or Balance.
TOTAL = re.compile(r"\W*(?:(?:grand|sub|page|transaction|closing|statement)\W*)?totals?[\W\d]*", re.I)
SUMMARY = re.compile(
    r"\W*(?:(?:your |to |by )?(?:op(?:ening)?|cl(?:osing)?|available|current|previous)\.? bal(?:ance)?"
    r"(?:\W*(?:(?:as )?(?:on|of)\b.*|b/?f|c/?f|brought forward|carried forward))?|"
    r"(?:bal(?:ance)? )?(?:b/?f|c/?f|brought forward|carried forward)|bal(?:ance)? as (?:on|of)\b.*|statement summary|"
    r"(?:dr|cr|debit|credit) count|total (?:debits?|credits?|withdrawals?|deposits?|dr|cr|amount)(?: (?:amount|count))?)"
    r"[\W\d]*", re.I)
FOOT = re.compile(r"\W*(?:page(?: no\.?)?\W*\d+(?:\W*of\W*\d+)?|this is an? (?:computer|system|auto\w*)\W+generated\b.*)\W*", re.I)
HOLDER = re.compile(r"\W*(?:account |customer |a/?c )?(?:holder(?:'?s)?(?: name)?|name)\s*(?:[:-]+\s*(.*))?", re.I)

TITLED = re.compile(r"(?:mr|mrs|ms|miss|shri|smt)\b\.?(?: [a-z.]+){2,5}", re.I)


def _key(field):
    key = re.sub("[^a-z]", "", field.lower())
    return key if key in ("particulars", "transactionparticulars") else re.sub("(inr|rs|rupees)$", "", key)


def _side(keys, columns):
    """Some banks print Dr or Cr twice, after the amount and again after the balance."""
    places = [i for i, key in enumerate(keys) if key in SIDES]
    balance = columns.get("balance", -2)
    own = [i for i in places if i != balance + 1]
    if own:
        return own[0]
    return places[0] if places and not columns.keys() & {"debit", "credit"} else None


def _columns(fields):
    columns, found = {}, {}
    keys = [_key(field) for field in fields]
    for i, key in enumerate(keys):
        for name, ranks in RANKS.items():
            if key in ranks and (name not in found or ranks[key] < found[name]):
                columns[name], found[name] = i, ranks[key]
        if key == "paidto":
            columns["out"] = i
    if columns.get("kind") is not None and keys[columns["kind"]] in SIDES:
        side = _side(keys, columns)
        columns = {k: v for k, v in columns.items() if k != "kind"} | ({} if side is None else {"kind": side})
    return columns if {"date", "item"} <= columns.keys() and columns.keys() & {"amount", "debit", "credit"} else {}


def _cell(value):
    # ="0123" is how a file tells Excel to leave a number alone.
    held = re.fullmatch(r'\s*="?(.*?)"?\s*', value, re.S)
    return " ".join((held[1] if held else value).split())


def _holder(fields):
    """Whose account it is, only to see which payments went to their own name."""
    if TITLED.fullmatch(fields[0]):
        return fields[0]
    for i, field in enumerate(fields[:4]):
        match = HOLDER.fullmatch(field)
        if match:
            return match[1] or next((f.strip(" :-") for f in fields[i+1:] if f.strip(" :-")), "")
    return ""


def _about_account(text, dated=False):
    return len(text) <= 80 and bool(SUMMARY.fullmatch(text) or not dated and TOTAL.fullmatch(text))


def _is_payment(raw):
    """False for totals, balances, lines of stars and the small print below the table."""
    day = _day(raw["date"])
    if _about_account(raw["date"]) or _about_account(raw["item"], bool(day)):
        return False
    paid = [raw[k] for k in ("amount", "debit", "credit") if raw.get(k, "").strip("*-_=. ")]
    if day or re.fullmatch(r"\d{1,4}[-/. ]+\w+[-/. ]+\d{2,4}\b.{0,20}", raw["date"]):
        return bool(paid or raw["item"])  # An amount that is missing has to be looked up.
    if not paid:
        return False
    if not raw["date"]:
        return bool(raw["item"])
    # A date that cannot be is shown for checking. A sentence or a number is no date.
    return bool(re.search(r"\d", raw["date"])) and _money(raw["date"])[0] is None and len(raw["date"]) <= 40


def _continues(raw, fields, last):
    """The rest of a long narration, on a line of its own."""
    return bool(last and raw["item"]) and [f for f in fields if f] == [raw["item"]] and not _about_account(raw["item"]) \
        and not FOOT.fullmatch(raw["item"])


def _raw(fields, columns, width):
    raw = {k: fields[i] if i < len(fields) else "" for k, i in columns.items()}
    if any(len(v) > 2048 for v in raw.values()):
        raise Problem("format")
    # Files often leave out or add empty cells at the end, but a full one means that the columns have moved.
    if any(fields[width:]) or len(fields) <= max((columns[k] for k in columns if k in ("amount", "debit")), default=0):
        return {**raw, "check": True}
    return raw


def read_grid(rows):
    info, holder, columns, width, result = {}, "", {}, 0, []
    joined, text = False, 0
    for cells in rows:
        text += sum(map(len, cells))
        if text > TEXT:
            raise Problem("limit")
        if any(cell.strip() for cell in cells[MAX_COLUMNS:]):
            raise Problem("format")
        fields = [_cell(cell) for cell in cells[:MAX_COLUMNS]]
        if not any(fields) or metadata(fields, info):
            continue
        if not columns or not any(c.isdigit() for c in "".join(fields)):
            if header := _columns(fields):
                columns, width, joined = header, len(fields), False
                continue
        if not columns:
            holder = holder or _holder(fields)
            continue
        raw = serial(_raw(fields, columns, width))
        if _is_payment(raw):
            if len(result) == LIMIT:
                raise Problem("limit")
            result, joined = [*result, raw], True
        elif joined and _continues(raw, fields, result):
            result[-1] = {**result[-1], "item": (result[-1]["item"] + " " + raw["item"])[:2048]}
        else:
            joined = False
    if result:
        bill = bill_info(info)
        result[0] = {**result[0], **({"bill": bill} if bill else {}), **({"holder": holder[:128]} if holder else {})}
    return result
