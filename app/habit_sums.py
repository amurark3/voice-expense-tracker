"""Rolling windows, in whole paise. Reserve a purchase only for a finding worth showing."""
from itertools import combinations
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256

from app.pot_treats import treat
from app.story import TREATS
from app.wording import plain, untagged, WORD

_PROTECTED = set(plain("""
alcohol beer wine whisky whiskey rum vodka liquor bar drinks tobacco smoking cigarettes cigarette bidi paan gutka
hospital doctor medicine pharmacy health medical school tuition uniform fees loan emi rent bills bill electricity
temple faith church mosque puja pooja charity donation gift gifts family parents mom dad mother father support
groceries grocery instamart zepto blinkit ration kirana savings sip insurance petrol diesel
शराब दारू बीयर बियर सिगरेट तंबाकू तम्बाकू दवा पूजा मंदिर किराया राशन स्कूल फीस उपहार तबाकू दारू औषध
মদ বিয়ার সিগারেট তামাক ওষুধ পুজো பள்ளி மது பீர் சிகரெட் புகையிலை மருந்து பூஜை
మద్యం బీర్ సిగరెట్ పొగాకు మందులు పూజ દારૂ બીયર સિગારેટ તમાકુ દવા પૂજા
ಮದ್ಯ ಬಿಯರ್ ಸಿಗರೇಟ್ ತಂಬಾಕು ಔಷಧ ಪೂಜೆ മദ്യം ബിയർ സിഗരറ്റ് പുകയില മരുന്ന് പൂജ
ਸ਼ਰਾਬ ਬੀਅਰ ਸਿਗਰਟ ਤੰਬਾਕੂ ਦਵਾਈ ਪੂਜਾ ମଦ ବିୟର ସିଗାରେଟ ତମାଖୁ ଔଷଧ ପୂଜା
""").split())
_EXCLUDED = {"rent_society", "bijli_gas_water", "recharge_internet", "emi_loans", "school_tuition",
             "health", "savings_gold", "puja_festivals", "gifts_shaadi", "family_support",
             "groceries", "vegetables_fruit", "milk_dairy", "alcohol", "tobacco", "loans", "bills"}
_RIDES = {}
for line in ("""uber ऊबर उबर উবার ஊபர் ఉబర్ ઉબર ಉಬರ್ ഊബർ ਉਬਰ ଉବର
ola ओला ওলা ஓலா ఓలా ઓલા ಓಲಾ ഓല ਓਲਾ ଓଲା
rapido रैपिडो रॅपिडो র‍্যাপিডো ரேபிடோ ర్యాపిడో રેપિડો ರಾಪಿಡೋ റാപ്പിഡോ ਰੈਪਿਡੋ ରାପିଡୋ""").splitlines():
    brand, *aliases = plain(line).split()
    _RIDES.update(dict.fromkeys([brand, *aliases], brand))


def group(e, recurring=False):
    if e.category in _EXCLUDED or not untagged(e.item):
        return None
    name = " ".join(plain(e.item).split())
    if _PROTECTED.intersection(WORD.findall(name + " " + plain(e.category).replace("_", " "))):
        return None
    if e.category == "local_travel":
        ride, _, suffix = name.partition(" ")
        if ride in _RIDES and suffix in ("", "ride", "cab", "auto", "bike", "taxi", "india"):
            return _RIDES[ride]
    if recurring or e.category in TREATS:
        return treat(e) or name
    return None


def total(rows):
    return sum(e.amount_paise for e in rows)


def median(rows):
    prices = sorted(e.amount_paise for e in rows)
    return (prices[len(prices)//2] + prices[(len(prices)-1)//2])//2


def label(rows):
    return Counter(e.item for e in rows).most_common(1)[0][0]


def groups(rows, key=group):
    result = defaultdict(list)
    for e in rows:
        if name := key(e):
            result[name].append(e)
    return result


@dataclass
class Finding:
    kind: str
    key: str
    rows: list
    saves: int
    weeks: list | None = None
    rising: bool = False
    weekday: int | None = None
    usual: tuple | None = None
    drop: int = 0
    display: str = ""
    evidence: list | None = None
    excluded_days: tuple = ()

    @property
    def id(self):
        return self.kind + "-" + sha256(self.key.encode()).hexdigest()[:20]


def _covered(rows, today):
    return len({(today-e.day).days//7 for e in rows}) == 4


def _often(key, rows, today, covered):
    weeks = [0]*4
    for e in rows:
        weeks[3-(today-e.day).days//7] += e.amount_paise
    rising = covered and weeks[3]*5 >= weeks[0]*7 and weeks[3]-weeks[0] >= 20000
    return Finding("often", key, rows, len(rows)//2 * median(rows)*30//28, weeks, rising)


# Whole labels only. A recurring charge or even the word "subscription" is
# insufficient evidence that a payment is optional.
_OPTIONAL = set(plain("""
netflix spotify hotstar jiohotstar sonyliv zee5 audible
नेटफ्लिक्स नेटफ़्लिक्स স্পটিফাই নেটফ্লিক্স நெட்ஃப்ளிக்ஸ் నెట్‌ఫ్లిక్స్ નેટફ્લિક્સ
ನೆಟ್‌ಫ್ಲಿಕ್ಸ್ നെറ്റ്ഫ്ലിക്സ് ਨੈੱਟਫਲਿਕਸ ନେଟଫ୍ଲିକ୍ସ
""").split()) | {"amazon prime", "prime video", "youtube premium", "youtube music", "apple music",
                 "disney+ hotstar", "disney+", "spotify premium", "gym membership", "club membership",
                 "music subscription", "ott subscription", "movie subscription", "swiggy one", "zomato gold"}


_OPTIONAL.update({name+suffix for name in _OPTIONAL for suffix in (" subscription", " membership")})


def subscription(e):
    if e.category in TREATS | {"other", "subscriptions", "membership"}:
        key = group(e, True)
        if key in _OPTIONAL:
            return key


def _chain(key, rows):
    if not 3 <= len(rows) <= 5 or key not in _OPTIONAL:
        return []
    if not all(subscription(e) for e in rows):
        return []
    ordered = sorted(rows, key=lambda e: (e.day, e.id), reverse=True)
    # Four payments at most in 100 days, and at most one stray anywhere.
    for n in (4, 3):
        if len(rows) > n+1:
            continue
        for chain in combinations(ordered, n):
            price = chain[0].amount_paise
            if (all(27 <= (a.day-b.day).days <= 33 for a, b in zip(chain, chain[1:]))
                    and all(price*95 <= e.amount_paise*100 <= price*105 for e in chain)):
                return list(chain)
    return []


def _well(current, before):
    praised = set()
    for prefix, key in (("shop", group), ("category", lambda e: e.category)):
        now = groups(current, key)
        for name, rows in groups(before, key).items():
            old, new = total(rows), total(now[name])
            evidence = frozenset(rows + now[name])
            if len(rows) >= 2 and old-new >= 20000 and new*4 <= old*3 and evidence not in praised:
                praised.add(evidence)
                display = label(rows + now[name]) if prefix == "shop" else ""
                yield Finding("well", prefix + ":" + name, now[name], 0, drop=old-new, display=display)


def _weekdays(eligible, remaining):
    # Compare whole weekdays, even when another suggestion has first claim on some purchases.
    all_choices = [e for items in eligible.values() if len(items) > 1 for e in items]
    free = set(remaining)
    amount = total(all_choices)
    for day, items in groups(all_choices, lambda e: e.day.isoweekday()).items():
        if len({e.day for e in items}) < 3:
            continue
        cost = total(items)
        other = amount-cost
        available = [e for e in items if e in free]
        # Twice the mean of 24 other days, four times. No more than the unclaimed purchases.
        saves = min(total(available), cost - (other+2)//3)
        if saves >= 5000:
            yield Finding("day", str(day), available, saves, weekday=day,
                          usual=(cost//4, other//24), evidence=items)


def _find(rows, now, before, today):
    covered = _covered(now, today)
    eligible = groups(now)
    used = set()
    for key, items in groups(rows, lambda e: group(e, True)).items():
        if len(items) >= 3 and (chain := _chain(key, items)) and chain[0].amount_paise >= 5000:
            yield Finding("same", key, chain, chain[0].amount_paise)
            used.update(chain)
    remaining = []
    for key, items in eligible.items():
        free = [e for e in items if e not in used]
        if len(free) >= 4 and (f := _often(key, free, today, covered)).saves >= 5000:
            yield f
        elif len(items) > 1:
            remaining.extend(free)
    claimed_days = []
    for finding in _weekdays(eligible, remaining):
        claimed_days.append(finding.weekday)
        used.update(finding.rows)
        yield finding
    small = [e for e in remaining if e.amount_paise <= 10000]
    free = [e for e in small if e not in used]
    if len(free) >= 10 and total(free)//3 >= 5000:
        yield Finding("small", "small", free, total(free)//3, excluded_days=tuple(claimed_days))
    # Less written down is not less spent.
    filled = 2*len({e.day for e in now}) >= len({e.day for e in before})
    if covered and filled and _covered(before, today):
        current = [e for items in eligible.values() for e in items]
        yield from _well(current, [e for e in before if group(e)])


def analyse(entries, today):
    rows = [e for e in entries if 0 <= (today-e.day).days < 100]
    now = [e for e in rows if (today-e.day).days < 28]
    days = {e.day for e in now}
    span = (max(days)-min(days)).days if days else 0
    missing = dict(days=max(0, 7-len(days), 14-span), expenses=max(0, 10-len(now)))
    if any(missing.values()):
        return len(now), missing, []
    before = [e for e in rows if 28 <= (today-e.day).days < 56]
    findings = sorted(_find(rows, now, before, today), key=lambda f: (-f.saves, -f.drop, f.id))
    return len(now), None, findings[:6]


def estimates(findings):
    """Apportion the rounded-down total in tens, breaking equal remainders in display order."""
    extra = sum(f.saves % 1000 for f in findings)//1000
    order = sorted(range(len(findings)), key=lambda i: -(findings[i].saves % 1000))
    for i, f in enumerate(findings):
        f.saves = (f.saves//1000 + (i in order[:extra]))*1000
    return findings
