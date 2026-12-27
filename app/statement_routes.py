"""Raw request bodies only. Multipart uploads can spill private data to disk."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request

from app import bill_jobs, statement_pdf, statement_save
from app.caller import Visitor
from app.errors import failure
from app.limits import count
from app.statement_files import file_rows
from app.statement_review import review
from app.statement_rows import Problem
from app.views import ok

router = APIRouter(prefix="/api/statements")
Handle = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{40}$")]


async def _body(request: Request):
    return await request.body()


@router.post("")
def upload(caller: Visitor, data: Annotated[bytes, Depends(_body)], card: bool = False):
    try:
        pdf = data.startswith(b"%PDF-")
        if pdf:
            statement_pdf.check_pdf(data)
        else:
            records = file_rows(data)
        count(caller, "card_statement" if not pdf and (card or records[0].get("bill")) else "statement", 2)
        if pdf:
            remote = statement_pdf.submit(caller.sarvam, data)
            return ok(bill_jobs.remember(caller, remote, size=30, lifetime=300))
        return ok(review(caller, records, card=card))
    except Problem as error:
        return failure("statement_" + str(error), 422)


@router.post("/save")
def save(caller: Visitor, body: statement_save.Selection):
    return ok(statement_save.save(caller, body))


@router.post("/{handle}")
def poll(caller: Visitor, handle: Handle, card: bool = False):
    result = bill_jobs.poll(caller, handle)
    if isinstance(result, dict):
        return ok(result)
    try:
        records = statement_pdf.extracted(*result)
        return ok(review(caller, records, job=handle, card=card))
    except Problem as error:
        return failure("statement_" + str(error), 422)


@router.delete("/{handle}")
def cancel(caller: Visitor, handle: Handle):
    bill_jobs.discard(caller, handle)
    return ok(None)
