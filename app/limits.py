"""Daily limits per visitor, per network and for everyone."""
import hashlib
import hmac
import ipaddress

from app.errors import ApiError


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


def _network_key(caller) -> str:
    key = caller.store.daily_key(caller.today)
    return hmac.new(key, caller.network.encode(), hashlib.sha256).hexdigest()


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


def count_new_visitor(caller) -> None:
    _use(caller, [("visitor.network", _network_key(caller), caller.settings.network_per_day),
                  ("visitor.global", "", caller.settings.new_visitors_per_day)])
