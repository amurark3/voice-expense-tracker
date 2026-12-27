"""Localize figures without changing a person's own spelling or numbers in a name."""
from app.wording import grouped_money


def figure(words, value):
    zero = words["habits_zero"]
    return str(value).translate(str.maketrans("0123456789", "".join(chr(ord(zero)+i) for i in range(10))))


def cash(words, paise):
    return figure(words, grouped_money(paise))


def missing_text(words, missing, count):
    if not count:
        return words["hpage_detail"]
    lines = []
    for key, single in (("days", "day"), ("expenses", "expense")):
        n = missing[key]
        if n:
            lines.append(words["habits_one_"+single] if n == 1 else words["hpage_"+key].format(n=figure(words, n)))
    return " ".join(lines)


def headline(f, name, count, words):
    if f.rising:
        return words["habits_rise"].format(name=name, start=cash(words, f.weeks[0]), end=cash(words, f.weeks[-1]))
    if f.kind == "day":
        day, other = f.usual
        if not other:
            return words["hpage_costly"].format(day=name)
        return words["habits_multiple"].format(name=name, times=figure(words, (day+other//2)//other))
    if f.kind in ("often", "small"):
        return words["habits_frequency"].format(name=name, count=figure(words, count))
    return name


def sentences(language, first, *rest):
    """A heading said as a sentence, with the full stop of the language."""
    stop = "। " if language in ("hi-IN", "bn-IN", "pa-IN", "od-IN") else ". "
    return stop.join((first, *rest))
