"""Costanti per l'integrazione Centro Controllo UPS (DomHouse.it)."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "centro_controllo_ups"
VERSION = "2.0.1"
MANUFACTURER = "DomHouse.it"
MODEL = "Centro Controllo UPS"

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
]

# Prefisso entity_id: es. sensor.ups_tecnoware_alimentazione
ENTITY_PREFIX = "ups"

# Evento lanciato verso il blueprint delle notifiche
EVENT_UPS = f"{DOMAIN}_evento"
EVENT_TYPE_BLACKOUT = "blackout"
EVENT_TYPE_RESTORED = "ripristino"
EVENT_TYPE_OFFLINE = "ups_offline"
EVENT_TYPE_LOW = "batteria_sotto_soglia"
EVENT_TYPE_SHUTDOWN = "spegnimento_controllato"

SERVICE_RESET = "reset_statistiche"

# ---- Chiavi di configurazione (config entry data/options) ----
CONF_NAME = "nome"
CONF_STATUS = "sensore_stato"
CONF_BATTERY = "sensore_batteria"
CONF_LOAD = "sensore_carico"
CONF_VIN = "sensore_tensione_ingresso"
CONF_VOUT = "sensore_tensione_uscita"
OPTIONAL_SENSORS = [CONF_LOAD, CONF_VIN, CONF_VOUT]

# ---- Storage ----
STORAGE_VERSION = 1

# ---- Impostazioni regolabili a runtime (persistenti) ----
KEY_NOTIFY_POWER = "notifica_energia"
KEY_NOTIFY_LOW = "notifica_batteria_sotto_soglia"
KEY_SHUTDOWN_ENABLED = "spegnimento_controllato"
KEY_NOTIFY_PUSH = "notifica_push"
KEY_NOTIFY_GOOGLE = "notifica_google"
KEY_NOTIFY_ALEXA = "notifica_alexa"
KEY_WARN_LEVEL = "soglia_avviso_batteria"
KEY_SHUTDOWN_LEVEL = "soglia_spegnimento"
KEY_START = "orario_inizio_notifiche"
KEY_END = "orario_fine_notifiche"

DEFAULT_SETTINGS: dict = {
    KEY_NOTIFY_POWER: True,
    KEY_NOTIFY_LOW: True,
    KEY_SHUTDOWN_ENABLED: False,  # per sicurezza parte spento
    KEY_NOTIFY_PUSH: True,
    KEY_NOTIFY_GOOGLE: False,
    KEY_NOTIFY_ALEXA: False,
    KEY_WARN_LEVEL: 50,
    KEY_SHUTDOWN_LEVEL: 20,
    KEY_START: "08:00:00",
    KEY_END: "22:00:00",
}

LEVEL_MIN, LEVEL_MAX = 1, 100

# Attesa tra notifica e spegnimento host (come il delay del pkg)
SHUTDOWN_DELAY_SECONDS = 5

# Dopo un riavvio: attesa prima dell'avviso, a Home Assistant già avviato,
# così automazioni e servizi di notifica sono pronti e il messaggio non va perso
STARTUP_NOTIFY_DELAY_SECONDS = 30

# ---- Chiavi entità di sola lettura ----
KEY_POWER = "alimentazione"
KEY_BATTERY = "batteria"
KEY_LOAD = "carico"
KEY_VIN = "tensione_ingresso"
KEY_VOUT = "tensione_uscita"
KEY_BLACKOUT_ACTIVE = "blackout_in_corso"
KEY_CONNECTED = "connessione_ups"
KEY_BLACKOUT_DURATION = "durata_blackout"
KEY_LAST_DURATION = "durata_ultimo_blackout"
KEY_LAST_BLACKOUT = "data_ultimo_blackout"
KEY_RESTORED = "data_ripristino_energia"
KEY_CYCLES_TODAY = "blackout_oggi"
KEY_CYCLES_YESTERDAY = "blackout_ieri"
KEY_CYCLES_MONTH = "blackout_mese"
KEY_CYCLES_YEAR = "blackout_anno"
KEY_CYCLES_TOTAL = "blackout_totali"
KEY_RESET_DATE = "data_reset"
KEY_RESET_BUTTON = "reset_statistiche"

# ---- Stati del sensore "Alimentazione" ----
POWER_LINE = "rete"
POWER_BATTERY = "batteria"
POWER_UNAVAILABLE = "non_disponibile"
POWER_OPTIONS = [POWER_LINE, POWER_BATTERY, POWER_UNAVAILABLE]
