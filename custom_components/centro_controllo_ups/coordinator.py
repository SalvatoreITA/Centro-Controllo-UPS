"""Coordinator del Centro Controllo UPS.

Sulla falsariga di Batterie / Elettrodomestici / Ricarica: un coordinator per
ogni UPS tiene tutta la logica (stato NUT -> rete/batteria -> blackout ->
durate -> statistiche -> soglie -> spegnimento controllato) e PERSISTE su Store
sia le impostazioni regolabili a runtime sia statistiche e timestamp.

Le notifiche non stanno qui: il coordinator lancia l'evento
`centro_controllo_ups_evento` con già dentro titolo, messaggi, canali abilitati
e fascia oraria, e un unico blueprint le smista su push/Google/Alexa.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import (
    CALLBACK_TYPE,
    CoreState,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util, slugify

from .const import (
    CONF_BATTERY,
    CONF_LOAD,
    CONF_NAME,
    CONF_STATUS,
    CONF_VIN,
    CONF_VOUT,
    DEFAULT_SETTINGS,
    DOMAIN,
    EVENT_TYPE_BLACKOUT,
    EVENT_TYPE_LOW,
    EVENT_TYPE_OFFLINE,
    EVENT_TYPE_RESTORED,
    EVENT_TYPE_SHUTDOWN,
    EVENT_UPS,
    KEY_END,
    KEY_NOTIFY_ALEXA,
    KEY_NOTIFY_GOOGLE,
    KEY_NOTIFY_LOW,
    KEY_NOTIFY_POWER,
    KEY_NOTIFY_PUSH,
    KEY_SHUTDOWN_ENABLED,
    KEY_SHUTDOWN_LEVEL,
    KEY_START,
    KEY_WARN_LEVEL,
    POWER_BATTERY,
    POWER_LINE,
    POWER_UNAVAILABLE,
    SHUTDOWN_DELAY_SECONDS,
    STARTUP_NOTIFY_DELAY_SECONDS,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

DATE_FMT = "%d/%m/%Y - %H:%M"

DEFAULT_STATS: dict[str, Any] = {
    "oggi": 0,
    "ieri": 0,
    "mese": 0,
    "anno": 0,
    "totale": 0,
    "giorno": None,  # "YYYY-MM-DD" a cui si riferisce "oggi"
    "mese_rif": None,  # "YYYY-MM"
    "anno_rif": None,  # "YYYY"
    "data_reset": None,  # ISO
    "inizio_blackout": None,  # ISO (data ultimo blackout)
    "fine_blackout": None,  # ISO (data ripristino energia)
    "durata_ultima": None,  # secondi
    "ultimo_stato": None,  # "rete" / "batteria"
}


def parse_status(raw: str | None) -> str | None:
    """Stato NUT -> rete/batteria.

    Accetta lo stato grezzo NUT ("OL", "OB", "OL CHRG", "OB DISCHRG LB"...)
    e quello tradotto ("Online", "On Battery"...).
    """
    if raw is None:
        return None
    s = str(raw).strip().upper()
    if s in ("", STATE_UNKNOWN.upper(), STATE_UNAVAILABLE.upper(), "NONE"):
        return None
    tokens = s.replace(",", " ").split()
    if "OB" in tokens or "ON BATTERY" in s:
        return POWER_BATTERY
    if "OL" in tokens or s.startswith("ONLINE") or "ON LINE" in s:
        return POWER_LINE
    return None


def format_duration(seconds: float | None) -> str | None:
    """Formatta come il pkg originale: '1d 2h 3m' / '2h 3m' / '3 min'."""
    if seconds is None:
        return None
    total_min = max(0, int(seconds // 60))
    days, rem = divmod(total_min, 1440)
    hours, minutes = divmod(rem, 60)
    if days:
        return f"{days}d {hours}h {minutes}m"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes} min"


def format_duration_spoken(seconds: float | None) -> str:
    """Versione leggibile dal TTS: '1 ora e 5 minuti'."""
    if seconds is None:
        return "durata sconosciuta"
    total_min = max(0, int(seconds // 60))
    days, rem = divmod(total_min, 1440)
    hours, minutes = divmod(rem, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days} {'giorno' if days == 1 else 'giorni'}")
    if hours:
        parts.append(f"{hours} {'ora' if hours == 1 else 'ore'}")
    if minutes or not parts:
        parts.append(f"{minutes} {'minuto' if minutes == 1 else 'minuti'}")
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " e " + parts[-1]


class UpsCoordinator(DataUpdateCoordinator[None]):
    """Logica e stato di UN UPS."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN}_{entry.entry_id}"
        )
        self.entry = entry
        self.entry_id = entry.entry_id
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.settings: dict[str, Any] = dict(DEFAULT_SETTINGS)
        self.stats: dict[str, Any] = dict(DEFAULT_STATS)

        self._power: str | None = None  # None = UPS non raggiungibile
        self._offline_notified = False
        self._warn_latched = False
        self._shutdown_latched = False
        self._shutdown_timer: CALLBACK_TYPE | None = None
        self._startup_timer: CALLBACK_TYPE | None = None
        self._unsubs: list[CALLBACK_TYPE] = []

    # ------------------------------------------------------------------ config
    @property
    def device_name(self) -> str:
        return self.entry.data[CONF_NAME]

    @property
    def slug(self) -> str:
        return slugify(self.device_name)

    def conf(self, key: str) -> Any:
        return self.entry.options.get(key, self.entry.data.get(key)) or None

    @property
    def status_entity(self) -> str:
        return self.conf(CONF_STATUS)

    @property
    def battery_entity(self) -> str:
        return self.conf(CONF_BATTERY)

    # ------------------------------------------------------------------ setup
    async def async_setup(self) -> None:
        stored = await self._store.async_load() or {}
        self.settings.update(stored.get("settings", {}))
        self.stats.update(stored.get("stats", {}))
        if self.stats["data_reset"] is None:
            self.stats["data_reset"] = dt_util.now().isoformat()
        self._rollover(dt_util.now())

        # Stato iniziale (gestisce cambi avvenuti a HA spento, es. dopo
        # uno spegnimento controllato: al riavvio arriva "Energia ripristinata")
        self._power = self._read_power()
        last = self.stats.get("ultimo_stato")
        if self._power is not None and last is not None and self._power != last:
            self._apply_transition(self._power)
        if self._power is not None:
            self.stats["ultimo_stato"] = self._power

        # Le soglie scattano solo sul fronte (come i trigger template del pkg):
        # all'avvio non parte nulla.
        self._warn_latched, self._shutdown_latched = self._threshold_conditions()

        watched = [e for e in (self.status_entity, self.battery_entity) if e]
        self._unsubs.append(
            async_track_state_change_event(self.hass, watched, self._on_change)
        )
        mirrors = [self.conf(k) for k in (CONF_LOAD, CONF_VIN, CONF_VOUT)]
        mirrors = [e for e in mirrors if e]
        if mirrors:
            self._unsubs.append(
                async_track_state_change_event(self.hass, mirrors, self._on_mirror)
            )
        self._unsubs.append(
            async_track_time_change(self.hass, self._on_midnight, hour=0, minute=0, second=0)
        )
        self._unsubs.append(
            async_track_time_interval(self.hass, self._on_tick, timedelta(minutes=1))
        )
        self._save()

    async def async_shutdown(self) -> None:
        self._cancel_shutdown_timer()
        self._cancel_startup_timer()
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        await self._store.async_save(self._data_to_save())
        await super().async_shutdown()

    async def _async_update_data(self) -> None:
        return None

    # ------------------------------------------------------------- persistenza
    def _data_to_save(self) -> dict[str, Any]:
        return {"settings": self.settings, "stats": self.stats}

    @callback
    def _save(self) -> None:
        self._store.async_delay_save(self._data_to_save, 1)

    @callback
    def _publish(self) -> None:
        self._save()
        self.async_update_listeners()

    async def async_set_setting(self, key: str, value: Any) -> None:
        self.settings[key] = value
        self._publish()

    # ------------------------------------------------------------ letture HA
    def _read_power(self) -> str | None:
        state = self.hass.states.get(self.status_entity)
        return parse_status(state.state if state else None)

    def read_float(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if state is None:
            return None
        try:
            return float(state.state)
        except (TypeError, ValueError):
            return None

    @property
    def battery_level(self) -> float | None:
        return self.read_float(self.battery_entity)

    @property
    def power(self) -> str:
        return self._power or POWER_UNAVAILABLE

    @property
    def connected(self) -> bool:
        return self._power is not None

    @property
    def blackout_active(self) -> bool:
        return self._power == POWER_BATTERY

    @property
    def raw_status(self) -> str | None:
        state = self.hass.states.get(self.status_entity)
        return state.state if state else None

    def _since(self, key: str) -> float | None:
        iso = self.stats.get(key)
        start = dt_util.parse_datetime(iso) if iso else None
        return (dt_util.now() - start).total_seconds() if start else None

    @property
    def seconds_blackout(self) -> float | None:
        return self._since("inizio_blackout") if self.blackout_active else None

    def date_text(self, key: str) -> str | None:
        iso = self.stats.get(key)
        dt = dt_util.parse_datetime(iso) if iso else None
        return dt_util.as_local(dt).strftime(DATE_FMT) if dt else None

    @property
    def in_time_window(self) -> bool:
        now = dt_util.now().time()
        start = time.fromisoformat(self.settings[KEY_START])
        end = time.fromisoformat(self.settings[KEY_END])
        if start == end:
            return True
        if start < end:
            return start <= now < end
        return now >= start or now < end  # fascia a cavallo della mezzanotte

    # ------------------------------------------------------------ listener
    @callback
    def _on_change(self, event: Event[EventStateChangedData]) -> None:
        if event.data["entity_id"] == self.status_entity:
            self._handle_status()
        self._evaluate()
        self._publish()

    @callback
    def _on_mirror(self, event: Event[EventStateChangedData]) -> None:
        self.async_update_listeners()

    @callback
    def _on_tick(self, _now: datetime) -> None:
        self.async_update_listeners()

    @callback
    def _on_midnight(self, now: datetime) -> None:
        self._rollover(now)
        self._publish()

    # ------------------------------------------------------------ logica
    @callback
    def _handle_status(self) -> None:
        new = self._read_power()
        if new is None:
            # UPS non raggiungibile (NUT unknown/unavailable)
            if self._power is not None and not self._offline_notified:
                self._offline_notified = True
                self._fire(EVENT_TYPE_OFFLINE, self.settings[KEY_NOTIFY_POWER])
            self._power = None
            self._cancel_shutdown_timer()
            return

        self._offline_notified = False
        last = self.stats.get("ultimo_stato")
        self._power = new
        if last is not None and new != last:
            self._apply_transition(new)
        elif last is None and new == POWER_BATTERY:
            # prima lettura in assoluto già a batteria: parte il cronometro
            self.stats["inizio_blackout"] = dt_util.now().isoformat()
        self.stats["ultimo_stato"] = new

    @callback
    def _apply_transition(self, new: str) -> None:
        now = dt_util.now()
        if new == POWER_BATTERY:  # rete -> batteria: inizio blackout
            self.stats["inizio_blackout"] = now.isoformat()
            self._rollover(now)
            for key in ("oggi", "mese", "anno", "totale"):
                self.stats[key] += 1
            kind = EVENT_TYPE_BLACKOUT
        else:  # batteria -> rete: fine blackout
            self._cancel_shutdown_timer()
            dur = self._since("inizio_blackout")
            self.stats["durata_ultima"] = int(dur) if dur is not None else None
            self.stats["fine_blackout"] = now.isoformat()
            kind = EVENT_TYPE_RESTORED

        enabled = bool(self.settings[KEY_NOTIFY_POWER])
        if self.hass.state is CoreState.running and self._startup_timer is None:
            self._fire(kind, enabled)
        else:
            self._fire_after_start(kind, enabled)

    @callback
    def _fire_after_start(self, kind: str, enabled: bool) -> None:
        """All'avvio aspetta che HA (notify, automazioni) sia pronto.

        Vale anche se il sensore NUT arriva dopo, a Home Assistant ancora in
        avvio. Se lo stato cambia di nuovo nell'attesa parte solo l'ultimo.
        """
        self._cancel_startup_timer()

        @callback
        def _send(_now: datetime) -> None:
            self._startup_timer = None
            self._fire(kind, enabled)

        @callback
        def _started(hass: HomeAssistant) -> None:
            self._startup_timer = async_call_later(
                hass, STARTUP_NOTIFY_DELAY_SECONDS, _send
            )

        unsub = async_at_started(self.hass, _started)
        if self._startup_timer is None:
            self._startup_timer = unsub

    @callback
    def _cancel_startup_timer(self) -> None:
        if self._startup_timer is not None:
            self._startup_timer()
            self._startup_timer = None

    def _threshold_conditions(self) -> tuple[bool, bool]:
        level = self.battery_level
        if level is None:
            return False, False
        warn = level < self.settings[KEY_WARN_LEVEL]
        # lo spegnimento richiede di essere davvero a batteria
        shutdown = self.blackout_active and level < self.settings[KEY_SHUTDOWN_LEVEL]
        return warn, shutdown

    @callback
    def _evaluate(self) -> None:
        warn, shutdown = self._threshold_conditions()
        if warn and not self._warn_latched:
            self._fire(EVENT_TYPE_LOW, self.settings[KEY_NOTIFY_LOW])
        if shutdown and not self._shutdown_latched and self.settings[KEY_SHUTDOWN_ENABLED]:
            self._fire(EVENT_TYPE_SHUTDOWN, True)
            self._cancel_shutdown_timer()
            self._shutdown_timer = async_call_later(
                self.hass, SHUTDOWN_DELAY_SECONDS, self._async_do_shutdown
            )
        self._warn_latched = warn
        self._shutdown_latched = shutdown

    @callback
    def _cancel_shutdown_timer(self) -> None:
        if self._shutdown_timer is not None:
            self._shutdown_timer()
            self._shutdown_timer = None

    async def _async_do_shutdown(self, _now: datetime) -> None:
        self._shutdown_timer = None
        # ricontrollo: energia tornata o funzione disattivata nel frattempo
        if not self.blackout_active or not self.settings[KEY_SHUTDOWN_ENABLED]:
            _LOGGER.info("Spegnimento controllato annullato (%s)", self.device_name)
            return
        await self._store.async_save(self._data_to_save())
        if self.hass.services.has_service("hassio", "host_shutdown"):
            _LOGGER.warning("Spegnimento controllato host: batteria UPS critica")
            await self.hass.services.async_call("hassio", "host_shutdown", blocking=False)
        else:
            _LOGGER.error(
                "Spegnimento controllato richiesto ma hassio.host_shutdown non è "
                "disponibile (serve Home Assistant OS / Supervised)"
            )

    @callback
    def _rollover(self, now: datetime) -> None:
        today = now.date()
        day = today.isoformat()
        stored_day = self.stats.get("giorno")
        if stored_day != day:
            yesterday = (today - timedelta(days=1)).isoformat()
            self.stats["ieri"] = self.stats["oggi"] if stored_day == yesterday else 0
            self.stats["oggi"] = 0
            self.stats["giorno"] = day
        month = today.strftime("%Y-%m")
        if self.stats.get("mese_rif") != month:
            self.stats["mese"] = 0
            self.stats["mese_rif"] = month
        year = today.strftime("%Y")
        if self.stats.get("anno_rif") != year:
            self.stats["anno"] = 0
            self.stats["anno_rif"] = year

    # ------------------------------------------------------------ notifiche
    @callback
    def _fire(self, kind: str, enabled: bool) -> None:
        name = self.device_name
        level = self.battery_level
        lvl = f"{level:.0f}" if level is not None else "?"
        title = f"⚠️ ATTENZIONE · UPS {name} ⚠️"
        dur = None

        if kind == EVENT_TYPE_BLACKOUT:
            message = f"⚡️ Interruzione Energia Elettrica! [ 🕐 {self.date_text('inizio_blackout')} ] ⚡️"
            tts = f"Attenzione, interruzione di energia elettrica. U P S {name} alimentato a batteria."
        elif kind == EVENT_TYPE_RESTORED:
            dur = format_duration(self.stats["durata_ultima"]) or "-"
            message = (
                f"⚡️ Energia Ripristinata! [ 🕐 {self.date_text('fine_blackout')} ] - "
                f"[ Durata Blackout ⌛️ {dur} ] ⚡️"
            )
            tts = (
                "Energia elettrica ripristinata. Il blackout è durato "
                f"{format_duration_spoken(self.stats['durata_ultima'])}."
            )
        elif kind == EVENT_TYPE_OFFLINE:
            message = "⚠️ Errore Connessione UPS 🔌 ⚠️"
            tts = f"Attenzione, persa la connessione con l'U P S {name}."
        elif kind == EVENT_TYPE_LOW:
            message = f"⚠️ Batteria UPS al 🔋 {lvl}% ⚠️"
            tts = f"Attenzione, batteria dell'U P S {name} al {lvl} per cento."
        else:  # spegnimento
            message = f"⚠️ Spegnimento Controllato Server [ Batteria al 🔋 {lvl}% ] ⚠️"
            tts = "Batteria dell'U P S critica. Spegnimento controllato del server in corso."

        self.hass.bus.async_fire(
            EVENT_UPS,
            {
                "entry_id": self.entry_id,
                "ups": name,
                "slug": self.slug,
                "tipo": kind,
                "notifica_abilitata": bool(enabled),
                "livello": level,
                "durata": dur,
                "titolo": title,
                "messaggio": message,
                "messaggio_vocale": tts,
                "notifica_push": bool(self.settings[KEY_NOTIFY_PUSH]),
                "notifica_google": bool(self.settings[KEY_NOTIFY_GOOGLE]),
                "notifica_alexa": bool(self.settings[KEY_NOTIFY_ALEXA]),
                "in_fascia": self.in_time_window,
            },
        )

    # ------------------------------------------------------------ reset
    async def async_reset_stats(self) -> None:
        for key in ("oggi", "ieri", "mese", "anno", "totale"):
            self.stats[key] = 0
        self.stats["durata_ultima"] = None
        self.stats["fine_blackout"] = None
        if not self.blackout_active:
            self.stats["inizio_blackout"] = None
        self.stats["data_reset"] = dt_util.now().isoformat()
        self._publish()
