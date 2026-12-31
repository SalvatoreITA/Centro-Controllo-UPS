"""Sensori: alimentazione, valori UPS, blackout e statistiche."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfElectricPotential, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BATTERY,
    CONF_LOAD,
    CONF_VIN,
    CONF_VOUT,
    DOMAIN,
    KEY_BATTERY,
    KEY_BLACKOUT_DURATION,
    KEY_CYCLES_MONTH,
    KEY_CYCLES_TODAY,
    KEY_CYCLES_TOTAL,
    KEY_CYCLES_YEAR,
    KEY_CYCLES_YESTERDAY,
    KEY_LAST_BLACKOUT,
    KEY_LAST_DURATION,
    KEY_LOAD,
    KEY_NOTIFY_LOW,
    KEY_NOTIFY_POWER,
    KEY_POWER,
    KEY_RESET_DATE,
    KEY_RESTORED,
    KEY_SHUTDOWN_ENABLED,
    KEY_SHUTDOWN_LEVEL,
    KEY_VIN,
    KEY_VOUT,
    KEY_WARN_LEVEL,
    POWER_OPTIONS,
)
from .coordinator import format_duration
from .entity import UpsEntity

# chiave entità -> (chiave statistica, icona, state_class)
_CYCLES = {
    KEY_CYCLES_TODAY: ("oggi", "mdi:flash-off", SensorStateClass.TOTAL_INCREASING),
    KEY_CYCLES_YESTERDAY: ("ieri", "mdi:calendar-arrow-left", None),
    KEY_CYCLES_MONTH: ("mese", "mdi:calendar-month", SensorStateClass.TOTAL_INCREASING),
    KEY_CYCLES_YEAR: ("anno", "mdi:calendar", SensorStateClass.TOTAL_INCREASING),
    KEY_CYCLES_TOTAL: ("totale", "mdi:counter", SensorStateClass.TOTAL_INCREASING),
}

# chiave entità -> (conf sensore sorgente, device_class, unità, icona)
_MIRRORS = {
    KEY_BATTERY: (CONF_BATTERY, SensorDeviceClass.BATTERY, PERCENTAGE, None),
    KEY_LOAD: (CONF_LOAD, None, PERCENTAGE, "mdi:gauge"),
    KEY_VIN: (CONF_VIN, SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT, "mdi:transmission-tower-import"),
    KEY_VOUT: (CONF_VOUT, SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT, "mdi:power-socket-eu"),
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    c = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        PowerSensor(c),
        DurationSensor(c, KEY_BLACKOUT_DURATION, "mdi:timer-sand"),
        DurationSensor(c, KEY_LAST_DURATION, "mdi:history"),
        DateSensor(c, KEY_LAST_BLACKOUT, "inizio_blackout", "mdi:flash-alert"),
        DateSensor(c, KEY_RESTORED, "fine_blackout", "mdi:flash"),
        DateSensor(c, KEY_RESET_DATE, "data_reset", "mdi:calendar-refresh"),
    ]
    entities += [
        MirrorSensor(c, key, *spec) for key, spec in _MIRRORS.items() if c.conf(spec[0])
    ]
    entities += [CyclesSensor(c, key, *spec) for key, spec in _CYCLES.items()]
    async_add_entities(entities)


class PowerSensor(UpsEntity, SensorEntity):
    """Alimentazione (Rete / Batteria) + riepilogo completo negli attributi."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = POWER_OPTIONS

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, KEY_POWER, "sensor")

    @property
    def icon(self) -> str:
        return {
            "rete": "mdi:transmission-tower",
            "batteria": "mdi:battery-alert-variant-outline",
        }.get(self.coordinator.power, "mdi:power-plug-off")

    @property
    def native_value(self) -> str:
        return self.coordinator.power

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        c = self.coordinator
        s = c.stats
        active = c.blackout_active
        return {
            "ups": c.device_name,
            "stato_grezzo": c.raw_status,
            "stato_display_blackout": "In Corso" if active else "Ultimo",
            "durata_blackout": format_duration(c.seconds_blackout) if active
            else format_duration(s["durata_ultima"]),
            "data_ultimo_blackout": c.date_text("inizio_blackout"),
            "data_ripristino_energia": c.date_text("fine_blackout"),
            "livello_batteria": c.battery_level,
            "carico_ups": c.read_float(c.conf(CONF_LOAD)),
            "volt_ingresso": c.read_float(c.conf(CONF_VIN)),
            "volt_uscita": c.read_float(c.conf(CONF_VOUT)),
            "soglia_avviso_batteria": c.settings[KEY_WARN_LEVEL],
            "soglia_spegnimento": c.settings[KEY_SHUTDOWN_LEVEL],
            "notifica_energia": c.settings[KEY_NOTIFY_POWER],
            "notifica_batteria_sotto_soglia": c.settings[KEY_NOTIFY_LOW],
            "spegnimento_controllato": c.settings[KEY_SHUTDOWN_ENABLED],
            "blackout_oggi": s["oggi"],
            "blackout_ieri": s["ieri"],
            "blackout_mese": s["mese"],
            "blackout_anno": s["anno"],
            "blackout_totali": s["totale"],
            "data_reset": s["data_reset"],
        }


class MirrorSensor(UpsEntity, SensorEntity):
    """Copia dei valori UPS sul device DomHouse (batteria, carico, tensioni)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, key, conf_key, device_class, unit, icon) -> None:
        super().__init__(coordinator, key, "sensor")
        self._source = coordinator.conf(conf_key)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        if icon:
            self._attr_icon = icon

    @property
    def native_value(self) -> float | None:
        return self.coordinator.read_float(self._source)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"sorgente": self._source}


class DurationSensor(UpsEntity, SensorEntity):
    """Durata blackout in corso / ultimo blackout (minuti)."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, key: str, icon: str) -> None:
        super().__init__(coordinator, key, "sensor")
        self._attr_icon = icon

    def _seconds(self) -> float | None:
        c = self.coordinator
        if self._key == KEY_BLACKOUT_DURATION:
            return c.seconds_blackout if c.blackout_active else 0
        return c.stats["durata_ultima"]

    @property
    def native_value(self) -> int | None:
        sec = self._seconds()
        return None if sec is None else int(sec // 60)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"formattato": format_duration(self._seconds())}


class DateSensor(UpsEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, key: str, stat: str, icon: str) -> None:
        super().__init__(coordinator, key, "sensor")
        self._stat = stat
        self._attr_icon = icon

    @property
    def native_value(self) -> datetime | None:
        iso = self.coordinator.stats[self._stat]
        return dt_util.parse_datetime(iso) if iso else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"formattato": self.coordinator.date_text(self._stat)}


class CyclesSensor(UpsEntity, SensorEntity):
    _attr_native_unit_of_measurement = "blackout"

    def __init__(self, coordinator, key: str, stat: str, icon: str, state_class) -> None:
        super().__init__(coordinator, key, "sensor")
        self._stat = stat
        self._attr_icon = icon
        self._attr_state_class = state_class

    @property
    def native_value(self) -> int:
        return int(self.coordinator.stats[self._stat])
