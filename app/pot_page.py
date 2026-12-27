"""What the page and the voice can say from the same savings figures."""
from collections import defaultdict
from datetime import timedelta

from app.i18n import strings
from app.pot_sums import impact, ordered, progress
from app.story import TREATS
from app.wording import money, plain, untagged

# Only recognise the entire name. Even a treat category may include a gift, a bill or tobacco.
_TREATS = set(plain("""
chai tea coffee samosa pizza burger chips popcorn chocolate pastry movie movies soda cake biscuit biscuits
चाय कॉफी समोसा पिज़्ज़ा फिल्म चहा सामोसा চা কফি সিঙ্গারা தேநீர் டீ காபி சமோசா టీ కాఫీ సమోసా ચા કોફી સમોસા
ಚಹಾ ಕಾಫಿ ಸಮೋಸಾ ചായ കാപ്പി സമോസ ਚਾਹ ਕੌਫੀ ਸਮੋਸਾ ଚା କଫି ସିଙ୍ଗଡ଼ା
""").split()) | {"ice cream", "cold coffee", "masala chai", "vada pav", "pani puri", "movie tickets"}


def _iso(day):
    return day and day.isoformat()


def _status(p, plan, words):
    name = untagged(p.name)
    if p.left <= 0:
        return words["pots_reached"].format(name=name, saved=money(p.saved))
    text = words["pots_progress"].format(name=name, saved=money(p.saved), left=money(p.left))
    if plan.ready:
        day = plan.ready
        when = words["date_short"].format(day=day.day, month=words[f"month_{day.month}"])
        text += " " + words["pots_ready"].format(date=f"{when} {day.year}")
    return text


def view(p, today, language):
    plan = progress(p, today)
    return dict(id=p.id, name=p.name, icon=p.icon, target=p.target / 100, saved=p.saved / 100, left=p.left / 100,
                by=_iso(p.due), monthly=p.monthly and p.monthly / 100,
                rate_day=max(1, round(plan.rate)) / 100 if plan.rate else None, ready_on=_iso(plan.ready),
                state=plan.state, needs_month=plan.needs / 100, put_this_month=p.put / 100,
                text=_status(p, plan, strings(language)))


def comparison(p, price, now, today, words, item):
    effect = impact(p, price, now, today)
    days = effect["days"]
    thing = untagged(item or "") or words["pots_purchase"]
    key = "pots_share" if days is None else "pots_days" if days else "pots_fits"
    text = words[key].format(item=thing, name=untagged(p.name), days=days, share=effect["share"])
    return effect, text


def _tip(caller, p):
    today = caller.today
    plan = progress(p, today)
    if not plan.rate or not plan.ready:
        return None
    groups = defaultdict(list)
    for e in caller.store.entries_between(caller.list_id, today - timedelta(29), today):
        if e.category in TREATS and plain(e.item) in _TREATS:
            groups[plain(e.item)].append(e)
    choices = []
    for group in groups.values():
        if len(group) >= 4:
            fewer = len(group) // 2
            saves = sum(e.amount_paise for e in group) * fewer // len(group)
            choices.append((saves, fewer, group[0].item))
    if not choices:
        return None
    saves, fewer, item = max(choices)
    sooner = min((plan.ready - today).days, int(saves // plan.rate))
    if sooner < 2:
        return None
    text = strings(caller.language)["pots_tip"].format(item=item, fewer=fewer, saves=money(saves),
                                                       sooner=sooner, name=untagged(p.name))
    return dict(item=item, fewer=fewer, saves=saves / 100, sooner=sooner, text=text)


def page(caller, month):
    pots = ordered(caller.store.pots(caller.list_id, caller.today))
    active = [p for p in pots if p.left > 0]
    return dict(goals=[view(p, caller.today, caller.language) for p in active],
                reached=[view(p, caller.today, caller.language) for p in pots if p.left <= 0],
                first=active[0].id if active else None, tip=_tip(caller, active[0]) if active else None, month=month)
