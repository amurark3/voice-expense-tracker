"""A small Supabase Auth, with the replies of the real one (see its signup.go, token.go and errors.go)."""
import json
import uuid
from dataclasses import replace

import httpx

URL = "https://project.supabase.test"
SETTINGS = {"supabase_url": URL, "supabase_publishable_key": "sb_publishable_x"}
PASSWORD = " Secret-pässword "
ANNA, BEN = "anna.private@example.com", "ben.private@example.com"


def refusal(status, error_code):
    return httpx.Response(status, json={"code": status, "error_code": error_code, "msg": "private message"})


class FakeSupabase:
    def __init__(self):
        self.people, self.calls = {}, []
        self.answer = None  # a reply or an error to give instead
        self.confirms = False  # as if confirming the email were still turned on

    def __call__(self, request):
        self.calls.append(request)
        if isinstance(self.answer, Exception):
            raise self.answer
        if self.answer:
            return self.answer
        assert request.method == "POST" and request.headers["apikey"] == "sb_publishable_x"
        sent = json.loads(request.content)
        assert sent.keys() == {"email", "password"}
        email, password = sent["email"].lower(), sent["password"]
        if str(request.url) == f"{URL}/auth/v1/signup":
            return self._sign_up(email, password)
        assert str(request.url) == f"{URL}/auth/v1/token?grant_type=password"
        known, person = self.people.get(email, (None, None))
        if known != password:
            return refusal(400, "invalid_credentials")
        return refusal(400, "email_not_confirmed") if self.confirms else self._session(person, email)

    def _sign_up(self, email, password):
        person = str(uuid.uuid4())
        if self.confirms:
            self.people.setdefault(email, (password, person))
            return httpx.Response(200, json={"id": person, "email": email, "confirmation_sent_at": "2026-12-25"})
        if email in self.people:
            return refusal(422, "user_already_exists")
        self.people[email] = (password, person)
        return self._session(person, email)

    @staticmethod
    def _session(person, email):
        return httpx.Response(200, json={
            "access_token": "secret-access", "token_type": "bearer", "refresh_token": "secret-refresh",
            "user": {"id": person, "email": email, "user_metadata": {"email": email}}})


def attach(client, supabase):
    state = client.app.state
    state.supabase = replace(state.supabase, http=httpx.Client(transport=httpx.MockTransport(supabase)))
    return client


def sign_up(client, email=ANNA, password=PASSWORD):
    return client.post("/api/sign-up", json={"email": email, "password": password})


def sign_in(client, email=ANNA, password=PASSWORD):
    return client.post("/api/sign-in", json={"email": email, "password": password})
