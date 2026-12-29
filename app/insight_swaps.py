"""Up to three small swaps from the rules and the insights. No purchase is counted in two of them."""
from app.habits import name_of
from app.i18n import strings
from app.insight_text import _begun, swap, swap_label
from app.wording import untagged

MOST = 3


def _label(f, words) -> str:
    name = untagged(name_of(f, words))
    if f.kind == "often":
        return swap_label(len(f.rows)//2, name, words)
    return words["insight_swap_"+f.kind].format(name=name)


def swaps(insights, findings, language: str) -> list[dict]:
    words = strings(language)
    # An insight says more than a rule, so the insights go first, and in each group the largest.
    choices = [(1, i.saves, i.id, swap(i, language), i.claims) for i in insights]
    choices += [(0, f.saves, f.id, _begun(_label(f, words), language), [*f.rows, *(f.evidence or ())]) for f in findings if f.saves]
    chosen, used = [], set()
    for _, saves, number, label, rows in sorted(choices, key=lambda choice: choice[:2], reverse=True):
        ids = {e.id for e in rows}
        if len(chosen) < MOST and not ids & used:
            chosen.append(dict(id=number, label=label, saves=saves/100))
            used |= ids
    return chosen
