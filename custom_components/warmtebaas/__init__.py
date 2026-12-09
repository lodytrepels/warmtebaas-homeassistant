"""WarmteBaas: Home Assistant-integratie (bedieningsclient van de WarmteBaas-regelaar; geen eigen thermostaatlogica)."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import WarmteBaasClient, url_problem
from .const import CONF_SHARED, CONF_TOKEN, CONF_URL
from .coordinator import WarmteBaasCoordinator
from .push import RESEND_SECONDS, SensorPusher

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.CLIMATE, Platform.SELECT, Platform.SWITCH, Platform.BUTTON, Platform.SENSOR, Platform.BINARY_SENSOR]


@dataclass
class WarmteBaasRuntimeData:
    client: WarmteBaasClient
    coordinator: WarmteBaasCoordinator


type WarmteBaasConfigEntry = ConfigEntry[WarmteBaasRuntimeData]


async def async_setup_entry(hass: HomeAssistant, entry: WarmteBaasConfigEntry) -> bool:
    session = async_get_clientsession(hass)

    async def request(method: str, url: str, headers: dict, json):
        async with session.request(method, url, headers=headers, json=json, timeout=10, allow_redirects=False) as resp:
            try:
                data = await resp.json(content_type=None)
            except Exception:  # noqa: BLE001 - leeg of geen JSON
                data = None
            return resp.status, data

    if url_problem(entry.data[CONF_URL]):
        _LOGGER.warning("WarmteBaas: het token gaat onversleuteld naar %s; gebruik https of een ip-adres op het eigen netwerk (verwijder de integratie en voeg haar opnieuw toe)",
                        entry.data[CONF_URL])
    client = WarmteBaasClient(entry.data[CONF_URL], entry.data[CONF_TOKEN], request)
    coordinator = WarmteBaasCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()      # bij falen: entry opnieuw proberen; geen oude wensen
    entry.runtime_data = WarmteBaasRuntimeData(client, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    shared = list((getattr(entry, "options", None) or {}).get(CONF_SHARED) or [])
    if shared:
        _share_sensors(hass, entry, client, shared)
    if hasattr(entry, "add_update_listener"):
        entry.async_on_unload(entry.add_update_listener(_reload))          # andere sensoren gekozen: opnieuw opzetten
    return True


async def _reload(hass: HomeAssistant, entry: WarmteBaasConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _share_sensors(hass: HomeAssistant, entry: WarmteBaasConfigEntry, client: WarmteBaasClient, entity_ids: list[str]) -> SensorPusher:
    """D-177: de gekozen sensoren bij elke wijziging en elke 5 minuten naar WarmteBaas sturen."""
    from datetime import timedelta

    from homeassistant.components import persistent_notification
    from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval

    def get_state(eid: str):
        st = hass.states.get(eid)
        if st is None:
            return None
        rep = getattr(st, "last_reported", None) or st.last_updated
        return st.state, dict(st.attributes), rep.isoformat(), st.last_updated.isoformat(), st.attributes.get("friendly_name")

    def auth_problem(msg: str) -> None:
        persistent_notification.async_create(hass, "WarmteBaas weigert de sensormetingen. Maak in het dashboard van WarmteBaas een nieuwe koppelcode (Instellingen, "
                                             "Configuratie, Home Assistant) en koppel opnieuw via de integratie.", title="WarmteBaas: opnieuw koppelen", notification_id="warmtebaas_sensor_push")

    pusher = SensorPusher(entity_ids, get_state, client.push_readings, auth_problem)

    async def changed(event) -> None:
        await pusher.push([event.data["entity_id"]])

    async def every(_now) -> None:
        await pusher.push()

    entry.async_on_unload(async_track_state_change_event(hass, pusher.entity_ids, changed))
    entry.async_on_unload(async_track_time_interval(hass, every, timedelta(seconds=RESEND_SECONDS)))
    hass.async_create_task(pusher.push())
    return pusher


async def async_unload_entry(hass: HomeAssistant, entry: WarmteBaasConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
