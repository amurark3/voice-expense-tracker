"""What a model may claim about a month of spending, and whether the entries really say so.

The model only points at entries and names a kind of pattern. Every figure is worked out here, from the whole book.
"""
from dataclasses import dataclass
from hashlib import sha256

from app.entries import Entry
from app.habit_private import private
from app.habit_sums import group, groups, label, median
from app.wording import plain, untagged

KINDS = ("together", "overlap", "instead", "time")
TELLING = ("instead", "together", "overlap", "time")  # the most useful first: another thing that does the same job
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEKEND = "weekend"
WINDOW = 28
MOST = 3
LEAST_SAVED = 5000  # paise a month: less is not worth a word
SHARED_DAYS = 3
TIMES = 4  # fewer purchases than this have no weekday of their own
_NEVER = {"house_help", "fuel"}  # a wage, and what the scooter needs
SAME_JOB = {"local_travel", "eating_out", "chai_snacks"}  # where one purchase can stand in for another

# Services that do the same job, one service a line. The first word of the line says which job.
_SERVICES = {}
for _line in plain("""
video netflix नेटफ्लिक्स नेटफ़्लिक्स নেটফ্লিক্স நெட்ஃப்ளிக்ஸ் నెట్‌ఫ్లిక్స్ નેટફ્લિક્સ ನೆಟ್‌ಫ್ಲಿಕ್ಸ್ നെറ്റ്ഫ്ലിക്സ് ਨੈੱਟਫਲਿਕਸ ନେଟଫ୍ଲିକ୍ସ
video hotstar jiohotstar disney+_hotstar disney+ हॉटस्टार হটস্টার ஹாட்ஸ்டார் హాట్‌స్టార్ હોટસ્ટાર ಹಾಟ್‌ಸ್ಟಾರ್ ഹോട്ട്സ്റ്റാർ ਹੌਟਸਟਾਰ ହଟଷ୍ଟାର
video prime_video amazon_prime amazon_prime_video
video sonyliv sony_liv
video zee5
music spotify spotify_premium स्पॉटिफाई স্পটিফাই
music youtube_music
music apple_music
music gaana gaana_plus
music jiosaavn
food swiggy_one
food zomato_gold
""").splitlines():
    if _line:
        _job, _service, *_aliases = _line.split()
        _SERVICES.update({a.replace("_", " "): (_job, _service) for a in (_service, *_aliases)})
_PAID_FOR = {"entertainment", "eating_out", "other", "subscriptions", "membership"}


class Rejected(ValueError):
    """A claim that the entries do not bear out. The message says why, and never reaches the person."""


@dataclass(frozen=True)
class Insight:
    kind: str
    names: tuple[str, str]  # the other thing and the one to have less of
    rows: tuple[Entry, ...]
    target: tuple[Entry, ...]  # every purchase that the saving comes from
    claims: tuple[Entry, ...]  # what no second suggestion may count again
    fewer: int
    saves: int  # paise a month
    counts: tuple[int, int] = (0, 0)
    prices: tuple[int, int] = (0, 0)
    when: str | None = None
    action: str | None = None

    @property
    def id(self) -> str:
        key = "|".join((*(plain(n) for n in self.names), self.when or ""))
        return self.kind + "-" + sha256(key.encode()).hexdigest()[:20]

    @property
    def days(self) -> list:
        """When it happened. For a dearer thing, the days on which the cheaper one could have done."""
        return sorted({e.day for e in (self.target if self.kind == "instead" else self.rows)})


def recent(entries, today) -> list[Entry]:
    return [e for e in entries if 0 <= (today-e.day).days < WINDOW]


def thing(e: Entry) -> str | None:
    """Which thing it is, for whatever may be spoken about. Rent, staples, health, faith and family have none."""
    return None if e.category in _NEVER else group(e, True)


def service(e: Entry) -> tuple[str, str] | None:
    """The job and the name of a paid service."""
    name = " ".join(plain(e.item).split())
    if e.category not in _PAID_FOR or private(name):
        return None
    for ending in (" subscription", " membership"):
        name = name.removesuffix(ending)
    return _SERVICES.get(name)


def _rounded(paise: int) -> int:
    if paise < LEAST_SAVED:
        raise Rejected("saves next to nothing")
    return paise//1000*1000


def _monthly(fewer: int, price: int) -> int:
    return _rounded(fewer*price*30//WINDOW)


def _less(fewer, most: int, bought: int) -> int:
    """A small step: never more than half of what was bought, as in the rules."""
    if type(fewer) is not int or not 1 <= fewer <= most:
        raise Rejected("fewer is not within what was bought")
    return min(fewer, max(1, bought//2))


def _names(one, other) -> tuple[str, str]:
    return untagged(label(one)), untagged(label(other))


def _together(other, target, fewer) -> Insight:
    days, target_days = {e.day for e in other}, {e.day for e in target}
    shared = days & target_days
    by_chance = len(days)*len(target_days)/WINDOW
    if len(shared) < SHARED_DAYS or 2*len(shared) < len(days) or 4*len(shared) < len(target_days):
        raise Rejected("not often enough on the same day")
    if len(shared) < 1.5*by_chance:
        raise Rejected("no more often than by chance")
    fewer = _less(fewer, len(shared), len(target))
    rows = tuple(e for e in (*other, *target) if e.day in shared)
    return Insight("together", _names(other, target), rows, tuple(target), tuple(target), fewer,
                   _monthly(fewer, median(target)), (len(shared), len(days)))


def _overlap(one, other, fewer) -> Insight:
    (job, name), (other_job, other_name) = service(one[0]) or (0, 0), service(other[0]) or (1, 1)
    if job != other_job or name == other_name:
        raise Rejected("they do not do the same job")
    if fewer != 1:
        raise Rejected("only one of them can go")
    dear, cheap = sorted((one, other), key=median, reverse=True)
    # Whichever they drop, they save at least this. Such a service is paid by the month.
    return Insight("overlap", _names(dear, cheap), (*dear, *cheap), tuple(cheap), (*dear, *cheap), 1, _rounded(median(cheap)))


def _instead(cheap, dear, fewer) -> Insight:
    if dear[0].category != cheap[0].category or dear[0].category not in SAME_JOB:
        raise Rejected("one cannot stand in for the other")
    low, high = median(cheap), median(dear)
    if len(cheap) < 3 or len(dear) < 2 or 2*high < 3*low:
        raise Rejected("the cheaper one is not in use, or not cheaper")
    fewer = _less(fewer, len(dear), len(dear))
    return Insight("instead", _names(cheap, dear), (*cheap, *dear), tuple(dear), tuple(dear), fewer,
                   _monthly(fewer, high-low), (len(cheap), len(dear)), (low, high))


def _on(when, e: Entry) -> bool:
    return e.day.isoweekday() > 5 if when == WEEKEND else DAYS[e.day.weekday()] == when


def _time(rows, when, fewer) -> Insight:
    if when not in (*DAYS, WEEKEND):
        raise Rejected("no time given")
    then = [e for e in rows if _on(when, e)]
    # Two days of the week need a larger share than one to mean anything.
    clear = 5*len(then) >= 3*len(rows) if when == WEEKEND else 2*len(then) > len(rows)
    weeks = {e.day.isocalendar()[:2] for e in then}
    if len(rows) < TIMES or not clear or len(weeks) < 3:
        raise Rejected("that time does not carry it")
    fewer = _less(fewer, len(then), len(rows))
    name = untagged(label(rows))
    return Insight("time", (name, name), tuple(then), tuple(rows), tuple(rows), fewer,
                   _monthly(fewer, median(then)), (len(then), len(rows)), when=when)


def _told(insight: Insight, findings) -> bool:
    """Whether a rule has said it already."""
    if insight.kind == "time":
        return any(f.kind == "day" and (insight.when == DAYS[f.weekday-1] or insight.when == WEEKEND and f.weekday > 5)
                   for f in findings)
    ids = {e.id for e in insight.rows}
    return any(ids <= {e.id for e in (f.evidence or f.rows)} for f in findings if f.kind != "day")


def verify(claim: dict, entries, findings, today) -> Insight:
    """The insight behind a claim, or Rejected."""
    if not isinstance(claim, dict) or claim.get("kind") not in KINDS:
        raise Rejected("unknown kind")
    ids, skip = claim.get("ids"), claim.get("skip")
    if not isinstance(ids, list) or not ids or any(type(i) is not int for i in ids) or type(skip) is not int:
        raise Rejected("no entries given")
    now = recent(entries, today)
    known = {e.id: e for e in now}
    if not {*ids, skip} <= known.keys():
        raise Rejected("made-up entries")
    meant = [known[i] for i in ids]
    if not all(map(thing, [*meant, known[skip]])):
        raise Rejected("touches what is never spoken about")
    things, target = {thing(e) for e in meant}, thing(known[skip])
    if target not in things or len(things) != (1 if claim["kind"] == "time" else 2):
        raise Rejected("not about these things")
    bought = groups(now, thing)
    other = next(iter(things - {target}), target)
    return _checked(claim["kind"], bought[other], bought[target], claim.get("fewer"), claim.get("when"), findings)


def _checked(kind, other, target, fewer, when, findings) -> Insight:
    if not (group(target[0]) or kind == "overlap"):
        raise Rejected("not something to have less of")
    insight = (_time(target, when, fewer) if kind == "time" else
               {"together": _together, "overlap": _overlap, "instead": _instead}[kind](other, target, fewer))
    if _told(insight, findings):
        raise Rejected("already told")
    return insight


def _repeats(insight: Insight, kept: list[Insight]) -> str | None:
    """Why it adds nothing to those already kept, or None."""
    for other in kept:
        if insight.kind == other.kind and set(insight.names) == set(other.names) and insight.when == other.when:
            return "said twice"  # tea on cab days and cabs on tea days are the same news
        if {e.id for e in insight.target} & {e.id for e in other.target}:
            return "the same thing twice"
        if insight.kind == "time" and other.kind == "together" and insight.days == other.days:
            return "the days of a pair"
    return None


def verified(claims, entries, findings, today) -> tuple[list[tuple[dict, Insight]], list[tuple[dict, str]]]:
    """What holds and is new, at most three in the order given, and what was turned down with the reason."""
    true, kept, refused = [], [], []
    for place, claim in enumerate(claims):
        try:
            true.append((place, claim, verify(claim, entries, findings, today)))
        except Rejected as error:
            refused.append((claim, str(error)))
    # Of two about the same thing, the one that says more stays.
    for place, claim, insight in sorted(true, key=lambda found: TELLING.index(found[2].kind)):
        why = _repeats(insight, [other for *_, other in kept]) or ("too many" if len(kept) == MOST else None)
        if why:
            refused.append((claim, why))
        else:
            kept.append((place, claim, insight))
    return [(claim, insight) for _, claim, insight in sorted(kept, key=lambda found: found[0])], refused


def possible(entries, findings, today) -> bool:
    """Whether any pattern is there at all, so that no request is made for a book without one."""
    bought = list(groups(recent(entries, today), thing).values())
    choices = [(kind, other, rows, None) for rows in bought for other in bought if other is not rows
               for kind in ("together", "overlap", "instead")]
    for kind, other, rows, when in [*choices, *(("time", rows, rows, when) for rows in bought for when in (*DAYS, WEEKEND))]:
        try:
            _checked(kind, other, rows, 1, when, findings)
            return True
        except Rejected:
            continue
    return False
