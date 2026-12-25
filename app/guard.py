"""Checks around every request: who may write, how much may be sent, and what a reply may reveal."""
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders

from app.errors import ApiError, failure, log_failure

MAX_BODY = 2 * 1024 * 1024
READS = {"GET", "HEAD", "OPTIONS"}
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; "
        "img-src 'self' data:; media-src 'self' blob: data:; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'"),
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff"}


def _foreign(scope) -> bool:
    headers = Headers(scope=scope)
    origin = headers.get("origin")
    if scope["method"] in READS or origin is None:
        return False
    # Only the host is compared: behind a proxy the app itself sees plain http.
    return urlsplit(origin).netloc.lower() != headers.get("host", "").lower()


def _limited(receive):
    """Stops reading once too much has arrived, whatever Content-Length claimed."""
    read = 0

    async def limited():
        nonlocal read
        message = await receive()
        read += len(message.get("body", b""))
        if read > MAX_BODY:
            raise ApiError("too_large")
        return message

    return limited


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def guarded(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers.update(SECURITY_HEADERS)
                headers["Cache-Control"] = "no-store" if scope["path"].startswith("/api/") else "no-cache"
            await send(message)

        if _foreign(scope):
            await failure("forbidden")(scope, receive, guarded)
            return
        try:
            await self.app(scope, _limited(receive), guarded)
        except Exception as error:
            # Handled here because the framework would log the message as well.
            log_failure(scope, error)
            if not started:
                await failure("unavailable", 500)(scope, receive, guarded)
