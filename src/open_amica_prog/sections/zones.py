"""Zones: typed layout of the 199 zone records of the zones section (and their aux bytes)."""

from bisect import bisect_left
from collections.abc import Mapping
from typing import Any

from open_amica_prog.sections.bus_modules import BUS_SENSORS, MODEL_TAURO, MODEL_TIMOTEO
from open_amica_prog.sections.model import Bits, Choice, Kind, Param, Table, read_value

ZONES = 199
ZONE_ADDR = 402
ZONE_SIZE = 11
LABEL_ADDR = 2769
LABEL_SIZE = 16
AUX_ADDR = 19766
SENSOR_BUS_ADDR = 19190
SENSOR_BUS_CODE_ADDR = 19318
SENSOR_BUS_SENSORS = 32

SRC_BOARD, SRC_EXPANSION, SRC_DOUBLED, SRC_RADIO, SRC_KEYPAD, SRC_BUS, SRC_BUS_AUX = range(7)

TYPE_DELAYED, TYPE_FOLLOW, TYPE_H24_DELAYED, TYPE_H24_PREALARM, TYPE_PREALARM = 1, 2, 6, 7, 8
TYPE_KEY_STATE, TYPE_KEY_PULSE, TYPE_COMMAND, TYPE_SCENARIO = 10, 11, 12, 13
_DELAY_TYPES = frozenset(
    {TYPE_DELAYED, TYPE_FOLLOW, TYPE_H24_DELAYED, TYPE_H24_PREALARM, TYPE_PREALARM}
)
_KEY_TYPES = frozenset({TYPE_KEY_STATE, TYPE_KEY_PULSE})
_NO_ALARM_RULES = frozenset({TYPE_KEY_STATE, TYPE_KEY_PULSE, TYPE_COMMAND, TYPE_SCENARIO})

LINE_TBIL, LINE_ND = 5, 9
_PLAIN_INPUTS = frozenset({SRC_BOARD, SRC_EXPANSION})
_EOL_BOUNDS = (6, 12, 18, 24, 30, 38, 48, 60, 75, 93, 113, 140, 170, 204, 240)
_EOL_CANONICAL = (4, 10, 17, 21, 27, 34, 43, 60, 75, 90, 110, 135, 165, 195, 235, 255)

Values = Mapping[str, Any]


def _zone(index: int) -> int:
    return ZONE_ADDR + ZONE_SIZE * index


def _p(key, label_it, plain_it, label_en, kind, locate, **extra) -> Param:
    return Param(key, label_it, plain_it, label_en, kind, locate, **extra)


def _byte(offset: int, **bits):
    return lambda i: Bits(_zone(i) + offset, **bits)


def _flag(offset: int, bit: int):
    return _byte(offset, shift=bit, width=1)


def _aux(i: int, **bits) -> Bits:
    return Bits(AUX_ADDR + i, **bits)


def _choices(*rows: tuple[str, str, str]) -> tuple[Choice, ...]:
    return tuple(Choice(raw, *row) for raw, row in enumerate(rows))


def _sensor_programmed(image: bytes, sensor: int) -> bool:
    return image[SENSOR_BUS_CODE_ADDR + 4 * sensor] not in (0x00, 0xFF)


def _has_aux_zone(image: bytes, sensor: int) -> bool:
    """The aux flag counts only for the models that have an aux input, as in bus_modules."""
    model = read_value(BUS_SENSORS.param("model"), image, sensor)
    flag = image[SENSOR_BUS_ADDR + 4 * sensor + 3] & 2
    return bool(flag) and model in (MODEL_TIMOTEO, MODEL_TAURO)


def _source(image: bytes, index: int) -> int:
    """Where the zone input lives. Zone numbers are 1-based: 1-8 board, 9-120 expansions,
    121-128 doubled zones, 129-192 radio, 193-199 keypads. A programmed bus sensor takes
    zone 89-120 (its main zone) and, with the aux flag on a model that has one, zone 33-64."""
    if 88 <= index < 120 and _sensor_programmed(image, index - 88):
        return SRC_BUS
    if 32 <= index < 64:
        sensor = index - 32
        if _sensor_programmed(image, sensor) and _has_aux_zone(image, sensor):
            return SRC_BUS_AUX
    if index < 8:
        return SRC_BOARD
    if index < 120:
        return SRC_EXPANSION
    if index < 128:
        return SRC_DOUBLED
    if index < 192:
        return SRC_RADIO
    return SRC_KEYPAD


def _write_source(buf: bytearray, index: int, value: Any) -> None:
    if value != _source(buf, index):
        raise ValueError("input_source follows the zone number and the bus sensors: read only")


def _read_scenario(image: bytes, index: int) -> int:
    return Bits(_zone(index) + 4, shift=4, width=4).read(image) + 1


def _write_scenario(buf: bytearray, index: int, value: Any) -> None:
    if not 1 <= int(value) <= 10:
        raise ValueError(f"scenario: {value} is outside 1..10")
    Bits(_zone(index) + 4, shift=4, width=4).write(buf, int(value) - 1)


def _eol_class(raw: int) -> int:
    return bisect_left(_EOL_BOUNDS, raw)


def _read_eol_custom(image: bytes, index: int) -> int:
    return _eol_class(image[AUX_ADDR + ZONES + index])


def _write_eol_custom(buf: bytearray, index: int, value: Any) -> None:
    if not 0 <= int(value) < len(_EOL_CANONICAL):
        raise ValueError(f"eol_custom: {value} is not a known resistor")
    address = AUX_ADDR + ZONES + index
    if _eol_class(buf[address]) != int(value):
        buf[address] = _EOL_CANONICAL[int(value)]


def _has_input_timing(v: Values) -> bool:
    return v["input_source"] in _PLAIN_INPUTS and v["line_termination"] not in (LINE_TBIL, LINE_ND)


def _pulses_active(v: Values) -> bool:
    return _has_input_timing(v) and v["count_pulses"]


def _inertial_active(v: Values) -> bool:
    return _has_input_timing(v) and v["inertial"] and not v["count_pulses"]


def _eol_applies(v: Values) -> bool:
    return v["input_source"] in _PLAIN_INPUTS and 3 <= v["line_termination"] <= 8


_ZONE_TYPES = _choices(
    ("Istantanea", "Allarme subito", "Instant"),
    ("Ritardata", "Allarme dopo il ritardo", "Delayed"),
    ("A seguire", "Segue la zona ritardata", "Follower"),
    ("Manomissione", "Sempre attiva, come manomissione", "Tamper"),
    ("Rapina", "Sempre attiva, come rapina", "Panic"),
    ("H24", "Sempre attiva, allarme subito", "24 hours"),
    ("H24 ritardata", "Sempre attiva, con ritardo", "24 hours delayed"),
    ("H24 preallarme", "Sempre attiva, con preallarme", "24 hours pre-alarm"),
    ("Ist. Preallarme", "Allarme subito, con preallarme", "Instant pre-alarm"),
    ("Incendio", "Sempre attiva, come incendio", "Fire"),
    ("Chiave Stato", "Chiave che segue lo stato", "Key, state"),
    ("Chiave Impulsiva", "Chiave a impulso", "Key, pulse"),
    ("Comando", "Esegue un comando", "Command"),
    ("Scenario", "Avvia uno scenario", "Scenario"),
)

_LINE_TERMINATIONS = _choices(
    ("Non utilizzata", "Non usata", "Not used"),
    ("Norm. chiusa", "Contatto normalmente chiuso", "Normally closed"),
    ("Norm. aperta", "Contatto normalmente aperto", "Normally open"),
    ("Bilanciata", "Una resistenza", "Balanced"),
    ("Dopp. bilanciata", "Due resistenze", "Double balanced"),
    (
        "Bil.con raddop. zona",
        "Triplo bilanciamento, con zona doppia",
        "Triple balanced, doubled zone",
    ),
    (
        "Tauro/Timoteo (T. bil.)",
        "Triplo bilanciamento Tauro/Timoteo",
        "Triple balanced, Tauro/Timoteo",
    ),
    ("T. bil. (Accecamento)", "Triplo bilanciamento con accecamento", "Triple balanced, masking"),
    ("T. bil. (Guasto)", "Triplo bilanciamento con guasto", "Triple balanced, fault"),
    ("Non disponibile", "Non disponibile", "Not available"),
)

_RADIO_TERMINATIONS = _choices(
    ("Non utilizzata", "Non usata", "Not used"),
    ("No Manomissione", "Senza contatto antimanomissione", "No tamper"),
    ("Sì Manomissione", "Con contatto antimanomissione", "With tamper"),
)

_SOURCES = _choices(
    ("Morsetti centrale", "Morsetti della centrale", "Panel terminals"),
    ("Espansione ingressi", "Espansione o tastiera", "Input expansion"),
    ("Zona doppia", "Seconda zona di un ingresso a triplo bilanciamento", "Doubled zone"),
    ("Sensore radio", "Sensore radio", "Radio sensor"),
    ("Tastiera", "Ingresso della tastiera", "Keypad input"),
    ("Sensore bus", "Sensore su bus", "Bus sensor"),
    ("Sensore bus, zona aux", "Zona ausiliaria di un sensore su bus", "Bus sensor, aux zone"),
)

_EOL_TYPES = _choices(
    ("Standard", "Resistenze standard (4k7, 4k7, 10k)", "Standard (4k7, 4k7, 10k)"),
    ("Centrale 2012", "Resistenze centrale 2012 (1k, 820, 1k2)", "Panel 2012 (1k, 820, 1k2)"),
    ("Personalizzata", "Resistenza personalizzata", "Custom"),
)


def _ohm(name: str, point: str) -> str:
    return (name.replace("k", point) if not name.endswith("k") else name[:-1]) + " kohm"


_EOL_VALUES = tuple(
    Choice(raw, name, _ohm(name, ","), _ohm(name, "."))
    for raw, name in enumerate(
        ("2k2", "3k3", "4k7", "5k6", "6k8", "8k2", "10k", "12k")
        + ("15k", "18k", "22k", "27k", "33k", "39k", "47k", "56k")
    )
)

SENSOR = "Sensore"
RULES = "Regole di allarme"
NOTICES = "Avvisi"
ARCHIVE = "Archivio e prova"


def _bool(key, label_it, plain_it, label_en, offset, bit, group, **extra) -> Param:
    return _p(
        key, label_it, plain_it, label_en, Kind.BOOL, _flag(offset, bit), advanced=group, **extra
    )


ZONES_TABLE = Table(
    key="zones",
    section="zones",
    label_it="Zone",
    plain_it="Zone",
    label_en="Zones",
    count=ZONES,
    params=(
        _p(
            "name",
            "Descrizione zona",
            "Nome della zona",
            "Zone description",
            Kind.TEXT,
            lambda i: Bits(LABEL_ADDR + LABEL_SIZE * i, size=LABEL_SIZE),
        ),
        _p(
            "zone_type",
            "Tipo zona",
            "Come reagisce",
            "Zone type",
            Kind.ENUM,
            _byte(4, width=4),
            choices=_ZONE_TYPES,
        ),
        _p(
            "delay_set",
            "Parametro tipo zona",
            "Quale ritardo usa",
            "Delay set",
            Kind.INT,
            _byte(4, shift=4, width=4),
            minimum=1,
            maximum=4,
            applies=lambda v: v["zone_type"] in _DELAY_TYPES,
        ),
        _p(
            "scenario",
            "Parametro tipo zona",
            "Quale scenario avvia",
            "Scenario started",
            Kind.INT,
            _byte(4, shift=4, width=4),
            minimum=1,
            maximum=10,
            applies=lambda v: v["zone_type"] == TYPE_SCENARIO,
            read=_read_scenario,
            write=_write_scenario,
        ),
        _p(
            "areas",
            "Aree di appartenenza",
            "Aree in cui è attiva",
            "Areas",
            Kind.BITSET,
            _byte(10),
        ),
        _p(
            "siren",
            "Attiva sirene",
            "Fa suonare le sirene",
            "Sound sirens",
            Kind.BOOL,
            _flag(5, 3),
        ),
        _p(
            "bypassable",
            "Escludibile",
            "Si può escludere",
            "Can be bypassed",
            Kind.BOOL,
            _flag(5, 2),
            applies=lambda v: v["zone_type"] not in (TYPE_COMMAND, TYPE_SCENARIO),
        ),
        _p(
            "line_termination",
            "Terminazione",
            "Collegamento del sensore",
            "Line termination",
            Kind.ENUM,
            _byte(7, shift=4, width=4),
            choices=_LINE_TERMINATIONS,
            advanced=SENSOR,
            applies=lambda v: v["input_source"] != SRC_RADIO,
        ),
        _p(
            "radio_tamper",
            "Terminazione",
            "Antimanomissione del sensore radio",
            "Radio tamper contact",
            Kind.ENUM,
            _byte(7, shift=4, width=4),
            choices=_RADIO_TERMINATIONS,
            advanced=SENSOR,
            applies=lambda v: v["input_source"] == SRC_RADIO,
        ),
        _p(
            "input_source",
            "Collocazione",
            "Dove è collegata",
            "Input source",
            Kind.ENUM,
            _byte(0),  # not stored: the custom read and write below derive it
            choices=_SOURCES,
            advanced=SENSOR,
            read=_source,
            write=_write_source,
        ),
        _p(
            "software_zone",
            "Zona software",
            "Numero nella centrale",
            "Software zone",
            Kind.INT,
            _byte(8, size=2),
            minimum=0,
            maximum=64,
            advanced=SENSOR,
        ),
        _p(
            "count_pulses",
            "Conta impulsi",
            "Conta gli scatti prima dell'allarme",
            "Pulse counting",
            Kind.BOOL,
            _flag(5, 1),
            advanced=SENSOR,
            applies=_has_input_timing,
        ),
        _p(
            "pulse_count",
            "Numero impulsi",
            "Scatti prima dell'allarme",
            "Pulse count",
            Kind.INT,
            _byte(2),
            minimum=1,
            maximum=30,
            advanced=SENSOR,
            applies=_pulses_active,
        ),
        _p(
            "inertial",
            "Inerziale",
            "Sensore a vibrazione",
            "Inertial",
            Kind.BOOL,
            _flag(6, 6),
            advanced=SENSOR,
            applies=_has_input_timing,
        ),
        _p(
            "inertial_level",
            "Inerziale",
            "Livello di vibrazione",
            "Inertial level",
            Kind.INT,
            _byte(2),
            minimum=1,
            maximum=10,
            advanced=SENSOR,
            applies=_inertial_active,
        ),
        _p(
            "open_duration",
            "Durata apertura",
            "Durata minima dell'apertura",
            "Opening duration",
            Kind.INT,
            _byte(3),
            minimum=1,
            maximum=30,
            unit="x 100 ms",
            advanced=SENSOR,
            applies=lambda v: not _pulses_active(v) and not _inertial_active(v),
        ),
        _p(
            "eol_type",
            "Resistenze di bilanciamento EOL",
            "Resistenze del sensore",
            "EOL resistor set",
            Kind.ENUM,
            lambda i: _aux(i, shift=5, width=3),
            choices=_EOL_TYPES,
            advanced=SENSOR,
            applies=_eol_applies,
        ),
        _p(
            "eol_custom",
            "Resistenze di bilanciamento EOL",
            "Resistenza personalizzata",
            "Custom EOL resistor",
            Kind.ENUM,
            lambda i: Bits(AUX_ADDR + ZONES + i),
            choices=_EOL_VALUES,
            advanced=SENSOR,
            applies=lambda v: _eol_applies(v) and v["eol_type"] == 2,
            read=_read_eol_custom,
            write=_write_eol_custom,
        ),
        _bool(
            "common_areas",
            "Aree comuni",
            "Solo con tutte le aree inserite",
            "Common areas",
            5,
            0,
            RULES,
            applies=lambda v: v["zone_type"] not in _KEY_TYPES,
        ),
        _p(
            "auto_exclusion",
            "n° allarmi per autoesclusione",
            "Esclusione automatica",
            "Alarms before auto-bypass",
            Kind.INT,
            _byte(7, width=4),
            minimum=0,
            maximum=15,
            advanced=RULES,
            applies=lambda v: v["zone_type"] not in _NO_ALARM_RULES,
        ),
        _bool(
            "forced_arming",
            "Ins. forz.",
            "Inserimento con zona aperta",
            "Forced arming",
            5,
            5,
            RULES,
        ),
        _bool(
            "permanent_forced_arming",
            "Ins. forzato permanente",
            "Inserimento forzato permanente",
            "Permanent forced arming",
            5,
            6,
            RULES,
        ),
        _bool("beep", "Attiva bip", "Attiva bip", "Beep", 5, 4, RULES),
        _bool(
            "timed_output_disarmed",
            "Attiva uscita temporizzata a impianto disinserito",
            "Uscita a tempo con impianto disinserito",
            "Timed output when disarmed",
            6,
            7,
            RULES,
        ),
        _p(
            "timed_output_armed",
            "Attiva uscita temporizzata a impianto inserito",
            "Uscita a tempo con impianto inserito",
            "Timed output when armed",
            Kind.BOOL,
            lambda i: _aux(i, width=1),
            advanced=RULES,
        ),
        _p(
            "voice_event",
            "Evento fonia",
            "Chiamata vocale",
            "Voice event",
            Kind.INT,
            _byte(0),
            minimum=0,
            maximum=8,
            advanced=NOTICES,
            applies=lambda v: v["zone_type"] not in _NO_ALARM_RULES,
        ),
        _p(
            "sms_event",
            "Evento SMS",
            "Messaggio SMS",
            "SMS event",
            Kind.INT,
            _byte(1),
            minimum=0,
            maximum=8,
            advanced=NOTICES,
            applies=lambda v: v["zone_type"] not in _NO_ALARM_RULES,
        ),
        _bool(
            "sms_on_arm",
            "Invio SMS Ins./Dis.",
            "SMS su inserimento",
            "SMS on arm/disarm",
            5,
            0,
            NOTICES,
            applies=lambda v: v["zone_type"] in _KEY_TYPES,
        ),
        _bool(
            "archive_restore",
            "Archivia ripristino",
            "Registra il ritorno a riposo",
            "Log restore",
            6,
            2,
            ARCHIVE,
        ),
        _bool(
            "archive_prealarm",
            "Archivia preallarme",
            "Registra il preallarme",
            "Log pre-alarm",
            6,
            1,
            ARCHIVE,
        ),
        _bool(
            "archive_prealarm_restore",
            "Archivia rip. preallarme",
            "Registra il ritorno dal preallarme",
            "Log pre-alarm restore",
            6,
            3,
            ARCHIVE,
        ),
        _bool("test", "Test", "Solo registrazione", "Test mode", 5, 7, ARCHIVE),
        _bool(
            "test_tamper",
            "Test manomissione",
            "Manomissione solo registrata",
            "Tamper test mode",
            6,
            0,
            ARCHIVE,
        ),
        _bool(
            "test_blinding",
            "Test accecamento",
            "Accecamento solo registrato",
            "Masking test mode",
            6,
            5,
            ARCHIVE,
            applies=lambda v: (
                v["input_source"] in (SRC_RADIO, SRC_BUS) or v["line_termination"] in (6, 7, 8)
            ),
        ),
        _bool(
            "blinding",
            "Accecamento",
            "Antiaccecamento",
            "Anti-masking",
            5,
            1,
            ARCHIVE,
            applies=lambda v: v["input_source"] in (SRC_RADIO, SRC_BUS),
        ),
        _bool(
            "chime_audio",
            "Chime audio",
            "Annuncio audio all'apertura",
            "Audio chime",
            6,
            4,
            ARCHIVE,
        ),
    ),
)

TABLES: tuple[Table, ...] = (ZONES_TABLE,)
