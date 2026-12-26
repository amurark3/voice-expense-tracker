"""Raw image bodies stay in memory under Guard's 2 MiB streaming limit."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request

from app import bill_jobs
from app.bill_photo import image_type
from app.bill_save import Purchase, save_bill
from app.caller import Visitor
from app.errors import failure
from app.limits import count
from app.views import ok

router = APIRouter(prefix="/api/bills")
Handle = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{32}$")]


async def _photo(request: Request):
    return await request.body()


@router.post("")
def upload(caller: Visitor, photo: Annotated[bytes, Depends(_photo)]):
    mime = image_type(photo)
    if not mime:
        return failure("bill_format", 415)
    count(caller, "bill", 5)
    return ok(bill_jobs.start(caller, photo, mime))


@router.post("/save")
def save(caller: Visitor, body: Purchase):
    return ok(save_bill(caller, body))


@router.post("/{handle}")
def poll(caller: Visitor, handle: Handle):
    return ok(bill_jobs.check(caller, handle))


@router.delete("/{handle}")
def cancel(caller: Visitor, handle: Handle):
    bill_jobs.discard(caller, handle)
    return ok(None)
