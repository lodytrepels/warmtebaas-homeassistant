"""Basisentiteiten: stabiele unique_id's op basis van de WarmteBaas-instantie en room_id (niet van de naam)."""

from __future__ import annotations

from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import WarmteBaasCoordinator


class WarmteBaasHubEntity(CoordinatorEntity[WarmteBaasCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: WarmteBaasCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{coordinator.instance_id}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.instance_id)}, name="WarmteBaas", manufacturer="WarmteBaas",
                                            model="Regelaar (simulatie)" if coordinator.data.get("simulation") else "Regelaar")


class WarmteBaasRoomEntity(CoordinatorEntity[WarmteBaasCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: WarmteBaasCoordinator, room_id: str, key: str) -> None:
        super().__init__(coordinator)
        self._room_id = room_id
        self._attr_unique_id = f"{coordinator.instance_id}_{room_id}_{key}"
        room = coordinator.room(room_id) or {}
        # De naam komt alleen als beginwaarde uit WarmteBaas; door de gebruiker aangepaste namen en entity_id's blijven in HA gerespecteerd.
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, f"{coordinator.instance_id}_{room_id}")}, name=room.get("name", room_id),
                                            manufacturer="WarmteBaas", model="Ruimte", via_device=(DOMAIN, coordinator.instance_id))

    @property
    def room(self) -> dict | None:
        return self.coordinator.room(self._room_id)

    @property
    def available(self) -> bool:
        return super().available and self.room is not None
