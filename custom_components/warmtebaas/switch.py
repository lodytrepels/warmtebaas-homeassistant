"""Pauze/vakantie: expliciet aan of uit (geen toggle)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import WarmteBaasError
from .entity import WarmteBaasHubEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([WarmteBaasPause(entry.runtime_data.coordinator)])


class WarmteBaasPause(WarmteBaasHubEntity, SwitchEntity):
    _attr_translation_key = "pause"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "pause")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data["system"]["pause"]["requested"])

    @property
    def extra_state_attributes(self):
        p = self.coordinator.data["system"]["pause"]
        return {"status": p["status"], "waiting_for": p["waiting_for"], "since": p["since"]}

    async def _set(self, active: bool) -> None:
        try:
            await self.coordinator.client.set_pause(active)
        except WarmteBaasError as exc:
            raise HomeAssistantError(str(exc)) from exc
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
