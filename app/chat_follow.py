"""Short references with a narrow, whole-utterance grammar for changes."""
import re
from datetime import date, timedelta
from math import ceil

from app.answers import _asked_about, _by_item
from app.chat_memory import latest
from app.goal_request import GoalRequest
from app.gullak import month_end
from app.i18n import strings
from app.income_talk import _named_months
from app.pot_talk import PotStep, _finish, agreed
from app.reply import Lookup, Understood
from app.rules import Action, InvalidAction, paise_of
from app.speech import YESTERDAY_WORDS, tokens
from app.wording import fit, grouped_money as money, plain, untagged

WHY = set(plain("why|why so much|how come|is that a lot|क्यों|इतना क्यों|কেন|এত কেন|ஏன்|ஏன் இவ்வளவு|ఎందుకు|ఇంత ఎందుకు|का|एवढा का|કેમ|આટલો બધો કેમ|ಏಕೆ|ಇಷ್ಟೇಕೆ|എന്തിന്|എന്തുകൊണ്ട്|ഇത്രയും എന്താ|ਕਿਉਂ|ਇੰਨਾ ਕਿਉਂ|କାହିଁକି|ଏତେ କାହିଁକି").split("|"))
TEA = plain("chai tea चाय चहा চা டீ தேநீர் టీ ચા ಚಹಾ ചായ ਚਾਹ ଚା").split()
MORE = set(plain("what else|और क्या|আর কী|வேற என்ன|ఇంకేమైనా|आणखी काय|બીજું શું|ಇನ್ನೇನು|വേറെ എന്ത്|ਹੋਰ ਕੀ|ଆଉ କଣ").split("|"))
STATUS = set(plain("how is it going|how's it going|कैसा चल रहा है|কেমন চলছে|எப்படி போகுது|ఎలా సాగుతోంది|कसं चाललंय|કેવું ચાલે છે|ಹೇಗೆ ಸಾಗಿದೆ|എങ്ങനെ പോകുന്നു|ਕਿਵੇਂ ਚੱਲ ਰਿਹਾ ਹੈ|କେମିତି ଚାଲିଛି").split("|"))
TWO = set(plain("actually make it two|make it two|actually make it 2|इसे दो कर दो|दो कर दो|আসলে দুটো করো|இரண்டாக மாற்று|రెండుగా మార్చు|दोन करा|બે કરી દો|ಎರಡು ಮಾಡಿ|രണ്ടാക്കൂ|ਦੋ ਕਰ ਦਿਓ|ଦୁଇଟା କର").split("|"))
SKIP = set(plain("what if i skip two|दो बार छोड़ दूँ तो|দুবার বাদ দিলে|இரண்டு முறை தவிர்த்தால்|రెండుసార్లు మానేస్తే|दोनदा टाळलं तर|બે વાર ટાળું તો|ಎರಡು ಬಾರಿ ಬಿಟ್ಟರೆ|രണ്ടു തവണ ഒഴിവാക്കിയാൽ|ਦੋ ਵਾਰ ਛੱਡਾਂ ਤਾਂ|ଦୁଇ ଥର ଛାଡ଼ିଲେ").split("|"))
_MONEY = r"₹?\s*(\d{1,2}(?:,\d{2})*,\d{3}|\d+(?:\.\d{1,2})?)"
_PUT = r"(?:put # (?:in|into) (?:it|that|this one|the same)|इसमें # डाल दो|उसमें # डाल दो|এতে # রাখো|அதில் # போடு|అందులో # పెట్టు|त्यात # टाक|એમાં # નાખો|ಅದಕ್ಕೆ # ಹಾಕಿ|അതിൽ # ഇടൂ|ਉਸ ਵਿੱਚ # ਪਾ ਦਿਓ|ସେଥିରେ # ରଖ)"
_ALT = r"(?:and (?:for )?#|what about #|और # में|আর # হলে|# என்றால்|# అయితే|आणि # ला|અને # માં|# ಆದರೆ|# ആണെങ്കിൽ|ਤੇ # ਵਿੱਚ|ଆଉ # ହେଲେ)"
_MONTHLY = re.compile(r"month|महीन|মাস|மாத|నెల|महिन|મહિન|ತಿಂಗಳ|മാസ|ਮਹੀਨ|ମାସ")
_REMOVE = {"remove it", "delete it", "remove this one", "इसे हटा दो", "এটা মুছে দাও", "அதை நீக்கு",
           "దాన్ని తొలగించు", "ते काढा", "એ કાઢી નાખો", "ಅದನ್ನು ತೆಗೆ", "അത് നീക്കൂ", "ਇਹ ਹਟਾਓ", "ଏହା ହଟାଅ"}


def _amount(pattern, said):
    m = re.fullmatch(pattern.replace("#", _MONEY), said)
    if m:
        try:
            return paise_of(next(g for g in m.groups() if g).replace(",", ""))
        except InvalidAction:
            return 0


def _step(step):
    return Understood([], step.question, None, pot=step)


def ask(words, key="convo_clarify"):
    return _step(PotStep(question=words[key]))


def _entry(store, owner, today, words, rows, amount, remove=False):
    if not rows or not (amount or remove):
        return ask(words)
    first = rows[0]
    if len(rows) > 1:
        labels = [f"{untagged(e.item)} ₹{money(e.amount_paise)}" for e in rows[:3]]
        if remove or labels.count(labels[0]) > 1:
            return _step(PotStep(words["convo_clarify"] + " " + ", ".join(labels)))
        q = words["convo_choice"].format(names=", ".join(labels), first=labels[0] + " → ₹" + money(amount))
        return _step(PotStep(q, waiting=dict(ask="entry", id=first.id, version=first.version, amount=amount)))
    action = Action("delete" if remove else "change", first.id, None, amount, None, None)
    return Understood([action], None, None)


def _entries(store, owner, today, words, refs, amount, remove=False):
    rows = {e.id: e for e in store.entries_between(owner, today-timedelta(14), today)}
    if not refs or any(i not in rows or rows[i].version != v for i, v in refs):
        return ask(words)
    return _entry(store, owner, today, words, [rows[i] for i, _ in refs], amount, remove)


def _plan(p, month, today, words):
    due = month_end(date(today.year + (month < today.month), month, 1))
    days = (due-today).days
    if days <= 0 or p.left <= 0:
        return ask(words)
    pace = words["goals_pace"].format(month="₹"+money(min(p.left, ceil(p.left*30/days))),
                                      day="₹"+money(ceil(p.left/days)))
    when = words["date_short"].format(day=due.day, month=words[f"month_{month}"])
    name = untagged(p.name)
    q = words["convo_date"].format(name=name, date=when)
    pending = dict(ask="date", kind="edit", id=p.id, batch=p.batch, fields=dict(due=str(due)))
    return _step(PotStep(q, name + ". " + pace, waiting=pending))


def _pot(store, owner, today, lang, turns, kind, amount=None):
    words = strings(lang)
    pots = store.pots(owner, today)
    ref = latest(turns, "pot")
    p = next((p for p in pots if [p.id, p.batch] == ref), None)
    if not p:
        if not ref and len(pots) > 1 and kind == "put":
            names = ", ".join(untagged(p.name) for p in pots[:3])
            q = words["convo_choice"].format(names=names, first=untagged(pots[0].name) + " + ₹" + money(amount))
            return _step(PotStep(q, waiting=dict(ask="destination", choices=[[p.id, p.batch] for p in pots],
                                                  kind=kind, fields=dict(amount=amount))))
        return ask(words, "pots_clarify")
    if kind == "plan":
        return _plan(p, amount, today, words)
    fields = dict(amount=amount) if amount else {}
    return _step(_finish(dict(kind=kind, id=p.id, batch=p.batch, fields=fields), pots, today, lang))


def _explain(store, owner, sarvam, lang, lookup):
    start, end = lookup.start, lookup.end
    span = (end-start)+timedelta(1)
    since = start - min(span*4, start-date.min)
    rows = _asked_about(sarvam, store, owner, store.entries_between(owner, since, end), lookup, lang)
    named = _by_item([e for e in rows if e.day >= start])
    if not named:
        return Understood([], None, lookup)
    lines = [f"{untagged(name)} · ₹{money(value)}." for name, value in named[:3]]
    if any(e.day < start-span*3 for e in rows):
        avg = sum(e.amount_paise for e in rows if e.day < start)//4
        lines.append(strings(lang)["convo_average"].format(amount=money(avg)))
    return _step(PotStep(answer=fit(lines)))


def _habit(said, turns, words):
    if said in TWO:
        return "limit"
    if said in {"for how long", "how long", "कितने दिन", "কত দিন", "எத்தனை நாள்", "ఎన్ని రోజులు", "किती दिवस",
                "કેટલા દિવસ", "ಎಷ್ಟು ದಿನ", "എത്ര ദിവസം", "ਕਿੰਨੇ ਦਿਨ", "କେତେ ଦିନ"} and latest(turns, "finding"):
        return "duration"
    if said in STATUS and latest(turns, "try"):
        return "status"
    if not latest(turns, "finding"):
        return None
    if said in MORE:
        return "more"
    if said in SKIP:
        return "skip"
    if said in WHY and "finding" in turns[-1]:
        return "why"
    if said == plain(words["hpage_try"]):
        return "start"
    if said in {"and chai", "and tea", "और चाय", "আর চা", "டீக்கு", "మరి టీ", "आणि चहा", "અને ચા",
                "ಮತ್ತೆ ಚಹಾ", "ചായയോ", "ਤੇ ਚਾਹ", "ଆଉ ଚା"}:
        return "tea"


_EDIT = (
    r"(?:actually )?make (?:the )?(.+?) (?:to )?#", r"(.+?) (?:का |को )?# कर दो",
    r"(.+?)র খরচ # করো", r"(.+?) செலவை # ஆக மாற்று", r"(.+?) ఖర్చు # చెయ్యి",
    r"(.+?)चा खर्च # करा", r"(.+?)નો ખર્ચ # કરો", r"(.+?) ಖರ್ಚು # ಮಾಡಿ",
    r"(.+?) ചെലവ് # ആക്കൂ", r"(.+?) ਦਾ ਖ਼ਰਚਾ # ਕਰੋ", r"(.+?) ଖର୍ଚ୍ଚ # କର")


def _correction(store, owner, today, words, said, turns):
    remove = said in _REMOVE
    m = next((match for pattern in _EDIT if (match := re.fullmatch(pattern.replace("#", _MONEY), said))), None)
    if not (m or remove):
        return None
    if remove and turns and turns[-1].get("pot"):
        return "remove"
    amount = None if remove else _amount("#", m[2])
    if remove or m[1] in {"it", "that", "this one", "the same"}:
        subject = next((t for t in reversed(turns) if t.keys() & {"entries", "pot", "try", "purchase"}), {})
        refs = (turns[-1] if remove and turns else subject).get("entries")
        return _entries(store, owner, today, words, refs, amount, remove)
    rows = [e for e in store.entries_between(owner, today, today) if plain(e.item) == m[1]]
    if rows:
        if any(plain(p.name) == m[1] for p in store.pots(owner, today)):
            return _step(PotStep(words["goal_which"].format(item=untagged(rows[0].item))))
        versions = {i: v for t in turns for i, v in t.get("entries", [])}
        if any(e.id in versions and e.version != versions[e.id] for e in rows):
            return ask(words)
        return _entry(store, owner, today, words, rows, amount)


def follow_up(store, owner, sarvam, text, lang, today, turns, talk, hints):
    words = strings(lang)
    said = " ".join(plain(text).replace("’", "'").split()).strip(" .!।")
    question = said.rstrip("?").strip()
    pending = talk and talk.get("pot")
    if pending and pending["ask"] == "destination":
        pots = store.pots(owner, today)
        chosen = pending["choices"][0] if agreed(text) else next(
            ([p.id, p.batch] for p in pots if plain(p.name) == said), None)
        if chosen in pending["choices"]:
            return _step(_finish(dict(pending, id=chosen[0], batch=chosen[1]), pots, today, lang))
    if pending and pending["ask"] == "entry" and agreed(text):
        return _entries(store, owner, today, words, [(pending["id"], pending["version"])], pending["amount"])
    subject = next((t for t in reversed(turns) if t.keys() & {"try", "entries", "pot", "purchase"}), {})
    if "?" not in text and "try" in subject and re.fullmatch(r"(?:actually )?make it \d{1,2}", said):
        hints["limit"] = int(said.split()[-1])
        return "limit"
    if habit := _habit(question, turns, words):
        if habit == "limit" and "try" not in subject:
            return ask(words)
        return "unclear" if "?" in text and habit in ("limit", "start") else habit
    if amount := _amount(_PUT, said):
        return _pot(store, owner, today, lang, turns, "put", amount)
    correction = _correction(store, owner, today, words, said, turns)
    if correction:
        return _pot(store, owner, today, lang, turns, "remove") if correction == "remove" else correction
    if _MONTHLY.search(question) and not re.search(r"\d", said):
        months = {m for _, m in _named_months(question)}
        months.update(m for m in range(1, 13) if lang != "en-IN" and any(
            token.startswith(plain(words[f"month_{m}"])) for token in tokens([question])))
        if len(months) == 1 and latest(turns, "pot"):
            return _pot(store, owner, today, lang, turns, "plan", months.pop())
    purchase = latest(turns, "purchase")
    if purchase and (price := _amount(_ALT, question)):
        return Understood([], None, None, goal=GoalRequest("afford", price=price, item=purchase["item"],
                                                           category=purchase["category"]))
    if question in STATUS and latest(turns, "pot"):
        return _pot(store, owner, today, lang, turns, "status")
    if raw := latest(turns, "lookup"):
        lookup = Lookup(date.fromisoformat(raw["start"]), date.fromisoformat(raw["end"]), raw["category"], raw["item"])
        if question in WHY:
            hints["lookup"] = raw
            return _explain(store, owner, sarvam, lang, lookup)
        if tokens([question]) & YESTERDAY_WORDS and len(question.split()) <= 3 and "?" in text and not re.search(r"\d", text):
            day = today-timedelta(1)
            return Understood([], None, Lookup(day, day, lookup.category, lookup.item))
