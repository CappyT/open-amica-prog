"""Outputs (section 8): 76 outputs, from address 9096, plus their extra events in `output_aux`.

Layout of one output `i` (0-based):

- 9096 + 5 * i, 5 bytes: event, argument of the event, duration, command or load type, flags.
- 9476 + 16 * i: description.
- 20164 + 1 + 6 * i: three more events, 2 bytes each (event, argument).

The argument byte depends on the event: a mask of areas (events 2 to 17), a zone number (zone
events, and a command output that is not timed by a zone), the number of the followed output
(event 24). A command output that is timed by a zone reads the byte as areas. These are separate
parameters on the same byte, each with `applies`.
"""

from collections.abc import Callable, Mapping
from typing import Any

from open_amica_prog.sections.model import Bits, Choice, Kind, Param, Table

MAIN = 9096
RECORD = 5
COUNT = 76
LABELS = MAIN + RECORD * COUNT
LABEL_LEN = 16
AUX = 20164
AUX_RECORD = 6
MAX_ZONE = 199

EVENT_COMMAND = 1
EVENT_FOLLOWS_OUTPUT = 24
AREA_EVENTS = range(2, 18)
ZONE_EVENTS = (18, 19)

EVENTS = (
    Choice(0, "inutilizzata", "Non usata", "Unused"),
    Choice(1, "Comando", "Comandata da tastiera, telefono o scenario", "Command"),
    Choice(2, "Inserimento", "Si attiva all'inserimento di un'area", "Arming"),
    Choice(3, "Disinserimento", "Si attiva al disinserimento di un'area", "Disarming"),
    Choice(4, "Allarme area", "Si attiva con un allarme nell'area", "Area alarm"),
    Choice(5, "Area", "Resta attiva finché l'area è inserita", "Area armed"),
    Choice(6, "H24", "Allarme sempre attivo", "24-hour"),
    Choice(7, "Incendio", "Incendio", "Fire"),
    Choice(8, "Guasto", "Guasto", "Fault"),
    Choice(9, "Accecamento", "Accecamento di un sensore", "Masking"),
    Choice(10, "Ritardo uscita", "Durante il ritardo di uscita", "Exit delay"),
    Choice(11, "Ritardo ingresso", "Durante il ritardo di ingresso", "Entry delay"),
    Choice(12, "Sirena", "Segue la sirena", "Siren"),
    Choice(13, "Manomissione", "Manomissione", "Tamper"),
    Choice(14, "Rapina", "Rapina", "Robbery"),
    Choice(15, "Coercizione", "Codice sotto minaccia", "Duress"),
    Choice(16, "Reset incendio", "Reset incendio", "Fire reset"),
    Choice(17, "Funz. campanello", "Funzione campanello", "Doorbell function"),
    Choice(18, "zona", "Segue una zona", "Zone"),
    Choice(19, "Allarme zona", "Si attiva con l'allarme di una zona", "Zone alarm"),
    Choice(20, "Batteria scarica", "Batteria scarica", "Low battery"),
    Choice(21, "Assenza rete", "Manca la corrente di rete", "Mains loss"),
    Choice(22, "Assenza linea telefonica", "Manca la linea telefonica", "Phone line loss"),
    Choice(23, "Avaria GSM", "Guasto del modulo GSM", "GSM fault"),
    Choice(24, "Segue uscita", "Segue un'altra uscita", "Follows output"),
)
EXTRA_EVENTS = tuple(c for c in EVENTS if c.raw != EVENT_COMMAND)

COMMAND_TYPES = (
    Choice(0, "Altro", "Altro", "Other"),
    Choice(1, "Luce", "Luce", "Light"),
    Choice(2, "Cancello", "Cancello", "Gate"),
    Choice(3, "Riscaldamento", "Riscaldamento", "Heating"),
    Choice(4, "Condizionatore", "Condizionatore", "Air conditioner"),
    Choice(5, "Irrigazione", "Irrigazione", "Irrigation"),
    Choice(6, "Tapparella", "Tapparella", "Roller shutter"),
    Choice(7, "Serranda", "Serranda", "Shutter"),
    Choice(8, "Clima", "Clima", "Climate"),
    Choice(9, "Porta", "Porta", "Door"),
    Choice(10, "Campanello", "Campanello", "Doorbell"),
    Choice(11, "Remoto clima", "Comando remoto del clima", "Climate remote"),
    Choice(255, "inutilizzato", "Non usato", "Unused"),
)

LOAD_TYPES = (
    Choice(0, "Altro", "Altro", "Other"),
    Choice(1, "Luce", "Luce", "Light"),
    Choice(2, "Cancello", "Cancello", "Gate"),
    Choice(3, "Riscaldamento", "Riscaldamento", "Heating"),
    Choice(4, "Condizionatore", "Condizionatore", "Air conditioner"),
    Choice(5, "Irrigazione", "Irrigazione", "Irrigation"),
    Choice(6, "Tapparella", "Tapparella", "Roller shutter"),
    Choice(7, "Serranda", "Serranda", "Shutter"),
    Choice(8, "Linea prese", "Linea prese", "Socket line"),
    Choice(9, "Frigorifero", "Frigorifero", "Refrigerator"),
    Choice(10, "Forno", "Forno", "Oven"),
    Choice(11, "Lavatrice", "Lavatrice", "Washing machine"),
    Choice(12, "Lavastoviglie", "Lavastoviglie", "Dishwasher"),
    Choice(255, "inutilizzato", "Non usato", "Unused"),
)

REST_STATES = (
    Choice(0, "Disattivata", "Spenta a riposo", "Off at rest"),
    Choice(1, "Attivata", "Accesa a riposo", "On at rest"),
)
OUTPUT_MODES = (
    Choice(0, "Bistabile", "Resta accesa finché serve", "Latching"),
    Choice(1, "Impulsiva", "Si accende per un tempo fisso", "Pulse"),
)
EVENT_MODES = (
    Choice(0, "Or", "Basta uno degli eventi", "Any event"),
    Choice(1, "And", "Servono tutti gli eventi", "All events"),
)

Values = Mapping[str, Any]
Applies = Callable[[Values], bool]


def _event_suffix(slot: int) -> str:
    return "" if slot == 1 else f"_{slot}"


def _slot_label(slot: int) -> str:
    return "" if slot == 1 else f" {slot}"


def _arg_address(slot: int, i: int) -> int:
    if slot == 1:
        return MAIN + RECORD * i + 1
    return AUX + 1 + AUX_RECORD * i + 2 * (slot - 2) + 1


def _event_address(slot: int, i: int) -> int:
    if slot == 1:
        return MAIN + RECORD * i
    return AUX + 1 + AUX_RECORD * i + 2 * (slot - 2)


def _arg_params(slot: int) -> tuple[Param, ...]:
    sfx = _event_suffix(slot)
    lbl = _slot_label(slot)
    event_key = f"event{sfx}"

    def areas_applies(v: Values) -> bool:
        if v[event_key] in AREA_EVENTS:
            return True
        return slot == 1 and v[event_key] == EVENT_COMMAND and v["timed_by_zone"]

    def zone_applies(v: Values) -> bool:
        if v[event_key] in ZONE_EVENTS:
            return True
        return slot == 1 and v[event_key] == EVENT_COMMAND and not v["timed_by_zone"]

    def follow_applies(v: Values) -> bool:
        return v[event_key] == EVENT_FOLLOWS_OUTPUT

    def at(i: int) -> Bits:
        return Bits(_arg_address(slot, i))

    return (
        Param(
            f"areas{sfx}",
            "Aree",
            f"Aree dell'evento{lbl}",
            f"Event areas{lbl}",
            Kind.BITSET,
            at,
            applies=areas_applies,
        ),
        Param(
            f"zone{sfx}",
            "Zona",
            f"Zona dell'evento{lbl}",
            f"Event zone{lbl}",
            Kind.INT,
            at,
            minimum=0,
            maximum=MAX_ZONE,
            applies=zone_applies,
        ),
        Param(
            f"follow_output{sfx}",
            "Segue uscita",
            f"Uscita seguita{lbl}",
            f"Followed output{lbl}",
            Kind.INT,
            at,
            minimum=0,
            maximum=COUNT,
            applies=follow_applies,
        ),
    )


def _event_param(slot: int) -> Param:
    lbl = _slot_label(slot)
    return Param(
        f"event{_event_suffix(slot)}",
        f"Tipo evento{lbl}",
        f"Quando si attiva{lbl}",
        f"Event type{lbl}",
        Kind.ENUM,
        lambda i: Bits(_event_address(slot, i)),
        choices=EVENTS if slot == 1 else EXTRA_EVENTS,
    )


def _flag(key, label_it, plain_it, label_en, shift, applies=None, *, kind=Kind.BOOL, choices=()):
    return Param(
        key,
        label_it,
        plain_it,
        label_en,
        kind,
        lambda i: Bits(MAIN + RECORD * i + 4, shift=shift, width=1),
        choices=choices,
        applies=applies,
    )


def _used(v: Values) -> bool:
    return any(v[k] != 0 for k in ("event", "event_2", "event_3", "event_4"))


def _several_events(v: Values) -> bool:
    return sum(v[k] != 0 for k in ("event", "event_2", "event_3", "event_4")) > 1


def _command(v: Values) -> bool:
    return v["event"] == EVENT_COMMAND


def _plain_command(v: Values) -> bool:
    return _command(v) and not v["load_control"]


def _command_flag(v: Values) -> bool:
    return _command(v) and not v["climate_output"]


def _timed_applies(v: Values) -> bool:
    return _command_flag(v) and not v["zone_command"] and not v["load_control"]


def _duration_applies(v: Values) -> bool:
    return _used(v) and (v["output_mode"] == 1 or v["timed_by_zone"])


TABLES: tuple[Table, ...] = (
    Table(
        key="outputs",
        section="outputs",
        label_it="Uscite",
        plain_it="Uscite della centrale",
        label_en="Outputs",
        count=COUNT,
        params=(
            Param(
                "description",
                "Descrizione uscita",
                "Nome dell'uscita",
                "Output description",
                Kind.TEXT,
                lambda i: Bits(LABELS + LABEL_LEN * i, size=LABEL_LEN),
            ),
            _event_param(1),
            *_arg_params(1),
            _event_param(2),
            *_arg_params(2),
            _event_param(3),
            *_arg_params(3),
            _event_param(4),
            *_arg_params(4),
            _flag(
                "event_mode",
                "Modo evento",
                "Come si combinano gli eventi",
                "Event mode",
                7,
                _several_events,
                kind=Kind.ENUM,
                choices=EVENT_MODES,
            ),
            _flag(
                "rest_state",
                "Stato riposo",
                "Com'è l'uscita quando non succede nulla",
                "Rest state",
                0,
                _used,
                kind=Kind.ENUM,
                choices=REST_STATES,
            ),
            _flag(
                "output_mode",
                "Tipo uscita",
                "Come si accende",
                "Output mode",
                1,
                _used,
                kind=Kind.ENUM,
                choices=OUTPUT_MODES,
            ),
            Param(
                "duration",
                "Durata (sec)",
                "Per quanti secondi resta accesa",
                "Duration",
                Kind.INT,
                lambda i: Bits(MAIN + RECORD * i + 2),
                minimum=1,
                maximum=255,
                unit="s",
                applies=_duration_applies,
            ),
            Param(
                "command_type",
                "Tipo comando",
                "Che cosa comanda",
                "Command type",
                Kind.ENUM,
                lambda i: Bits(MAIN + RECORD * i + 3),
                choices=COMMAND_TYPES,
                applies=_plain_command,
            ),
            Param(
                "load_type",
                "Tipo carico",
                "Che carico controlla",
                "Load type",
                Kind.ENUM,
                lambda i: Bits(MAIN + RECORD * i + 3),
                choices=LOAD_TYPES,
                applies=lambda v: _command(v) and v["load_control"],
            ),
            _flag(
                "clip_function",
                "Funzione CLIP",
                "Si comanda con uno squillo",
                "CLIP function",
                2,
                lambda v: _command_flag(v) and not v["load_control"],
            ),
            _flag(
                "climate_output",
                "Uscita clima",
                "Uscita per il clima (Simplya)",
                "Climate output",
                3,
                _command,
            ),
            _flag(
                "zone_command",
                "Comando da zona",
                "Comandata da una zona",
                "Command from zone",
                4,
                _command_flag,
            ),
            _flag(
                "timed_by_zone",
                "Attivazione temporizzata da zona",
                "Si accende per un tempo quando scatta una zona",
                "Timed by zone",
                5,
                _timed_applies,
            ),
            _flag(
                "load_control",
                "Controllo carichi",
                "Controllo dei carichi",
                "Load control",
                6,
                _command,
            ),
        ),
    ),
)
