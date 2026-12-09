"""Configuratieflow. Home Assistant vindt WarmteBaas vanzelf via zeroconf (`_warmtebaas._tcp`), of je vult het adres in. Koppelen gaat met een koppelcode uit het
dashboard (Instellingen, Configuratie, Home Assistant): WarmteBaas wisselt die één keer in voor een eigen token met de rechten 'control' en 'sensor_push'. Daarna wordt
de verbinding met leesverzoeken gecontroleerd (/whoami en /status); er wordt niets in de regeling gewijzigd. In de opties kies je welke sensoren WarmteBaas mag gebruiken
(D-177)."""

from __future__ import annotations

import ipaddress
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .client import (
    WarmteBaasApiError, WarmteBaasAuthError, WarmteBaasClient, WarmteBaasConnectionError, WarmteBaasError, WarmteBaasPairingError, claim_pairing, is_local_ip, url_problem,
)
from .const import CONF_CODE, CONF_SHARED, CONF_TOKEN, CONF_URL, DEFAULT_PORT, DOMAIN

SCHEMA_USER = vol.Schema({vol.Required(CONF_URL): str, vol.Required(CONF_CODE): str})
SCHEMA_CODE = vol.Schema({vol.Required(CONF_CODE): str})


def _requester(hass):
    session = async_get_clientsession(hass)

    async def request(method, u, headers, json):
        async with session.request(method, u, headers=headers, json=json, timeout=10, allow_redirects=False) as resp:
            try:
                data = await resp.json(content_type=None)
            except Exception:  # noqa: BLE001
                data = None
            return resp.status, data
    return request


async def _check(request, url: str, token: str) -> dict:
    client = WarmteBaasClient(url, token, request)
    who = await client.whoami()
    if "control" not in who.get("scopes", []):
        raise WarmteBaasAuthError("het token mist het recht 'control' (nodig om doelen te wijzigen)")
    return await client.status()


async def _pair(hass, url: str, code: str) -> tuple[str, dict]:
    request = _requester(hass)
    token = await claim_pairing(url, code, request)
    return token, await _check(request, url, token)


def _discovered_url(info: ZeroconfServiceInfo) -> str | None:
    """Het adres uit de aankondiging: een IPv4-adres op het eigen netwerk heeft de voorkeur (http met een token alleen naar een lokaal ip-adres)."""
    addrs = list(getattr(info, "ip_addresses", None) or []) + [getattr(info, "ip_address", None)]
    port = info.port or DEFAULT_PORT
    for ip in addrs:
        if ip is not None and isinstance(ip, ipaddress.IPv4Address) and is_local_ip(str(ip)):
            return f"http://{ip}:{port}"
    for ip in addrs:
        if ip is not None and is_local_ip(str(ip)):
            return f"http://[{ip}]:{port}"
    return None


def _error_for(exc: Exception) -> str:
    if isinstance(exc, WarmteBaasPairingError):
        return "invalid_code"
    if isinstance(exc, WarmteBaasApiError) and exc.status == 429:
        return "too_many_attempts"
    if isinstance(exc, WarmteBaasAuthError):
        return "invalid_auth"
    if isinstance(exc, WarmteBaasConnectionError):
        return "cannot_connect"
    return "unknown"


class WarmteBaasConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> "WarmteBaasOptionsFlow":
        return WarmteBaasOptionsFlow()

    def __init__(self) -> None:
        super().__init__()
        self._url: str | None = None

    async def _finish(self, url: str, code: str, errors: dict[str, str]) -> ConfigFlowResult | None:
        try:
            token, status = await _pair(self.hass, url, code.strip())
        except WarmteBaasError as exc:
            errors["base"] = _error_for(exc)
            return None
        await self.async_set_unique_id(status["instance_id"])
        self._abort_if_unique_id_configured(updates={CONF_URL: url, CONF_TOKEN: token})
        title = "WarmteBaas (simulatie)" if status.get("simulation") else "WarmteBaas"
        return self.async_create_entry(title=title, data={CONF_URL: url, CONF_TOKEN: token})

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip().rstrip("/")
            problem = url_problem(url)
            if problem:
                errors["base"] = problem                          # de code wordt dan niet eens verstuurd
            else:
                done = await self._finish(url, user_input[CONF_CODE], errors)
                if done is not None:
                    return done
        return self.async_show_form(step_id="user", data_schema=SCHEMA_USER, errors=errors)

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        url = _discovered_url(discovery_info)
        if url is None or url_problem(url):
            return self.async_abort(reason="not_local")
        self._async_abort_entries_match({CONF_URL: url})
        self._url = url
        self.context["title_placeholders"] = {"url": url}
        return await self.async_step_pair()

    async def async_step_pair(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None and self._url:
            done = await self._finish(self._url, user_input[CONF_CODE], errors)
            if done is not None:
                return done
        return self.async_show_form(step_id="pair", data_schema=SCHEMA_CODE, errors=errors, description_placeholders={"url": self._url or ""})

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            try:
                token, _ = await _pair(self.hass, entry.data[CONF_URL], user_input[CONF_CODE].strip())
            except WarmteBaasError as exc:
                errors["base"] = _error_for(exc)
            else:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_TOKEN: token})
        return self.async_show_form(step_id="reauth_confirm", data_schema=SCHEMA_CODE, errors=errors)


class WarmteBaasOptionsFlow(OptionsFlow):
    """D-177: welke temperatuur- en vochtsensoren WarmteBaas mag gebruiken. Welke ruimte een sensor meet, kies je daarna in het dashboard van WarmteBaas."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={CONF_SHARED: list(user_input.get(CONF_SHARED) or [])})
        current = list((self.config_entry.options or {}).get(CONF_SHARED) or [])
        schema = vol.Schema({vol.Optional(CONF_SHARED, default=current): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class=["temperature", "humidity"], multiple=True))})
        return self.async_show_form(step_id="init", data_schema=schema)
