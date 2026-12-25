"""Signing up, in and out, and deleting everything. The app works without any of it."""
from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.caller import Anyone, Caller, forget_token, keep_token
from app.errors import ApiError
from app.limits import count_sign_up, counting_wrong_passwords
from app.views import ok

router = APIRouter(prefix="/api")
PASSWORD_BYTES = range(8, 73)  # Supabase reads no more than 72


def _password(text: str) -> str:
    if len(text.encode()) not in PASSWORD_BYTES:
        raise ValueError("length")
    return text


class Login(BaseModel):
    """Neither field appears when it is printed.

    Only ASCII emails, in lower case: other letters could reach the same account under several spellings,
    each with its own limit.
    """
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254,
                                            pattern=r"^[!-?A-~]+@[!-?A-~]+\.[!-?A-~]+$"),
                     AfterValidator(str.lower), Field(repr=False)]
    password: Annotated[str, AfterValidator(_password), Field(repr=False)]


def _enter(caller: Caller, response: Response, account: str) -> dict:
    keep_token(response, caller, caller.store.sign_in(account, caller.token))
    return ok(None)


# Both read JSON only. Another site cannot send that without permission, which this app never gives.
# Waiting for Supabase holds a thread, so it needs one of the places for slow work.

@router.post("/sign-up")
def sign_up(request: Request, caller: Anyone, response: Response, login: Login):
    if caller.supabase is None:
        raise ApiError("not_found")
    with request.app.state.work.one("login", login.email):
        count_sign_up(caller, login.email)
        account = caller.supabase.sign_up(login.email, login.password)
    return _enter(caller, response, account)


@router.post("/sign-in")
def sign_in(request: Request, caller: Anyone, response: Response, login: Login):
    if caller.supabase is None:
        raise ApiError("not_found")
    with request.app.state.work.one("login", login.email), counting_wrong_passwords(caller, login.email):
        account = caller.supabase.sign_in(login.email, login.password)
    return _enter(caller, response, account)


@router.post("/sign-out")
def sign_out(caller: Anyone, response: Response):
    """Does nothing for a browser without an account, because its list could never be opened again."""
    if caller.signed_in:
        caller.store.sign_out(caller.token)
        forget_token(response, caller)
    return ok(None)


@router.post("/sign-out-everywhere")
def sign_out_everywhere(caller: Anyone, response: Response):
    """For a lost phone. Ends every browser signed in to this account, this one too."""
    if caller.signed_in:
        caller.store.sign_out_everywhere(caller.account)
        forget_token(response, caller)
    return ok(None)


@router.delete("/me")
def delete_me(caller: Anyone, response: Response):
    if caller.list_id is None and not caller.signed_in:
        raise ApiError("no_visitor")
    caller.store.forget(caller.list_id, caller.account)
    forget_token(response, caller)
    return ok(None)
