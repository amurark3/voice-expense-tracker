"""Daily limits per visitor, per network and for everyone."""
import hashlib
import hmac
import ipaddress
from contextlib import contextmanager

from app.errors import ApiError
from app.usage import _count


def _ip(text: str):
    """The address, with or without a port, or None."""
    text = text.strip()
    if text.startswith("["):
        text = text[1:].partition("]")[0]
    elif text.count(":") == 1:
        text = text.partition(":")[0]
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return None
    return getattr(ip, "ipv4_mapped", None) or ip


def client_network(request, trust_proxy: bool) -> str:
    """One IPv4 address, or the /64 block an IPv6 customer gets."""
    direct = request.client.host if request.client else ""
    # Our proxy adds the last address. Anything before it was sent by the client and may be made up.
    forwarded = ",".join(request.headers.getlist("x-forwarded-for")).split(",")[-1] if trust_proxy else ""
    ip = _ip(forwarded) or _ip(direct)
    if ip is None:
        return direct
    return str(ip) if ip.version == 4 else str(ipaddress.ip_network((int(ip), 64), strict=False))


def _hidden(caller, *names: str) -> list[str]:
    """Hashes that nobody can undo once the key of the day is deleted."""
    key = caller.store.daily_key(caller.today)
    return [hmac.new(key, name.encode(), hashlib.sha256).hexdigest() for name in names]


def _network_key(caller) -> str:
    return _hidden(caller, caller.network)[0]


def _use(caller, limits: list[tuple[str, str, int]], request: str | None = None) -> None:
    if not caller.store.use_all(limits, caller.today, request):
        raise ApiError("limit")


def _request(caller, request_id: str) -> str:
    return f"{caller.list_id}:{request_id}"


def count(caller, kind: str, per_day: int, request_id: str | None = None) -> None:
    """Counts one use of something that costs credits, or refuses it. Each kind is counted apart."""
    _use(caller, [(kind, str(caller.list_id), per_day),
                  (f"{kind}.network", _network_key(caller), caller.settings.network_per_day),
                  (f"{kind}.global", "", caller.settings.global_per_day)],
         _request(caller, request_id) if request_id else None)


def allow_retry(caller, request_id: str) -> None:
    caller.store.allow_retry(_request(caller, request_id), caller.today)


def count_by_hand(caller, kind: str, per_day: int) -> None:
    """Costs no credits, so only the visitor's own number matters."""
    _use(caller, [(kind, str(caller.list_id), per_day)])


def count_with(db, caller, kind: str, per_day: int) -> None:
    """The same inside the change itself: a change that fails or is refused is not counted."""
    if _count(db, caller.today, (kind, str(caller.list_id)))[0] > per_day:
        raise ApiError("limit")


def count_new_visitor(caller) -> None:
    _use(caller, [("visitor.network", _network_key(caller), caller.settings.network_per_day),
                  ("visitor.global", "", caller.settings.new_visitors_per_day)])


def _count_try(caller, email: str, *more: tuple[str, str, int]) -> None:
    """Slows down guessing, both of one person's password and of many people's from one place."""
    network, here = _hidden(caller, f"network {caller.network}", f"email {email} from {caller.network}")
    settings = caller.settings
    _use(caller, [("login.network", f"{_quarter(caller)} {network}", settings.logins_per_network),
                  ("login.network.day", network, settings.network_per_day),
                  ("login.email", f"{_quarter(caller)} {here}", settings.logins_per_email),
                  ("login.email.day", here, settings.logins_per_email_a_day), *more])


def _quarter(caller) -> str:
    return f"{caller.now.hour}:{caller.now.minute // 15}"


def count_sign_up(caller, email: str) -> None:
    """Supabase allows only a few for the whole app, so one network must not use them all."""
    [network] = _hidden(caller, f"network {caller.network}")
    _count_try(caller, email, ("sign_up.network", f"{_quarter(caller)} {network}", caller.settings.sign_ups_per_network))


@contextmanager
def counting_wrong_passwords(caller, email: str):
    """Counted before the check, so that parallel guesses cannot pass, and given back unless the password was wrong."""
    [person] = _hidden(caller, f"email {email}")
    _count_try(caller, email, ("login.wrong", person, caller.settings.wrong_passwords_per_email_a_day))
    wrong = False
    try:
        yield
    except ApiError as error:
        wrong = error.code == "bad_login"
        raise
    finally:
        if not wrong:
            caller.store.give_back("login.wrong", person, caller.today)
