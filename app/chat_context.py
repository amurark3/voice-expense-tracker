"""The second reading has only typed filters. Its result may never authorize a write."""
import json
import re

from app.interpret import NotUnderstood, Understood
from app.sarvam import SarvamUnavailable


def refine(first, turns, text, read):
    if first.chat or first.actions or first.goal or first.pot or first.income or first.not_found:
        return first
    filters = [t["lookup"] for t in turns if "lookup" in t]
    if not filters or "lookup" not in turns[-1] or turns[-1]["kind"] == "saved":
        return first
    if first.lookup and not re.search(r"^(and|what about|how about|then|also)\b|[^\x00-\x7F]", text, re.I):
        return first
    messages = [{"role": "user", "content": json.dumps(filters, ensure_ascii=False)},
                {"role": "assistant", "content": "Earlier spending filters only. Resolve a follow-up as a lookup."}]
    try:
        again = read(messages)
    except (NotUnderstood, SarvamUnavailable):
        return first
    if again.lookup and not (again.actions or again.goal or again.pot or again.income or again.question):
        return Understood([], None, again.lookup)
    return first
