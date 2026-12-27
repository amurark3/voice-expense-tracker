"""Short read-only continuations. Never use the archive as a prompt."""
from app.interpret import NotUnderstood, Understood
from app.sarvam import SarvamUnavailable


def refine(first, recent, text, read):
    """Only the independent interpretation may propose actions, goal work or a pending question."""
    if not recent or first.actions or first.goal or first.pot or first.income or first.not_found:
        return first
    # Repeating a complete question needs no extra call.
    if first.lookup and text == recent["lookups"][-2]["content"]:
        return first
    try:
        again = read(recent["lookups"])
    except (NotUnderstood, SarvamUnavailable):
        return first
    if again.lookup and not (again.actions or again.goal or again.pot or again.income or again.question):
        return Understood([], None, again.lookup)
    return first


def context(recent, now, text, answer):
    """At most two pairs. Even repeated follow-ups cannot extend the original five minutes."""
    pair = [{"role": "user", "content": text[:500]}, {"role": "assistant", "content": answer[:500]}]
    before = recent["lookups"][-2:] if recent else []
    return {"at": recent["at"] if recent else now.isoformat(), "question": None, "lookups": before + pair}
