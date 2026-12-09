"""Bus modules section: sensors on the bus, keypads and inserters.

Section `bus_modules` starts at 10692. Its first 16 bytes hold two bitmasks per module family:
tamper reporting (bytes 0..7) and bus failure reporting (bytes 8..15). Byte 0 is for keypads,
byte 7 for inserters, and bit `n` is module `n`. The bitmask of installed modules is in the
extra segment `header` at 394 (keypads) and 401 (inserters). Then come, in this order:
  16..79    inserter LEDs, 8 inserters x 4 LEDs x 2 bytes (type, areas or output)
  80..87    inserter areas, 1 byte each
  88        inserter audio bitmask
  89..104   sirens and power supplies (not modelled)
  105..160  keypads, 7 x 8 bytes: scenarios (2), areas (1), 3 unused, options (2)
The sensors on the bus are in the extra segment `sensor_bus` at 19190: 32 x 4 bytes of options,
then 32 x 4 bytes of serial code.
Sirens, power supplies, input and output expanders, keys and the radio module are not modelled.
"""

from .communicator_codecs import choice, hex_param, members, param
from .model import Bits, Kind, Param, Table

SECTION = "bus_modules"
BASE = 10692
INSTALLED = 394
INSERTER_LEDS = BASE + 16
INSERTER_AREAS = BASE + 80
INSERTER_AUDIO = BASE + 88
KEYPADS = BASE + 105
KEYPAD_SIZE = 8
KEYPAD_FAMILY, INSERTER_FAMILY = 0, 7
NO_BUS_OFFSET = 8
SENSORS = 19190
SENSOR_COUNT = 32
SENSOR_SERIALS = SENSORS + 4 * SENSOR_COUNT
MAX_OUTPUTS = 76

(MODEL_TIMOTEO, MODEL_PRAESIDIO, MODEL_SCUDO, MODEL_TAURO, MODEL_VIDEO_TAURO) = range(5)
_SENSOR_MODELS = (
    choice(MODEL_TIMOTEO, "Timoteo 2T", "Timoteo 2T", "Timoteo 2T"),
    choice(MODEL_PRAESIDIO, "Praesidio 3T", "Praesidio 3T", "Praesidio 3T"),
    choice(MODEL_SCUDO, "Scudo 2T", "Scudo 2T", "Scudo 2T"),
    choice(MODEL_TAURO, "Tauro 2T", "Tauro 2T", "Tauro 2T"),
    choice(MODEL_VIDEO_TAURO, "VideoTauroIR", "VideoTauroIR", "VideoTauroIR"),
)
_MODEL_BY_SERIAL_PREFIX = {
    "42": MODEL_VIDEO_TAURO,
    "45": MODEL_TIMOTEO,
    "46": MODEL_TAURO,
    "48": MODEL_SCUDO,
}


def _model_param() -> Param:
    """The model is not stored: the first two digits of the serial code give it."""

    def read(image: bytes, index: int) -> int:
        serial = image[SENSOR_SERIALS + 4 * index : SENSOR_SERIALS + 4 * index + 4].hex().upper()
        if serial[:1] == "4" and image[SENSOR_SERIALS + 4 * index] not in (0x00, 0xFF):
            return _MODEL_BY_SERIAL_PREFIX.get(serial[:2], MODEL_PRAESIDIO)
        return MODEL_PRAESIDIO

    def write(buf: bytearray, index: int, value: int) -> None:
        raise ValueError("the sensor model follows from the serial code")

    return param(
        "model",
        "Modello",
        "Tipo di sensore, ricavato dal codice",
        "Model",
        Kind.ENUM,
        lambda i: Bits(SENSOR_SERIALS + 4 * i),
        choices=_SENSOR_MODELS,
        read=read,
        write=write,
    )


def _sensor(offset: int, **bits: int):
    return lambda i: Bits(SENSORS + 4 * i + offset, **bits)


def _model_in(*models: int):
    return lambda v: v["model"] in models


_SENSITIVITY = (
    choice(0, "Bassa", "Bassa", "Low"),
    choice(1, "Media", "Media", "Medium"),
    choice(2, "Normale", "Normale", "Normal"),
    choice(3, "Alta", "Alta", "High"),
)
_LED = (
    choice(0, "No", "Spento", "Off"),
    choice(8, "Solo LED allarme", "Solo in caso di allarme", "Alarm LED only"),
    choice(15, "Sì", "Sempre attivo", "On"),
)

BUS_SENSORS = Table(
    key="bus_sensors",
    section=SECTION,
    label_it="Sensori su bus",
    plain_it="Sensori collegati al bus",
    label_en="Bus sensors",
    count=SENSOR_COUNT,
    params=(
        _model_param(),
        hex_param(
            "serial_code",
            "Codice",
            "Codice seriale stampato sul sensore",
            "Serial code",
            lambda i: Bits(SENSOR_SERIALS + 4 * i, size=4),
            blank_when_unset=True,
        ),
        param(
            "pir_upper_sensitivity",
            "Sensibilità PIR Sup.",
            "Sensibilità dell'infrarosso alto",
            "Upper PIR sensitivity",
            Kind.ENUM,
            _sensor(0, width=2),
            choices=_SENSITIVITY,
        ),
        param(
            "pir_lower_sensitivity",
            "Sensibilità PIR Inf.",
            "Sensibilità dell'infrarosso basso",
            "Lower PIR sensitivity",
            Kind.ENUM,
            _sensor(0, shift=2, width=2),
            choices=_SENSITIVITY,
            applies=_model_in(MODEL_PRAESIDIO, MODEL_SCUDO),
        ),
        param(
            "microwave_range",
            "Portata",
            "Portata della microonda",
            "Range",
            Kind.ENUM,
            _sensor(0, shift=4, width=4),
            choices=tuple(
                choice(n, f"{(n + 1) * 10}%", f"{(n + 1) * 10}%", f"{(n + 1) * 10}%")
                for n in range(10)
            ),
            applies=_model_in(MODEL_TIMOTEO, MODEL_PRAESIDIO, MODEL_TAURO),
        ),
        param(
            "alarm_logic",
            "Logica allarme",
            "Quando il sensore dà allarme",
            "Alarm logic",
            Kind.ENUM,
            _sensor(1, width=3),
            choices=(
                choice(0, "OR/AND", "OR/AND", "OR/AND"),
                choice(1, "OR", "OR", "OR"),
                choice(2, "AND PIR1", "AND con PIR 1", "AND PIR1"),
                choice(3, "AND PIR2", "AND con PIR 2", "AND PIR2"),
                choice(4, "AAP", "AAP", "AAP"),
                choice(5, "PET", "PET", "PET"),
            ),
        ),
        param(
            "inertial_disabled",
            "Disabilita anti strappo inerziale",
            "Spegne l'antistrappo",
            "Inertial anti-tear disabled",
            Kind.BOOL,
            _sensor(1, shift=3, width=1),
            applies=_model_in(MODEL_TIMOTEO, MODEL_PRAESIDIO, MODEL_SCUDO),
        ),
        param(
            "microwave_disabled_when_disarmed",
            "Disabilita MW a impianto disinserito",
            "Spegne la microonda quando l'impianto è disinserito",
            "Microwave off when disarmed",
            Kind.BOOL,
            _sensor(1, shift=4, width=1),
            applies=lambda v: v["model"] != MODEL_VIDEO_TAURO,
        ),
        param(
            "buzzer",
            "Funzione Buzzer",
            "Quando il sensore emette il bip",
            "Buzzer",
            Kind.ENUM,
            _sensor(1, shift=5, width=2),
            choices=(
                choice(0, "Mai", "Mai", "Never"),
                choice(1, "Disinserito", "Solo a impianto disinserito", "When disarmed"),
                choice(3, "Sempre", "Sempre", "Always"),
            ),
            applies=_model_in(MODEL_TIMOTEO, MODEL_PRAESIDIO),
        ),
        param(
            "microwave_disabled",
            "Disabilita MW",
            "Spegne la microonda",
            "Microwave disabled",
            Kind.BOOL,
            _sensor(1, shift=7, width=1),
            applies=lambda v: v["model"] != MODEL_VIDEO_TAURO,
        ),
        param(
            "led_armed",
            "Funzionamento Led a impianto inserito",
            "Come lampeggia il LED con l'impianto inserito",
            "LED when armed",
            Kind.ENUM,
            _sensor(2, width=4),
            choices=_LED,
        ),
        param(
            "led_disarmed",
            "Funzionamento Led a impianto disinserito",
            "Come lampeggia il LED con l'impianto disinserito",
            "LED when disarmed",
            Kind.ENUM,
            _sensor(2, shift=4, width=4),
            choices=_LED,
        ),
        param(
            "bus_fault_report",
            "Gestione guasto bus",
            "Segnala se il sensore non risponde sul bus",
            "Bus fault reporting",
            Kind.BOOL,
            _sensor(3, width=1),
        ),
        param(
            "aux_zone",
            "Zona Aux",
            "Usa l'ingresso ausiliario del sensore come zona",
            "Auxiliary zone",
            Kind.BOOL,
            _sensor(3, shift=1, width=1),
            applies=_model_in(MODEL_TIMOTEO, MODEL_TAURO),
        ),
    ),
)


def _family_bit(base: int, family: int):
    """Bit `index` of the family byte `family`, in the group of bytes that starts at `base`."""
    return lambda i: Bits(base + family, shift=i, width=1)


def _module_flags(family: int) -> tuple[Param, ...]:
    return (
        param(
            "installed",
            "Programmato",
            "Il modulo è collegato al bus",
            "Installed",
            Kind.BOOL,
            _family_bit(INSTALLED, family),
        ),
        param(
            "tamper_report",
            "Gestione segnalazione manomissione",
            "Segnala la manomissione del modulo",
            "Tamper reporting",
            Kind.BOOL,
            _family_bit(BASE, family),
        ),
        param(
            "bus_fault_report",
            "Gestione segnalazione mancato collegamento su bus",
            "Segnala se il modulo non risponde sul bus",
            "Bus fault reporting",
            Kind.BOOL,
            _family_bit(BASE + NO_BUS_OFFSET, family),
        ),
    )


def _keypad(offset: int, **bits: int):
    return lambda i: Bits(KEYPADS + KEYPAD_SIZE * i + offset, **bits)


_KEYPAD_OPTIONS: tuple[tuple[str, str, str, str, int, int], ...] = (
    ("audio", "Abilita audio", "Audio della tastiera", "Audio", 6, 0),
    ("chime", "Chime", "Suono quando si apre una zona", "Chime", 6, 1),
    (
        "entry_delay_beep",
        "Bip ritardo ingresso",
        "Bip durante il ritardo di ingresso",
        "Entry delay beep",
        6,
        2,
    ),
    (
        "exit_delay_beep",
        "Bip ritardo uscita",
        "Bip durante il ritardo di uscita",
        "Exit delay beep",
        6,
        3,
    ),
    (
        "delayed_zone_notice",
        "Avviso zone ritardate",
        "Avvisa se ci sono zone ritardate",
        "Delayed zone notice",
        6,
        4,
    ),
    (
        "voice_mailbox",
        "Abilita segreteria vocale",
        "Messaggi vocali sulla tastiera",
        "Voice mailbox",
        6,
        5,
    ),
    ("alarm_beep", "Bip allarme", "Bip durante l'allarme", "Alarm beep", 6, 6),
    (
        "quick_forced_arming",
        "Inserimento Rapido Forzato",
        "Inserimento rapido anche con zone aperte",
        "Quick forced arming",
        6,
        7,
    ),
    (
        "quick_disarm_by_code",
        "Disinserimento rapido da codice",
        "Disinserisce subito digitando il codice",
        "Quick disarm by code",
        7,
        0,
    ),
    ("smartweb_zones", "Zone SmartWeb", "Zone visibili in SmartWeb", "SmartWeb zones", 7, 7),
)

KEYPADS_TABLE = Table(
    key="keypads",
    section=SECTION,
    label_it="Tastiere",
    plain_it="Tastiere sul bus",
    label_en="Keypads",
    count=7,
    params=(
        *_module_flags(KEYPAD_FAMILY),
        param(
            "scenarios",
            "Scenari",
            "Scenari che la tastiera può eseguire",
            "Scenarios",
            Kind.BITSET,
            _keypad(0, size=2, width=10),
            choices=members("Scenario", "Scenario", "Scenario", 10),
        ),
        param(
            "areas",
            "Aree",
            "Aree gestite dalla tastiera",
            "Areas",
            Kind.BITSET,
            _keypad(2),
            choices=members("Area", "Area", "Area", 8),
        ),
        *(
            param(k, it, plain, en, Kind.BOOL, _keypad(offset, shift=bit, width=1))
            for k, it, plain, en, offset, bit in _KEYPAD_OPTIONS
        ),
    ),
)


def _led(inserter: int, led: int, offset: int, **bits: int):
    return Bits(INSERTER_LEDS + 8 * inserter + 2 * led + offset, **bits)


_LED_TYPES = (
    choice(0, "Inutilizzato", "Non usato", "Unused"),
    choice(1, "Area", "Stato di un'area", "Area"),
    choice(2, "Uscita", "Stato di un'uscita", "Output"),
    choice(3, "Anomalia", "Anomalia", "Fault"),
    choice(4, "Allarme", "Allarme", "Alarm"),
)
_LED_COLOURS = (
    ("green", "Verde", "verde", "green"),
    ("red", "Rosso", "rosso", "red"),
    ("yellow", "Giallo", "giallo", "yellow"),
    ("orange", "Arancio", "arancione", "orange"),
)


def _led_params(led: int, colour: tuple[str, str, str, str]) -> tuple[Param, ...]:
    name, it, plain, en = colour
    key = f"led_{name}"
    return (
        param(
            f"{key}_function",
            f"LED {it}",
            f"Che cosa segnala il LED {plain}",
            f"{en.capitalize()} LED",
            Kind.ENUM,
            lambda i: _led(i, led, 0),
            choices=_LED_TYPES,
        ),
        param(
            f"{key}_areas",
            f"LED {it}, aree",
            f"Aree segnalate dal LED {plain}",
            f"{en.capitalize()} LED areas",
            Kind.BITSET,
            lambda i: _led(i, led, 1),
            choices=members("Area", "Area", "Area", 8),
            applies=lambda v: v[f"{key}_function"] == 1,
        ),
        param(
            f"{key}_output",
            f"LED {it}, uscita",
            f"Uscita segnalata dal LED {plain}",
            f"{en.capitalize()} LED output",
            Kind.INT,
            lambda i: _led(i, led, 1),
            minimum=1,
            maximum=MAX_OUTPUTS,
            applies=lambda v: v[f"{key}_function"] == 2,
        ),
    )


INSERTERS = Table(
    key="inserters",
    section=SECTION,
    label_it="Inseritori",
    plain_it="Inseritori a chiave o transponder",
    label_en="Inserters",
    count=8,
    params=(
        *_module_flags(INSERTER_FAMILY),
        param(
            "areas",
            "Aree",
            "Aree gestite dall'inseritore",
            "Areas",
            Kind.BITSET,
            lambda i: Bits(INSERTER_AREAS + i),
            choices=members("Area", "Area", "Area", 8),
        ),
        param(
            "audio",
            "Abilitazione audio",
            "Suoni dell'inseritore",
            "Audio",
            Kind.BOOL,
            lambda i: Bits(INSERTER_AUDIO, shift=i, width=1),
        ),
        *(p for led, colour in enumerate(_LED_COLOURS) for p in _led_params(led, colour)),
    ),
)

TABLES: tuple[Table, ...] = (BUS_SENSORS, KEYPADS_TABLE, INSERTERS)
