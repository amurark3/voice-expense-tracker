import json

from app.equivalents import OPENING
from app.insights import OPENING as INSIGHTS
from app.sarvam import Heard, SarvamUnavailable


def done(*actions, lookup=None):
    base = dict(entry_id=None, item=None, amount=None, category=None, user_named_category=False, date=None)
    return json.dumps({"status": "done", "question": None, "lookup": lookup,
                       "actions": [{**base, **a} for a in actions]})


def looking(start, end, category=None, item=None):
    return dict(start=start, end=end, category=category, item=item)


def wish(kind, *actions, status="done", question=None, lookup=None, **fields):
    """A reply about the savings goal, with amounts in rupees."""
    return json.dumps({**json.loads(done(*actions, lookup=lookup)), "status": status, "question": question,
                       "goal": {"kind": kind, **fields}})


def ask(question):
    return json.dumps({"status": "ask", "question": question, "actions": [], "lookup": None})


def off_topic(stray=None):
    return json.dumps({"status": "off_topic", "question": stray, "actions": [], "lookup": None})


def not_found():
    return json.dumps({"status": "not_found", "question": None, "actions": [], "lookup": None})


def same(*chances, correction=True, other=False, nameless=False, **more):
    """How likely each name said is its entry's, something other than the entry is meant, the sentence only points
    to an entry, and it is a correction."""
    return {"correction": correction, "other": other, "named": 1 - nameless, "also": 0, "this": 1, "amount": 0.5, "newest": 0, "meant": 0,
            **more,
            **{f"same_{n}": chance for n, chance in enumerate(chances, 1)}}


def holding(*words):
    """Yes to every question about a message that holds one of these."""
    return lambda question: any(word in question.split('"')[1] for word in words)


def _chance(chances, key, question):
    """The one for this question, or for its kind."""
    chance = chances[key] if key in chances else chances[key.split("_")[0]]
    return float(chance(question) if callable(chance) else chance)


def matching(**chances):
    """How likely each of these item names is the one asked about. Any other name is not."""
    def reply(questions):
        return {key: next((chance for name, chance in chances.items() if f'"{name}"' in question), 0)
                for key, question in questions.items()}
    return reply


CHAI = dict(type="add", item="chai", amount=40, category="chai_snacks")


class FakeSarvam:
    """Gives its replies in order, to ask() and decide() alike.

    decide() is unavailable when the next reply is one for ask(), so only tests about it need to prepare any.
    Requests for insights are answered from insights: a list of claims, a text, or a function of the model. steps: whether
    the check likes their sentences, or None when it is down.
    Requests for how names are shown are unavailable too, unless names holds them: a dict, or a function of the request.
    Chances from same() answer every check until the next ask().
    """

    def __init__(self, heard="chai 40", replies=(), fail=False, names=None, insights=None, steps=True):
        self.heard, self.replies, self.fail = heard, list(replies), fail
        self.listened, self.asked, self.spoken, self.timeouts = [], [], [], []
        self.names, self.named = names, []
        self.insights, self.looked, self.steps, self.stepped = insights, [], steps, []
        self.models, self.decided, self.chances = [], [], {}

    def _check(self):
        if self.fail:
            raise SarvamUnavailable("down")

    def _reply(self):
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def listen(self, audio, content_type, language):
        self._check()
        self.listened.append((audio, content_type, language))
        return Heard(self.heard, language)

    def ask(self, messages, schema=None, timeout=None, model=None):
        self._check()
        if messages and messages[0]["content"].startswith(OPENING):
            return self._names(json.loads(messages[1]["content"]), messages, model)
        if messages and messages[0]["content"].startswith(INSIGHTS):
            return self._insights(messages, timeout, model)
        self.asked.append(messages)
        self.timeouts.append(timeout)
        self.models.append(model)
        self.chances = {}
        return self._reply()

    def _insights(self, messages, timeout, model):
        self.looked.append((messages, timeout, model))
        reply = self.insights(model) if callable(self.insights) else self.insights
        if reply is None:
            raise SarvamUnavailable("no insights prepared")
        return reply if isinstance(reply, str) else json.dumps({"insights": reply})

    def _names(self, wanted, messages, model):
        self.named.append((list(wanted.values()), messages[0]["content"], model))
        if self.names is None:
            raise SarvamUnavailable("no names prepared")
        if callable(self.names):
            return self.names(wanted)
        return json.dumps({number: self.names.get(name, name) for number, name in wanted.items()})

    def decide(self, state, questions):
        self._check()
        if "small_0" in questions or "small_1" in questions:
            self.stepped.append((state, questions))
            if self.steps is None:
                raise SarvamUnavailable("no check prepared")
            return {key: float(key.startswith("small") == self.steps) for key in questions}
        self.decided.append((state, questions))
        if self.replies and (isinstance(self.replies[0], (dict, Exception)) or callable(self.replies[0])):
            reply = self._reply()
            self.chances = reply(questions) if callable(reply) else reply
        elif "named" not in self.chances:
            raise SarvamUnavailable("no decision prepared")
        return {key: _chance(self.chances, key, question) for key, question in questions.items()}

    def speak(self, text, language):
        self._check()
        self.spoken.append((text, language))
        return b"mp3"
