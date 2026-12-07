"""Climate-entiteit per ruimte. Doel wijzigen = tijdelijke instelling in WarmteBaas. De systeemmodus wordt hier NIET gewisseld."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACAction, HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import mapping
from .client import WarmteBaasApiError, WarmteBaasError
from .const import MAX_TEMP, MIN_TEMP, TARGET_STEP
from .entity import WarmteBaasRoomEntity

_MODE = {"heat": HVACMode.HEAT, "cool": HVACMode.COOL, "off": HVACMode.OFF}
_ACTION = {"heating": HVACAction.HEATING, "cooling": HVACAction.COOLING, "idle": HVACAction.IDLE, "off": HVACAction.OFF}


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(WarmteBaasRoomClimate(coordinator, r["room_id"]) for r in coordinator.data["rooms"])


class WarmteBaasRoomClimate(WarmteBaasRoomEntity, ClimateEntity):
    _attr_name = None                                  # de entiteit heet naar het apparaat (de ruimte)
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_min_temp = MIN_TEMP
    _attr_max_temp = MAX_TEMP
    _attr_target_temperature_step = TARGET_STEP

    def __init__(self, coordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "climate")

    @property
    def _system(self) -> dict:
        return self.coordinator.data["system"]

    @property
    def hvac_modes(self) -> list[HVACMode]:
        return [_MODE[m] for m in mapping.hvac_modes(self._system)]

    @property
    def hvac_mode(self) -> HVACMode:
        return _MODE[mapping.hvac_mode(self._system)]

    @property
    def hvac_action(self) -> HVACAction | None:
        room = self.room
        return _ACTION[mapping.hvac_action(self._system, room)] if room else None

    @property
    def native_current_temperature(self) -> float | None:
        room = self.room
        return mapping.current_temperature(room) if room else None

    @property
    def native_target_temperature(self) -> float | None:
        room = self.room
        return mapping.target_temperature(room) if room else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        room = self.room
        return mapping.room_attributes(self._system, room) if room else None

    async def async_set_temperature(self, **kwargs: Any) -> None:
        target = kwargs.get(ATTR_TEMPERATURE)
        if target is None:
            return
        try:
            await self.coordinator.client.set_target(self._room_id, float(target))
        except WarmteBaasApiError as exc:
            raise ServiceValidationError(str(exc)) from exc
        except WarmteBaasError as exc:
            raise HomeAssistantError(str(exc)) from exc
        await self.coordinator.async_request_refresh()   # servertoestand ophalen; niets onthouden of herhalen

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        raise ServiceValidationError("De systeemmodus (verwarmen/koelen) wordt centraal bediend via 'WarmteBaas modusvoorkeur'; een ruimte kan hem niet wisselen.")
