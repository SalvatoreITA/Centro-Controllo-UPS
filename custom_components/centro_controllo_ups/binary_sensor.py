"""Binary sensor: blackout in corso, connessione UPS."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, KEY_BLACKOUT_ACTIVE, KEY_CONNECTED
from .entity import UpsEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    c = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([BlackoutSensor(c), ConnectedSensor(c)])


class BlackoutSensor(UpsEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:flash-alert"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, KEY_BLACKOUT_ACTIVE, "binary_sensor")

    @property
    def available(self) -> bool:
        return self.coordinator.connected

    @property
    def is_on(self) -> bool:
        return self.coordinator.blackout_active


class ConnectedSensor(UpsEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, KEY_CONNECTED, "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self.coordinator.connected
