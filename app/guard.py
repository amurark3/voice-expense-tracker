"""Checks around every request: who may write, how much may be sent, and what a reply may reveal."""
from datetime import datetime
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders

from app.errors import ApiError, failure, log_failure
from app.rules import INDIA

MAX_BODY = 2 * 1024 * 1024
MAX_STATEMENT = 4 * 1024 * 1024  # Vercel takes no more than 4.5 MB
READS = {"GET", "HEAD", "OPTIONS"}
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; "
        "img-src 'self' data:; media-src 'self' blob: data:; manifest-src 'self'; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'"),
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff"}
HTTPS_ONLY = {"Strict-Transport-Security": "max-age=31536000"}


def arrival() -> datetime:
    return datetime.now(INDIA)


def _foreign(scope) -> bool:
    headers = Headers(scope=scope)
    origin = headers.get("origin")
    if scope["method"] in READS or origin is None:
        return False
    # Only the host is compared: behind a proxy the app itself sees plain http.
    try:
        host = urlsplit(origin).netloc.lower()
    except ValueError:
        return True
    return not host or host != headers.get("host", "").lower()


def _limited(receive, maximum=MAX_BODY):
    """Stops reading once too much has arrived, whatever Content-Length claimed."""
    read = 0

    async def limited():
        nonlocal read
        message = await receive()
        read += len(message.get("body", b""))
        if read > maximum:
            raise ApiError("too_large")
        return message

    return limited


class Guard:
    def __init__(self, app, https: bool):
        self.app = app
        self.headers = {**SECURITY_HEADERS, **(HTTPS_ONLY if https else {})}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        scope = {**scope, "state": {**scope.get("state", {}), "arrived": arrival()}}
        started = False

        async def guarded(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers.update(self.headers)
                headers["Cache-Control"] = "no-store" if scope["path"].startswith("/api/") else "private, no-cache"
            await send(message)

        try:
            if _foreign(scope):
                await failure("forbidden")(scope, receive, guarded)
                return
            statement = scope["method"] == "POST" and scope["path"] == "/api/statements"
            await self.app(scope, _limited(receive, MAX_STATEMENT if statement else MAX_BODY), guarded)
        except Exception as error:
            # Handled here because the framework would log the message as well.
            log_failure(scope, error)
            if not started:
                await failure("unavailable", 500)(scope, receive, guarded)
