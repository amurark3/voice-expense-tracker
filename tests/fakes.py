import json

from app.equivalents import OPENING
from app.sarvam import Heard, SarvamUnavailable


def done(*actions, lookup=None):
    base = dict(entry_id=None, item=None, amount=None, category=None, user_named_category=False, date=None)
    return json.dumps({"status": "done", "question": None, "lookup": lookup,
                       "actions": [{**base, **a} for a in actions]})


def looking(start, end, category=None, item=None):
    return dict(start=start, end=end, category=category, item=item)


def ask(question):
    return json.dumps({"status": "ask", "question": question, "actions": [], "lookup": None})


def off_topic(stray=None):
    return json.dumps({"status": "off_topic", "question": stray, "actions": [], "lookup": None})


def not_found():
    return json.dumps({"status": "not_found", "question": None, "actions": [], "lookup": None})


def same(*chances, nameless=False, correction=True, longer=False, other=False):
    """How likely the sentence means each entry, only has its name inside a longer one, means another entry,
    names nothing, and is a correction."""
    return {"nameless": nameless, "correction": correction, "other": other,
            **{f"same_{n}": chance for n, chance in enumerate(chances, 1)},
            **{f"longer_{n}": longer for n in range(1, len(chances) + 1)}}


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
    Requests for how names are shown are unavailable too, unless names holds them: a dict, or a function of the request.
    """

    def __init__(self, heard="chai 40", replies=(), fail=False, names=None):
        self.heard, self.replies, self.fail = heard, list(replies), fail
        self.listened, self.asked, self.spoken, self.timeouts = [], [], [], []
        self.models, self.decided = [], []
        self.names, self.named = names, []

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
        self.asked.append(messages)
        self.timeouts.append(timeout)
        self.models.append(model)
        return self._reply()

    def _names(self, wanted, messages, model):
        self.named.append((list(wanted.values()), messages[0]["content"], model))
        if self.names is None:
            raise SarvamUnavailable("no names prepared")
        if callable(self.names):
            return self.names(wanted)
        return json.dumps({number: self.names.get(name, name) for number, name in wanted.items()})

    def decide(self, state, questions):
        self._check()
        self.decided.append((state, questions))
        if not self.replies or not (isinstance(self.replies[0], (dict, Exception)) or callable(self.replies[0])):
            raise SarvamUnavailable("no decision prepared")
        reply = self._reply()
        chances = reply(questions) if callable(reply) else reply
        return {key: float(chances[key]) for key in questions}

    def speak(self, text, language):
        self._check()
        self.spoken.append((text, language))
        return b"mp3"
