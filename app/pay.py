"""The mark of one payment, for books that got it from a bank message in an earlier version."""
import re
from hashlib import sha256


def payment_source(record, row):
    """Match a labelled reference or the UPI number in the narration even with a closing balance."""
    if row["flow"] not in ("expense", "purchase"):
        return None
    ref = record.get("ref", "").strip().upper()
    embedded = re.search(r"\bUPI[/-](?:(?:DR|P2[AM])[/-])?(\d{12})\b", record.get("item", ""), re.I)
    if embedded:
        ref = embedded[1]
    if not re.fullmatch("[A-Z0-9]{6,35}", ref) or not ref.strip("0"):
        return None
    value = f"{row['amount']}|{row['date']}|{ref}"
    return "pay:" + sha256(value.encode()).hexdigest()[:60]
