"""Daily limits per visitor, per network and for everyone."""
import hashlib
import hmac
import ipaddress
from datetime import date

from app.errors import ApiError


def client_address(request, trust_proxy: bool) -> str:
    direct = request.client.host if request.client else ""
    if not trust_proxy:
        return direct
    # Our proxy adds the last address. Anything before it was sent by the client and may be made up.
    return request.headers.get("x-forwarded-for", "").split(",")[-1].strip() or direct


def _network(address: str) -> str:
    """One IPv4 address, or the /64 block an IPv6 customer gets."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return str(ip) if ip.version == 4 else str(ipaddress.ip_network((int(ip), 64), strict=False))


def network_key(store, address: str, day: date) -> str:
    return hmac.new(store.daily_key(day), _network(address).encode(), hashlib.sha256).hexdigest()


def _request(caller, request_id: str | None) -> str | None:
    return f"{caller.list_id}:{request_id}" if request_id else None


def count(caller, kind: str, per_day: int, day: date, request_id: str | None = None) -> None:
    """Counts one use of something that costs credits, or refuses it. Each kind is counted apart."""
    limits = [(kind, str(caller.list_id), per_day),
              (f"{kind}.network", network_key(caller.store, caller.address, day), caller.settings.network_per_day),
              (f"{kind}.global", "", caller.settings.global_per_day)]
    if not caller.store.use_all(limits, day, _request(caller, request_id)):
        raise ApiError("limit")


def count_by_hand(caller, day: date, request_id: str) -> None:
    """Costs no credits, so only the visitor's own number matters."""
    limits = [("by_hand", str(caller.list_id), caller.settings.by_hand_per_day)]
    if not caller.store.use_all(limits, day, _request(caller, request_id)):
        raise ApiError("limit")


def count_new_visitor(settings, store, address: str, day: date) -> None:
    if not store.use("visitor.network", network_key(store, address, day), day, settings.network_per_day):
        raise ApiError("limit")
