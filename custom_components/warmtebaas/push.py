"""Sensoren delen met WarmteBaas (D-177). Bevat GEEN Home Assistant-imports: de koppeling met Home Assistant (statuswijzigingen, timer) zit in __init__.py.

De eigenaar kiest in de opties welke temperatuur- en vochtsensoren WarmteBaas mag gebruiken. Bij elke wijziging en elke 5 minuten gaat de actuele stand naar
WarmteBaas, met `last_reported`: het moment waarop de sensor zich bij Home Assistant meldde (ook bij een gelijke waarde). WarmteBaas rekent de leeftijd vanaf dat
moment; dezelfde melding twee keer sturen telt daar niet als nieuwe meting. Er gaat nooit iets anders mee dan sensorstanden; WarmteBaas haalt zelf niets op.
"""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from .client import WarmteBaasAuthError, WarmteBaasError

_LOGGER = logging.getLogger(__name__)
BATCH = 50
RESEND_SECONDS = 300

# get_state(entity_id) -> (state, attributes, last_reported_iso, last_updated_iso, friendly_name) of None
GetState = Callable[[str], "tuple[str, dict, str | None, str | None, str | None] | None"]


def reading_for(entity_id: str, state: str, attributes: dict, last_reported: str | None, last_updated: str | None, name: str | None) -> dict[str, Any] | None:
    """Eén sensorstand als meting voor WarmteBaas; None als het geen bruikbare meting is (unavailable, unknown, geen getal)."""
    if state in (None, "", "unavailable", "unknown"):
        return None
    try:
        float(state)
    except (TypeError, ValueError):
        return None
    return {"entity_id": entity_id, "state": state, "device_class": attributes.get("device_class"), "unit": attributes.get("unit_of_measurement"),
            "last_reported": last_reported or last_updated, "last_updated": last_updated, "name": (name or entity_id)[:60]}


class SensorPusher:
    def __init__(self, entity_ids: list[str], get_state: GetState, send: Callable[[list[dict]], Awaitable[Any]], on_auth_problem: Callable[[str], None] | None = None) -> None:
        self.entity_ids = [e for e in dict.fromkeys(entity_ids) if isinstance(e, str) and e.startswith("sensor.")]
        self._get, self._send, self._on_auth = get_state, send, on_auth_problem
        self.blocked = False                       # het token mist het recht 'sensor_push' (oude koppeling): niet blijven proberen tot opnieuw gekoppeld
        self.sent = 0

    def readings(self, entity_ids: list[str] | None = None) -> list[dict]:
        out = []
        for eid in entity_ids if entity_ids is not None else self.entity_ids:
            if eid not in self.entity_ids:
                continue
            st = self._get(eid)
            if st is None:
                continue
            r = reading_for(eid, *st)
            if r is not None:
                out.append(r)
        return out

    async def push(self, entity_ids: list[str] | None = None) -> int:
        """Stuurt de actuele stand van (een deel van) de gedeelde sensoren. Fouten worden gelogd; er is geen wachtrij (de volgende ronde stuurt opnieuw)."""
        if self.blocked:
            return 0
        rs = self.readings(entity_ids)
        n = 0
        for i in range(0, len(rs), BATCH):
            try:
                await self._send(rs[i:i + BATCH])
            except WarmteBaasAuthError as exc:
                self.blocked = True
                _LOGGER.warning("WarmteBaas weigert de sensormetingen (%s); koppel opnieuw met een nieuwe koppelcode om sensoren te delen", exc)
                if self._on_auth:
                    self._on_auth(str(exc))
                return n
            except WarmteBaasError as exc:
                _LOGGER.debug("sensormetingen niet verstuurd: %s", exc)
                return n
            n += len(rs[i:i + BATCH])
        self.sent += n
        return n
