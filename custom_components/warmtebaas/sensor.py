"""Tapwater (boven, onder, actief doel, vakantiedoel) en systeemmodus; alleen uitlezen."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import mapping
from .entity import WarmteBaasHubEntity

HOT_WATER = [("hot_water_top", "top_c"), ("hot_water_bottom", "bottom_c"), ("hot_water_target", "active_target_c"),
             ("hot_water_vacation_target", "vacation_target_c")]


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    c = entry.runtime_data.coordinator
    ents = [WarmteBaasHotWater(c, key, field) for key, field in HOT_WATER] + [WarmteBaasSystemMode(c)]
    async_add_entities(ents)


class WarmteBaasHotWater(WarmteBaasHubEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, key: str, field: str) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = key
        self._field = field
        if key == "hot_water_vacation_target":
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        return self.coordinator.data["hot_water"].get(self._field)

    @property
    def extra_state_attributes(self):
        hw = self.coordinator.data["hot_water"]
        attrs = {"vacation_active": hw["vacation_active"], "last_command": hw["last_command"], "pending": hw["pending"], "simulation": hw.get("simulated", True)}
        if "writable" in hw:                                   # live: gewenst (lokaal) en apparaat apart; schrijven naar het apparaat kan geblokkeerd zijn
            attrs.update(writable=hw["writable"], desired=hw.get("desired"), outcome=hw.get("outcome"), restore_skipped=hw.get("restore_skipped"))
        return attrs


class WarmteBaasSystemMode(WarmteBaasHubEntity, SensorEntity):
    _attr_translation_key = "system_mode"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["heat", "cool"]

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "system_mode")

    @property
    def native_value(self):
        return self.coordinator.data["system"]["effective_mode"]

    @property
    def extra_state_attributes(self):
        return mapping.system_attributes(self.coordinator.data)
