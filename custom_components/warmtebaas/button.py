"""Per ruimte een knop 'Hervat programma' (wist tijdelijk doel en aan/uit)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import WarmteBaasError
from .entity import WarmteBaasRoomEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    c = entry.runtime_data.coordinator
    async_add_entities(WarmteBaasResume(c, r["room_id"]) for r in c.data["rooms"])


class WarmteBaasResume(WarmteBaasRoomEntity, ButtonEntity):
    _attr_translation_key = "resume_program"

    def __init__(self, coordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "resume")

    async def async_press(self) -> None:
        try:
            await self.coordinator.client.resume(self._room_id)
        except WarmteBaasError as exc:
            raise HomeAssistantError(str(exc)) from exc
        await self.coordinator.async_request_refresh()
