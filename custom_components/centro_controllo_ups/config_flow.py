"""Config flow: una voce per ogni UPS."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_BATTERY,
    CONF_NAME,
    CONF_STATUS,
    DOMAIN,
    OPTIONAL_SENSORS,
)

_SENSOR = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))


def _schema(current: dict[str, Any], with_name: bool) -> vol.Schema:
    fields: dict = {}
    if with_name:
        fields[vol.Required(CONF_NAME, default=current.get(CONF_NAME, ""))] = (
            selector.TextSelector()
        )
    fields[vol.Required(CONF_STATUS, default=current.get(CONF_STATUS, vol.UNDEFINED))] = _SENSOR
    fields[vol.Required(CONF_BATTERY, default=current.get(CONF_BATTERY, vol.UNDEFINED))] = _SENSOR
    # opzionali: suggested_value così si possono anche svuotare
    for key in OPTIONAL_SENSORS:
        fields[vol.Optional(key, description={"suggested_value": current.get(key)})] = _SENSOR
    return vol.Schema(fields)


def _validate(data: dict[str, Any]) -> dict[str, str]:
    if data.get(CONF_STATUS) == data.get(CONF_BATTERY):
        return {"base": "stessa_entita"}
    return {}


class UpsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Aggiunge un UPS."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            errors = {CONF_NAME: "nome_vuoto"} if not name else _validate(user_input)
            if not errors:
                await self.async_set_unique_id(slugify(name))
                self._abort_if_unique_id_configured()
                user_input[CONF_NAME] = name
                return self.async_create_entry(title=f"UPS {name}", data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}, with_name=True),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> UpsOptionsFlow:
        return UpsOptionsFlow(config_entry)


class UpsOptionsFlow(config_entries.OptionsFlow):
    """Cambia i sensori di un UPS esistente."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                # i sensori opzionali svuotati vanno salvati come None
                data = {k: user_input.get(k) for k in (CONF_STATUS, CONF_BATTERY, *OPTIONAL_SENSORS)}
                return self.async_create_entry(title="", data=data)

        current = {**self._entry.data, **self._entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(user_input or current, with_name=False),
            errors=errors,
        )
