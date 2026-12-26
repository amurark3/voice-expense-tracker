import json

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


def same(*chances, nameless=False, correction=True, longer=False, other=False, naming=None, thing=None, **more):
    """How likely each name said is its entry's, has a longer name around it or is another entry's, and
    the sentence names nothing, is a correction and names something (by default, when it does not name nothing)."""
    named = 1 - nameless if naming is None else naming
    return {"nameless": nameless, "correction": correction, "naming": named, "thing": named if thing is None else thing,
            "other": other, "longer": longer, "placed": 0, "listed": 0, **more,
            **{f"same_{n}": chance for n, chance in enumerate(chances, 1)}}


def holding(*names):
    """Yes to every question about words that hold one of these names, for the chances of same()."""
    return lambda question: any(name in question.split('"')[1] for name in names)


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
    Chances from same() answer every check until the next ask().
    """

    def __init__(self, heard="chai 40", replies=(), fail=False):
        self.heard, self.replies, self.fail = heard, list(replies), fail
        self.listened, self.asked, self.spoken, self.timeouts = [], [], [], []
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
        self.asked.append(messages)
        self.timeouts.append(timeout)
        self.models.append(model)
        self.chances = {}
        return self._reply()

    def decide(self, state, questions):
        self._check()
        self.decided.append((state, questions))
        if self.replies and (isinstance(self.replies[0], (dict, Exception)) or callable(self.replies[0])):
            reply = self._reply()
            self.chances = reply(questions) if callable(reply) else reply
        elif "nameless" not in self.chances:
            raise SarvamUnavailable("no decision prepared")
        return {key: _chance(self.chances, key, question) for key, question in questions.items()}

    def speak(self, text, language):
        self._check()
        self.spoken.append((text, language))
        return b"mp3"
