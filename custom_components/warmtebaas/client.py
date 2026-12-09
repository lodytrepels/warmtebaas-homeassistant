"""HTTP-client voor de WarmteBaas-API (/api/v1). Bevat GEEN Home Assistant-imports en praat uitsluitend met WarmteBaas
(nooit met Dingtian, MQTT of DeWarmte). Het eigenlijke transport (aiohttp in HA, httpx in tests) wordt als `request`-functie ingegeven.

Elke wijziging krijgt een nieuwe Idempotency-Key. Er is geen wachtrij en geen automatische herhaling van opdrachten."""

from __future__ import annotations

import ipaddress
import uuid
from typing import Any, Awaitable, Callable
from urllib.parse import quote, urlsplit

# request(method, url, headers, json) -> (status, json_or_None); gooit OSError/TimeoutError bij verbindingsproblemen
Request = Callable[[str, str, dict[str, str], Any], Awaitable[tuple[int, Any]]]


class WarmteBaasError(Exception):
    pass


class WarmteBaasConnectionError(WarmteBaasError):
    """WarmteBaas onbereikbaar: entiteiten worden 'unavailable'."""


class WarmteBaasAuthError(WarmteBaasError):
    """Token ongeldig, ingetrokken of zonder het vereiste recht."""


class WarmteBaasPairingError(WarmteBaasError):
    """Koppelcode onjuist, al gebruikt of verlopen."""


class WarmteBaasApiError(WarmteBaasError):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code = status, code


def url_problem(url: str) -> str | None:
    """None als de base-URL veilig genoeg is; anders een foutcode voor de configuratieflow. Het token gaat bij elk verzoek mee: onversleuteld http alleen naar een
    ip-adres op het eigen netwerk (de Pi heeft geen TLS); een naam (ook .local) of een openbaar adres vraagt https."""
    u = urlsplit(url or "")
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password or u.query or u.fragment:
        return "invalid_url"
    if u.scheme == "http" and not is_local_ip(u.hostname):
        return "insecure_url"
    return None


async def claim_pairing(base_url: str, code: str, request: Request, name: str = "Home Assistant") -> str:
    """Wisselt een koppelcode uit het dashboard in voor een eigen token (de rechten 'control' en 'sensor_push'). De code werkt één keer en is tien minuten geldig."""
    headers = {"Accept": "application/json", "X-WarmteBaas-Client": "homeassistant"}       # zonder token vraagt WarmteBaas deze kop (CSRF-bescherming)
    try:
        status, data = await request("POST", base_url.rstrip("/") + "/api/v1/pairing/claim", headers, {"code": code, "name": name})
    except (OSError, TimeoutError) as exc:
        raise WarmteBaasConnectionError(f"WarmteBaas niet bereikbaar: {exc.__class__.__name__}") from None
    if status == 201 and isinstance(data, dict) and isinstance(data.get("token"), str):
        return data["token"]
    err = (data or {}).get("error", {}) if isinstance(data, dict) else {}
    if status in (401, 422):
        raise WarmteBaasPairingError(err.get("message", "koppelcode onjuist of verlopen"))
    if status >= 500 or status == 0:
        raise WarmteBaasConnectionError(f"WarmteBaas gaf HTTP {status}")
    raise WarmteBaasApiError(status, err.get("code", "error"), err.get("message", f"HTTP {status}"))


def is_local_ip(host: str) -> bool:
    try:
        ip = ipaddress.ip_address((host or "").split("%", 1)[0])
    except ValueError:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip               # een IPv4-adres in IPv6-jasje (::ffff:a.b.c.d) telt als dat IPv4-adres (ook op Python 3.11)
    return (ip.is_private or ip.is_loopback) and not (ip.is_unspecified or ip.is_multicast)


def _seg(value: str) -> str:
    """Eén padsegment (bv. een room_id), volledig gecodeerd: geen / of .. dat de route verandert."""
    return quote(str(value), safe="")


class WarmteBaasClient:
    def __init__(self, base_url: str, token: str, request: Request) -> None:
        self._base = base_url.rstrip("/") + "/api/v1"
        self._token = token
        self._request = request

    async def _call(self, method: str, path: str, body: Any = None, *, mutate: bool = False) -> Any:
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        if mutate:
            headers["Idempotency-Key"] = uuid.uuid4().hex
            headers["X-WarmteBaas-Client"] = "homeassistant"
        try:
            status, data = await self._request(method, self._base + path, headers, body)
        except (OSError, TimeoutError) as exc:
            raise WarmteBaasConnectionError(f"WarmteBaas niet bereikbaar: {exc.__class__.__name__}") from None
        if status in (401, 403):
            msg = (data or {}).get("error", {}).get("message", "niet toegestaan") if isinstance(data, dict) else "niet toegestaan"
            raise WarmteBaasAuthError(msg)
        if status >= 500 or status == 0:
            raise WarmteBaasConnectionError(f"WarmteBaas gaf HTTP {status}")
        if status >= 400:
            err = (data or {}).get("error", {}) if isinstance(data, dict) else {}
            raise WarmteBaasApiError(status, err.get("code", "error"), err.get("message", f"HTTP {status}"))
        return data

    # --- lezen (valideren van de verbinding wijzigt niets) -----------------------------------------------------------------
    async def whoami(self) -> dict:
        return await self._call("GET", "/whoami")

    async def status(self) -> dict:
        return await self._call("GET", "/status")

    async def overview(self) -> dict:
        return await self._call("GET", "/overview")

    # --- bediening: altijd via WarmteBaas, die de domeinregels toepast --------------------------------------------------------------
    async def set_target(self, room_id: str, target: float) -> dict:
        return await self._call("PUT", f"/rooms/{_seg(room_id)}/target", {"target": float(target)}, mutate=True)

    async def resume(self, room_id: str) -> dict:
        return await self._call("POST", f"/rooms/{_seg(room_id)}/resume", None, mutate=True)

    async def set_preference(self, preference: str) -> dict:
        return await self._call("PUT", "/mode", {"preference": preference}, mutate=True)

    async def set_pause(self, active: bool) -> dict:
        return await self._call("PUT", "/pause", {"active": bool(active)}, mutate=True)

    # --- sensoren delen (D-177): alleen metingen aanleveren (recht 'sensor_push') ----------------------------------------------------------------
    async def push_readings(self, readings: list[dict]) -> dict:
        return await self._call("POST", "/homeassistant/readings", {"readings": readings}, mutate=True)
