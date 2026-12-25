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


def same(thing, *flags, correction=True):
    """The reply to "what is the sentence about, is it the same thing as this entry, is it a correction?"."""
    return json.dumps({"thing": thing, "correction": correction, **{f"same_{n}": flag for n, flag in enumerate(flags, 1)}})


CHAI = dict(type="add", item="chai", amount=40, category="chai_snacks")


class FakeSarvam:
    def __init__(self, heard="chai 40", replies=(), fail=False):
        self.heard, self.replies, self.fail = heard, list(replies), fail
        self.listened, self.asked, self.spoken, self.timeouts = [], [], [], []

    def _check(self):
        if self.fail:
            raise SarvamUnavailable("down")

    def listen(self, audio, content_type, language):
        self._check()
        self.listened.append((audio, content_type, language))
        return Heard(self.heard, language)

    def ask(self, messages, schema=None, timeout=None):
        self._check()
        self.asked.append(messages)
        self.timeouts.append(timeout)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def speak(self, text, language):
        self._check()
        self.spoken.append((text, language))
        return b"mp3"
