"""Checks an email and password with Supabase Auth, from server to server.

Requests, replies and error codes as in the source of Supabase Auth: internal/api/signup.go, token.go and errors.go.
"""
import logging
import re
import uuid
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from app.config import Settings
from app.errors import ApiError

log = logging.getLogger("expenses")
# Together at most 10 seconds.
TIMEOUT = httpx.Timeout(6, connect=4)
CODES = {"invalid_credentials": "bad_login", "user_banned": "bad_login", "user_already_exists": "email_taken",
         "email_exists": "email_taken", "weak_password": "weak_password", "email_not_confirmed": "confirm_email",
         "email_address_invalid": "invalid", "validation_failed": "invalid"}


def _unavailable(reason: str) -> ApiError:
    """The reason may only be a fixed word, because Supabase's messages can hold what was sent."""
    log.error("Supabase: %s", reason)
    return ApiError("unavailable")


def _json(reply: httpx.Response) -> dict:
    try:
        body = reply.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _refused(reply: httpx.Response) -> ApiError:
    reason = _json(reply).get("error_code")
    if not (isinstance(reason, str) and re.fullmatch("[a-z0-9_]{1,60}", reason)):
        reason = "without a code"
    if reply.status_code < 500 and reason in CODES:
        return ApiError(CODES[reason])
    return _unavailable(f"{reply.status_code} {reason}")


def _account(body: dict) -> str:
    """Everything else in the reply is dropped here."""
    if not body.get("access_token"):
        # Supabase replies like this, without a session, while it waits for the email to be confirmed.
        raise ApiError("confirm_email") if "id" in body else _unavailable("unexpected reply")
    try:
        return str(uuid.UUID(body["user"]["id"]))
    except (ValueError, TypeError, KeyError, AttributeError):
        raise _unavailable("unexpected reply") from None


@dataclass(frozen=True)
class Supabase:
    url: str
    key: str
    http: httpx.Client

    def sign_up(self, email: str, password: str) -> str:
        """The number of the new account."""
        return self._ask("signup", email, password)

    def sign_in(self, email: str, password: str) -> str:
        """The number of the account."""
        return self._ask("token?grant_type=password", email, password)

    def _ask(self, path: str, email: str, password: str) -> str:
        try:
            reply = self.http.post(f"{self.url}/auth/v1/{path}", headers={"apikey": self.key},
                                   json={"email": email, "password": password})
        except httpx.HTTPError as error:
            raise _unavailable(type(error).__name__) from None
        if reply.status_code != 200:
            raise _refused(reply)
        return _account(_json(reply))


def connect(settings: Settings) -> Supabase | None:
    """None when sign-in is not set up."""
    if not (settings.supabase_url and settings.supabase_publishable_key):
        return None
    parts = urlsplit(settings.supabase_url)
    if parts.scheme != "https" or not parts.netloc or "@" in parts.netloc or parts.path.strip("/") or parts.query:
        raise ValueError("SUPABASE_URL must look like https://project.supabase.co")
    return Supabase(f"https://{parts.netloc}", settings.supabase_publishable_key, httpx.Client(timeout=TIMEOUT))
