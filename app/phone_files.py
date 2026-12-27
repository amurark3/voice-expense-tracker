"""Files that a phone needs under an exact address, type or name."""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse

STATIC = Path(__file__).parent / "static"
router = APIRouter()


@router.get("/static/bahi-khata-payments.shortcut")
def shortcut():
    """The name of the download becomes the name of the shortcut on the iPhone."""
    return FileResponse(STATIC / "bahi-khata-payments.shortcut", media_type="application/octet-stream",
                        filename="Bahi Khata Payments.shortcut")


@router.get("/manifest.webmanifest")
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


@router.get("/sw.js")
def worker():
    """At the root, because it may only look after pages below its own address."""
    return FileResponse(STATIC / "sw.js", media_type="text/javascript")


@router.post("/shared")
def shared():
    """Only when the phone's own worker is missing. What was shared is not read."""
    return RedirectResponse("/", 303)
