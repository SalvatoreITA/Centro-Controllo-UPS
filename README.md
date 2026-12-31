# ⚡ Centro Controllo UPS

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![version](https://img.shields.io/badge/version-v2.0.1-blue.svg)](https://github.com/SalvatoreITA/Centro-Controllo-UPS/releases)
[![license](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![maintainer](https://img.shields.io/badge/maintainer-Salvatore_Lentini_--_DomHouse.it-green.svg)](https://www.domhouse.it)

## 📖 Descrizione

Custom component per Home Assistant che tiene d'occhio il tuo **UPS**: riconosce quando la casa va a batteria e quando torna la corrente, registra ogni blackout, ti avvisa su telefono, Google e Alexa e, se vuoi, **spegne il server** quando la batteria sta per finire.

Funziona con qualsiasi marca gestita da **NUT** (Tecnoware, APC, Eaton, Riello, CyberPower e altre) e si configura tutto dall'interfaccia.

**Indice:** [Caratteristiche](#caratteristiche) · [Requisiti](#requisiti) · [Installazione](#installazione) · [Configurazione](#configurazione) · [Entità](#entita) · [Spegnimento controllato](#spegnimento) · [Notifiche](#notifiche) · [Card](#card) · [Dal package YAML](#package) · [Problemi comuni](#problemi)

<a id="caratteristiche"></a>

## ✨ Caratteristiche

- **Più UPS**: aggiungi l'integrazione una volta per ogni UPS.
- **Rete o batteria** riconosciuti dallo stato NUT (`OL`, `OB`, `OL CHRG`, `OB DISCHRG LB`...) o da quello tradotto (`Online`, `On Battery`).
- **Blackout**: durata di quello in corso e dell'ultimo, data di inizio e di ripristino.
- **Statistiche**: blackout di oggi, ieri, mese, anno e totali, che sopravvivono ai riavvii.
- **Soglie regolabili** per l'avviso batteria e per lo spegnimento.
- **Spegnimento controllato** del server, solo se l'UPS è davvero a batteria.
- **Avviso di errore connessione** quando l'UPS non risponde più.
- **Notifiche** push, Google e Alexa con un solo blueprint, con fascia oraria per gli avvisi vocali.

<a id="requisiti"></a>

## 📋 Requisiti

- Home Assistant **2024.11** o successivo.
- L'UPS già presente in Home Assistant, di solito con l'integrazione **[Network UPS Tools (NUT)](https://www.home-assistant.io/integrations/nut/)**, con almeno il sensore di **stato** (`OL` / `OB`) e quello di **carica batteria** (%).
- *(Facoltativi)*: sensori di carico, tensione di ingresso e tensione di uscita.
- *(Per lo spegnimento controllato)*: Home Assistant **OS** o **Supervised**.
- *(Facoltativi, per le notifiche)*: l'app Home Assistant per il push, un motore TTS per Google, [Alexa Media Player](https://github.com/alandtse/alexa_media_player) per Alexa.

<a id="installazione"></a>

## 📦 Installazione

### Opzione A — HACS (consigliata)

1. In HACS apri il menu **⋮ → Repository personalizzati**.
2. Incolla `https://github.com/SalvatoreITA/Centro-Controllo-UPS`, tipo **Integrazione**, poi **Aggiungi**.
3. Cerca **Centro Controllo UPS**, installalo e **riavvia** Home Assistant.

### Opzione B — Manuale

1. Copia la cartella `custom_components/centro_controllo_ups/` dentro `config/custom_components/`.
2. **Riavvia** Home Assistant.

<a id="configurazione"></a>

## ⚙️ Configurazione

Vai in **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca **Centro Controllo UPS**.

| Campo | Obbligatorio | Descrizione |
| ----- | ----- | ----- |
| **Nome UPS** | Sì | Es. `Tecnoware`: diventa parte degli entity_id. |
| **Sensore stato UPS** | Sì | Es. `sensor.tecnoware_dati_di_stato` (`OL` / `OB`). |
| **Sensore carica batteria** | Sì | Es. `sensor.tecnoware_carica_batterie`. |
| **Carico, tensione ingresso, tensione uscita** | No | Se li lasci vuoti, i relativi sensori non vengono creati. |

Per cambiare i sensori in un secondo momento usa **Configura**.

<a id="entita"></a>

## 📊 Entità create

Esempio con nome `Tecnoware`:

| Entità | Cosa indica |
| ----- | ----- |
| `sensor.ups_tecnoware_alimentazione` | `Rete elettrica` / `Batteria` / `Non disponibile`, con il riepilogo completo negli attributi. |
| `binary_sensor.ups_tecnoware_blackout_in_corso` | Acceso durante il blackout. |
| `binary_sensor.ups_tecnoware_connessione_ups` | Connessione con l'UPS. |
| `sensor.ups_tecnoware_batteria` | Carica della batteria (%). |
| `sensor.ups_tecnoware_carico` / `_tensione_ingresso` / `_tensione_uscita` | Valori dell'UPS, se configurati. |
| `sensor.ups_tecnoware_durata_blackout` / `_durata_ultimo_blackout` | Minuti (leggibili nell'attributo `formattato`, es. `1h 20m`). |
| `sensor.ups_tecnoware_data_ultimo_blackout` | Quando è iniziato l'ultimo blackout. |
| `sensor.ups_tecnoware_data_ripristino_energia` | Quando è tornata la corrente. |
| `sensor.ups_tecnoware_blackout_oggi` / `_ieri` / `_mese` / `_anno` / `_totali` | Quanti blackout ci sono stati. |
| `sensor.ups_tecnoware_data_reset` | Data dell'ultimo reset delle statistiche. |

**Comandi e impostazioni:**

| Entità | Cosa fa |
| ----- | ----- |
| `number.ups_tecnoware_soglia_avviso_batteria` | Sotto questa % arriva l'avviso (di base 50). |
| `number.ups_tecnoware_soglia_spegnimento` | Sotto questa %, a batteria, si spegne il server (di base 20). |
| `switch.ups_tecnoware_notifica_energia` | Avvisi di blackout, ripristino ed errore connessione. |
| `switch.ups_tecnoware_notifica_batteria_sotto_soglia` | Avviso batteria sotto soglia. |
| `switch.ups_tecnoware_spegnimento_controllato` | Abilita lo spegnimento del server (**di base è spento**). |
| `switch.ups_tecnoware_notifica_push` / `_google` / `_alexa` | Canali di notifica. |
| `time.ups_tecnoware_orario_inizio_notifiche` / `_fine_notifiche` | Fascia oraria degli avvisi vocali. |
| `button.ups_tecnoware_reset_statistiche` | Azzera le statistiche. |

Le statistiche si azzerano anche con un'azione:

```yaml
action: centro_controllo_ups.reset_statistiche
data:
  config_entry_id: abc123   # facoltativo: senza, azzera tutti gli UPS
```

<a id="spegnimento"></a>

## 🖥️ Spegnimento controllato

Accendi `switch.ups_tecnoware_spegnimento_controllato`. Quando l'UPS è **a batteria** e la carica scende sotto la **soglia spegnimento**:

1. parte la notifica *Spegnimento Controllato Server*;
2. dopo 5 secondi, se la corrente non è tornata, Home Assistant spegne la macchina su cui gira.

Se nel frattempo torna la corrente o spegni lo switch, lo spegnimento viene annullato. Al riavvio, se la corrente è tornata, ricevi l'avviso **Energia ripristinata** con la durata del blackout.

> ⚠️ Per far ripartire il server da solo quando torna la corrente serve l'opzione apposita nel BIOS (es. *Restore on AC Power Loss*).
>
> ⚠️ Se riaccendi il server durante il blackout, con la batteria ancora sotto soglia, può spegnersi di nuovo.

<a id="notifiche"></a>

## 🔔 Notifiche (blueprint)

[![Importa blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FSalvatoreITA%2FCentro-Controllo-UPS%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdomhouse%2Fcentro_controllo_ups_notifiche.yaml)

Importa il blueprint e crea **una sola automazione**, che vale per tutti gli UPS:

- **UPS** *(facoltativo)*: limita gli avvisi ad alcuni UPS.
- **Dispositivi notifica push**: scegli dalla tendina i telefoni con l'app Home Assistant.
- **Altri servizi notifica push** *(facoltativo)*: per Telegram, gruppi notify e simili.
- **Google**: media player e motore TTS.
- **Alexa**: media player di Alexa Media Player.

| Evento | Push |
| ----- | ----- |
| Blackout | *Interruzione Energia Elettrica! [ 🕐 11/11/2026 - 14:05 ]* |
| Ripristino | *Energia Ripristinata! [ 🕐 11/11/2026 - 14:12 ] - [ Durata Blackout ⌛️ 7 min ]* |
| Errore connessione | *Errore Connessione UPS 🔌* |
| Batteria sotto soglia | *Batteria UPS al 🔋 48%* |
| Spegnimento | *Spegnimento Controllato Server [ Batteria al 🔋 19% ]* |

> ℹ️ Il push è ad alta priorità e arriva sempre; gli avvisi vocali rispettano la fascia oraria.
>
> ℹ️ Gli avvisi partono solo se internet funziona: collega all'UPS anche il **router**, altrimenti durante il blackout il push non può arrivare.

Per le tue automazioni puoi ascoltare l'evento `centro_controllo_ups_evento`: il campo `tipo` vale `blackout`, `ripristino`, `ups_offline`, `batteria_sotto_soglia` o `spegnimento_controllato`, e trovi anche `ups`, `livello`, `durata`, `titolo`, `messaggio` e `messaggio_vocale`.

<a id="card"></a>

## 🎨 Card Lovelace dedicata

Per vedere tutto in plancia c'è la **[DomHouse UPS Card](https://github.com/SalvatoreITA/domhouse-ups-card)**: scegli l'UPS e trova da sola tutte le entità. Si installa da HACS come repository personalizzato di tipo **Dashboard**.

[![Anteprima della DomHouse UPS Card](https://raw.githubusercontent.com/SalvatoreITA/domhouse-ups-card/main/images/preview.png)](https://github.com/SalvatoreITA/domhouse-ups-card)

<a id="package"></a>

## 🔁 Passaggio dal package YAML

Se usi il package **Centro Controllo UPS Tecnoware** di DomHouse.it, rimuovi il file da `packages/`, riavvia, installa l'integrazione con gli stessi sensori e importa il blueprint. Le statistiche ripartono da zero.

Nelle tue card sostituisci `sensor.alimentazione_ups_tecnoware` con `sensor.ups_tecnoware_alimentazione`: gli attributi hanno gli stessi nomi di prima.

<a id="problemi"></a>

## 🔧 Problemi comuni

- **Lo stato resta "Non disponibile"**: controlla che il sensore di stato scelto contenga `OL` o `OB`. In NUT è *Dati di stato*.
- **Il server non si spegne**: serve Home Assistant OS o Supervised, e lo switch dello spegnimento controllato deve essere acceso.
- **Il push non arriva**: se hai rinominato il telefono in Home Assistant, il nome del servizio può essere diverso. Scrivilo a mano in *Altri servizi notifica push*.
- **Il push arriva in ritardo su Android**: togli le restrizioni della batteria all'app Home Assistant.

## ☕ Supporta il Progetto

Ogni piccolo supporto fa un'enorme differenza: mi aiuta a mantenere vivo l'entusiasmo e mi stimola a creare e condividere nuove soluzioni per la community. Grazie di cuore per il tuo aiuto! 🚀

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/salvatore_dh)

## 📄 Licenza

Distribuito con licenza [MIT](LICENSE).

## ❤️ Crediti
Sviluppato da [Salvatore Lentini - DomHouse.it](https://www.domhouse.it)
