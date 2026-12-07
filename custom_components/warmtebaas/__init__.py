"""WarmteBaas: Home Assistant-integratie (bedieningsclient van de WarmteBaas-regelaar; geen eigen thermostaatlogica)."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import WarmteBaasClient, url_problem
from .const import CONF_TOKEN, CONF_URL
from .coordinator import WarmteBaasCoordinator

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
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WarmteBaasConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
