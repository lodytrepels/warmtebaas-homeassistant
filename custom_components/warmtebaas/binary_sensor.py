"""Diagnose: deze WarmteBaas-instantie is een SIMULATIE (geen echte apparaataansturing)."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import WarmteBaasHubEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([WarmteBaasSimulation(entry.runtime_data.coordinator)])


class WarmteBaasSimulation(WarmteBaasHubEntity, BinarySensorEntity):
    _attr_translation_key = "simulation"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "simulation")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.get("simulation"))
