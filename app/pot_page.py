"""What the page and the voice can say from the same savings figures."""
from collections import defaultdict
from datetime import timedelta

from app.habit_sums import analyse, estimates, label
from app.i18n import strings
from app.pot_sums import impact, ordered, progress, uncovered
from app.pot_treats import treat
from app.wording import grouped_money, money, sentence, untagged


def _iso(day):
    return day and day.isoformat()


def _date(day, words):
    when = words["date_short"].format(day=day.day, month=words[f"month_{day.month}"])
    return f"{when} {day.year}"


def _status(p, plan, words):
    name = untagged(p.name)
    if p.left <= 0:
        return words["pots_reached"].format(name=name, saved=money(p.saved))
    text = words["pots_progress"].format(name=name, saved=money(p.saved), left=money(p.left))
    if p.fixed and plan.short:
        text += " " + words["pots_short"].format(date=_date(p.due, words), amount=money(plan.short))
    elif p.fixed and p.due and plan.ready and plan.ready < p.due:
        days = (p.due - plan.ready).days
        text += " " + words["pots_early_day" if days == 1 else "pots_early"].format(days=days, date=_date(p.due, words))
    elif plan.ready:
        text += " " + words["pots_ready"].format(date=_date(plan.ready, words))
    return text


def view(p, today, language):
    plan = progress(p, today)
    return dict(id=p.id, name=p.name, icon=p.icon, target=p.target / 100, saved=p.saved / 100, left=p.left / 100,
                by=_iso(p.due), fixed=p.fixed, short=plan.short / 100, monthly=p.monthly and p.monthly / 100,
                rate_day=max(1, round(plan.rate)) / 100 if plan.rate else None, ready_on=_iso(plan.ready),
                state=plan.state, needs_month=plan.needs / 100, put_this_month=p.put / 100,
                text=_status(p, plan, strings(language)))


def comparison(p, price, now, today, words, item):
    effect = impact(p, price, now, today)
    days = effect["days"]
    thing = untagged(item or "") or words["pots_purchase"]
    part = uncovered(price, now)
    values = dict(item=thing, name=untagged(p.name), amount=money(part))
    if not part:
        text = words["pots_fits"].format(**values)
    elif p.fixed and (p.due or effect["share"] is None):
        text = sentence(words["pots_cost"], **{**values, "amount": grouped_money(part) if p.due else money(part)})
        date = _date(p.due, words) if p.due else None
        if effect["more_a_month"] and (p.due - today).days >= 30:
            text += " " + words["pots_extra"].format(date=date, amount=grouped_money(round(effect["more_a_month"] * 100)))
        elif effect["short"]:
            text += " " + words["pots_short"].format(date=date, amount=grouped_money(round(effect["short"] * 100)))
        elif p.due and p.due > today:
            text += " " + words["income_on_time"]
    elif days is None:
        text = words["pots_share"].format(**values, share=f'{effect["share"]:g}')
    else:
        text = words["pots_day" if days == 1 else "pots_days"].format(**values, days=days)
    return effect, text


def _habit(entries, today):
    """The costliest habit, with the very figure of the habits page."""
    found = analyse(entries, today)[2]
    estimates(found)
    return next(((f.saves, len(f.rows) // 2, label(f.rows)) for f in found if f.kind == "often"), None)


def _treat(entries):
    """Before there are enough days for a habit."""
    groups = defaultdict(list)
    for e in entries:
        if key := treat(e):
            groups[key].append(e)
    choices = [(sum(e.amount_paise for e in g) * (len(g) // 2) // len(g), len(g) // 2, g[0].item)
               for g in groups.values() if len(g) >= 4]
    return max(choices, default=None)


def _tip(caller, p, entries):
    today = caller.today
    plan = progress(p, today)
    horizon = p.due if p.fixed and p.due else plan.ready
    if not plan.rate or not horizon:
        return None
    if entries is None:
        entries = caller.store.entries_between(caller.list_id, today - timedelta(99), today)
    found = _habit(entries, today) or _treat([e for e in entries if e.day > today - timedelta(30)])
    if not found:
        return None
    saves, fewer, item = found
    sooner = min((horizon - today).days, saves // plan.rate)
    if sooner < 2:
        return None
    words = strings(caller.language)
    share = round(saves * 100 / (30 * plan.rate))
    text = words["pots_fixed_tip" if p.fixed else "pots_tip"].format(
        item=item, fewer=fewer, saves=grouped_money(saves), sooner=sooner, name=untagged(p.name), share=share)
    return dict(item=item, fewer=fewer, saves=saves / 100, adds=saves / 100,
                sooner=None if p.fixed else sooner, text=text)


def page(caller, month, pots=None, entries=None):
    pots = ordered(caller.store.pots(caller.list_id, caller.today) if pots is None else pots)
    active = [p for p in pots if p.left > 0]
    return dict(goals=[view(p, caller.today, caller.language) for p in active],
                reached=[view(p, caller.today, caller.language) for p in pots if p.left <= 0],
                first=active[0].id if active else None, tip=_tip(caller, active[0], entries) if active else None, month=month)
