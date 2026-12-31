"""Number: soglia avviso batteria e soglia spegnimento controllato."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, KEY_SHUTDOWN_LEVEL, KEY_WARN_LEVEL, LEVEL_MAX, LEVEL_MIN
from .entity import UpsEntity

_ICONS = {KEY_WARN_LEVEL: "mdi:battery-50", KEY_SHUTDOWN_LEVEL: "mdi:battery-10"}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    c = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(LevelNumber(c, key) for key in _ICONS)


class LevelNumber(UpsEntity, NumberEntity):
    _attr_native_min_value = LEVEL_MIN
    _attr_native_max_value = LEVEL_MAX
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key, "number")
        self._attr_icon = _ICONS[key]

    @property
    def native_value(self) -> float:
        return float(self.coordinator.settings[self._key])

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_setting(self._key, int(value))
