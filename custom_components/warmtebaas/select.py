"""Centrale modusvoorkeur: Automatisch / Verwarmen / Koelen."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import mapping
from .client import WarmteBaasApiError, WarmteBaasError
from .entity import WarmteBaasHubEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([WarmteBaasModePreference(entry.runtime_data.coordinator)])


class WarmteBaasModePreference(WarmteBaasHubEntity, SelectEntity):
    _attr_translation_key = "mode_preference"
    _attr_options = mapping.PREFERENCES

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "mode_preference")

    @property
    def current_option(self) -> str | None:
        return self.coordinator.data["system"]["preference"]

    @property
    def extra_state_attributes(self):
        return mapping.system_attributes(self.coordinator.data)

    async def async_select_option(self, option: str) -> None:
        try:
            await self.coordinator.client.set_preference(option)
        except WarmteBaasApiError as exc:
            raise ServiceValidationError(str(exc)) from exc
        except WarmteBaasError as exc:
            raise HomeAssistantError(str(exc)) from exc
        await self.coordinator.async_request_refresh()
