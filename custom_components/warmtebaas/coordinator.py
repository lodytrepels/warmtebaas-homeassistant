"""Coördinator: haalt periodiek de AUTORITATIEVE WarmteBaas-toestand op. Bij uitval worden entiteiten 'unavailable'; bij herstel volgt
simpelweg de nieuwe servertoestand. Er worden geen lokale wensen onthouden of opnieuw geschreven."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import WarmteBaasAuthError, WarmteBaasClient, WarmteBaasConnectionError, WarmteBaasError
from .const import DOMAIN, SCAN_INTERVAL_SECONDS


class WarmteBaasCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: WarmteBaasClient) -> None:
        super().__init__(hass, logger=__import__("logging").getLogger(__name__), name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS))
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.overview()
        except WarmteBaasAuthError as exc:
            raise ConfigEntryAuthFailed(str(exc)) from exc
        except WarmteBaasConnectionError as exc:
            raise UpdateFailed(str(exc)) from exc
        except WarmteBaasError as exc:
            raise UpdateFailed(str(exc)) from exc

    @property
    def instance_id(self) -> str:
        return self.data["instance_id"]

    def room(self, room_id: str) -> dict | None:
        for r in (self.data or {}).get("rooms", []):
            if r["room_id"] == room_id:
                return r
        return None
