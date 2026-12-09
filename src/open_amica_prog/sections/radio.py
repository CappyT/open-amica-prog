"""Radio module (bus modules section): receivers, sensors, remotes, actuators, sirens, repeaters.

Layout from `RADIO` (12407), all lengths in bytes:
  receivers 4 x 2 | sensors 64 x 2 | remotes 32 x 8 | actuators 32 x 6 (two outputs of 3) |
  sensor codes 64 x 4 | remote codes 32 x 4 | actuator codes 32 x 4 |
  actuator output labels 64 x 16 | remote labels 32 x 16. The section ends at 15039.
Other bytes of the same devices live in extra segments:
  `siren_rf` 18402: a marker byte, then 4 siren slots x 4 bytes and 4 siren codes x 4 bytes
  `modbus_ex` 19098: 32 actuators x 2 bytes (function, flags); load control follows (bus_devices)
  `modbus_aux_ex` 19446: 64 actuator outputs x 5 bytes (voltage, areas)
  `radio_wt` 21005: a marker byte, then 5 bytes for each of 64 sensors, 32 remotes, 32 actuators
  and 4 sirens, then 5 repeater codes x 4 and 5 repeater records x 5 bytes.
The panel stores 4 siren slots; the vendor tool programs the first 2, so the table has 2 elements.
The meaning of several bytes depends on the device model, which the panel does not store: it
follows from the code of the device. Such a byte is split into one parameter for each meaning,
and `applies` tells which one the model uses. The parameter `model` is derived and read only.
"""

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

from .bus_devices import areas_param, module_flags, tones
from .communicator_codecs import choice, hex_param, param
from .model import Bits, Choice, Image, Kind, Param, Table
from .outputs import COMMAND_TYPES, EVENT_MODES, LOAD_TYPES

SECTION = "bus_modules"
RADIO = 12407
RECEIVER_FAMILY = 5
RECEIVERS = RADIO
SENSORS = RECEIVERS + 4 * 2
REMOTES = SENSORS + 64 * 2
ACTUATORS = REMOTES + 32 * 8
SENSOR_CODES = ACTUATORS + 32 * 6
REMOTE_CODES = SENSOR_CODES + 64 * 4
ACTUATOR_CODES = REMOTE_CODES + 32 * 4
ACTUATOR_LABELS = ACTUATOR_CODES + 32 * 4
REMOTE_LABELS = ACTUATOR_LABELS + 64 * 16
LABEL_LEN = 16
SIREN_RF = 18402
SIREN_RF_SLOTS = SIREN_RF + 1
SIREN_RF_CODES = SIREN_RF_SLOTS + 4 * 4
ACTUATOR_EX = 19098
ACTUATOR_AUX = 19446
WT = 21005
WT_RECORD = 5
WT_SENSORS, WT_REMOTES, WT_ACTUATORS, WT_SIRENS = 0, 64, 96, 128
WT_REPEATER_CODES = WT + 1 + WT_RECORD * 132
WT_REPEATERS = WT_REPEATER_CODES + 4 * 5

UNSET = 0xFF
MAX_ZONE = 64

Values = Mapping[str, Any]


def _wt(first: int, offset: int, **bits: int) -> Callable[[int], Bits]:
    return lambda i: Bits(WT + 1 + WT_RECORD * (first + i) + offset, **bits)


def _serial(base: int, plain: str, *, sensitive: bool = False) -> Param:
    p = hex_param(
        "serial_code",
        "Codice",
        plain,
        "Serial code",
        lambda i: Bits(base + 4 * i, size=4),
        blank_when_unset=True,
    )
    return replace(p, kind=Kind.DIGITS, sensitive=True) if sensitive else p


def _offset_int(locate: Callable[[int], Bits], offset: int):
    """Integer stored as `value - offset`."""

    def read(image: Image, index: int) -> int:
        return locate(index).read(image) + offset

    def write(buf: bytearray, index: int, value: int) -> None:
        locate(index).write(buf, int(value) - offset)

    return read, write


def _any_bits(locate: Callable[[int], Bits]):
    """Switch kept in a group of bits: set when any bit is set, written as all bits set."""

    def read(image: Image, index: int) -> bool:
        return locate(index).read(image) != 0

    def write(buf: bytearray, index: int, value: bool) -> None:
        bits = locate(index)
        bits.write(buf, bits.mask if value else 0)

    return read, write


def _hex_model(image: Image, base: int, index: int) -> str:
    raw = bytes(image[base + 4 * index : base + 4 * index + 4])
    return "" if raw[0] in (0x00, UNSET) else raw.hex().upper()


def _models(*models: int):
    return lambda v: v["model"] in models


# Receivers

CHANNELS = (
    choice(0, "Automatico", "Sceglie da solo il canale libero", "Automatic"),
    choice(1, "Canale 1", "Frequenza fissa 1", "Channel 1"),
    choice(2, "Canale 2", "Frequenza fissa 2", "Channel 2"),
    choice(3, "Canale 3", "Frequenza fissa 3", "Channel 3"),
)
BLINDING = (
    choice(0, "Archivio", "Solo nell'archivio eventi", "Log only"),
    choice(1, "Allarme", "Genera un allarme", "Alarm"),
)


def _receiver(offset: int, **bits: int):
    return lambda i: Bits(RECEIVERS + 2 * i + offset, **bits)


RECEIVERS_TABLE = Table(
    key="radio_receivers",
    section=SECTION,
    label_it="Ricevitori radio",
    plain_it="Ricevitori radio sul bus",
    label_en="Radio receivers",
    count=4,
    params=(
        *module_flags(RECEIVER_FAMILY),
        param(
            "blinding",
            "Accecamento",
            "Che cosa fa la centrale se un disturbo accieca il ricevitore",
            "Blinding",
            Kind.ENUM,
            _receiver(0, width=1),
            choices=BLINDING,
        ),
        param(
            "channel",
            "Canale di funzionamento",
            "Frequenza radio usata dal ricevitore",
            "Operating channel",
            Kind.ENUM,
            _receiver(0, shift=1, width=3),
            choices=CHANNELS,
        ),
        param(
            "node",
            "Nodo",
            "Numero di nodo del ricevitore",
            "Node",
            Kind.INT,
            _receiver(0, shift=4, width=4),
            minimum=0,
            maximum=15,
        ),
        areas_param(_receiver(1), "Aree del modulo"),
    ),
)

# Sensors

(
    SENSOR_TACTO,
    SENSOR_VIBRO,
    SENSOR_VELAR,
    SENSOR_TAURO_IR,
    SENSOR_PRAESIDIO,
    SENSOR_SCUDO,
) = range(6)
SENSOR_UNKNOWN, SENSOR_NONE = 254, 255
KNOWN_SENSORS = (
    SENSOR_TACTO,
    SENSOR_VIBRO,
    SENSOR_VELAR,
    SENSOR_TAURO_IR,
    SENSOR_PRAESIDIO,
    SENSOR_SCUDO,
)
SENSOR_MODELS = (
    choice(SENSOR_TACTO, "Tacto", "Tacto", "Tacto"),
    choice(SENSOR_VIBRO, "Vibro", "Vibro", "Vibro"),
    choice(SENSOR_VELAR, "Velar", "Velar", "Velar"),
    choice(SENSOR_TAURO_IR, "Tauro IR", "Tauro IR", "Tauro IR"),
    choice(SENSOR_PRAESIDIO, "Praesidio", "Praesidio", "Praesidio"),
    choice(SENSOR_SCUDO, "Scudo", "Scudo", "Scudo"),
    choice(SENSOR_UNKNOWN, "Sconosciuto", "Codice non riconosciuto", "Unknown"),
    choice(SENSOR_NONE, "Nessuno", "Posizione libera", "None"),
)
_DISTINCT_MODELS = {
    ("D", "0"): SENSOR_TACTO,
    ("D", "1"): SENSOR_VIBRO,
    ("D", "2"): SENSOR_TAURO_IR,
    ("E", "0"): SENSOR_PRAESIDIO,
    ("E", "1"): SENSOR_SCUDO,
}


def _sensor_model(image: Image, index: int) -> int:
    """Model from the first two hex digits of the code: D0 D1 D2 E0 E1, other E codes are Velar."""
    code = _hex_model(image, SENSOR_CODES, index)
    if not code:
        return SENSOR_NONE
    head = code[:2]
    if head == "FE":
        return SENSOR_NONE
    if head[0] == "D":
        return _DISTINCT_MODELS.get((head[0], head[1]), SENSOR_TACTO)
    if head[0] == "E":
        return _DISTINCT_MODELS.get((head[0], head[1]), SENSOR_VELAR)
    return SENSOR_UNKNOWN


def _read_only_model(derive: Callable[[Image, int], int], what: str):
    def write(buf: bytearray, index: int, value: int) -> None:
        raise ValueError(f"the {what} model follows from the code")

    return derive, write


def _model_param(
    derive: Callable[[Image, int], int],
    locate: Callable[[int], Bits],
    choices: tuple[Choice, ...],
    plain: str,
    what: str,
) -> Param:
    read, write = _read_only_model(derive, what)
    return param(
        "model",
        "Modello",
        plain,
        "Model",
        Kind.ENUM,
        locate,
        choices=choices,
        read=read,
        write=write,
    )


SLEEP_TIMES = (
    choice(0, "Nessuno", "Sempre attivo", "None"),
    choice(1, "30 s", "30 secondi", "30 s"),
    choice(2, "60 s", "60 secondi", "60 s"),
    choice(3, "120 s", "120 secondi", "120 s"),
)
SENSOR_LED = (
    choice(0, "Solo walk test", "Solo in prova di passaggio", "Walk test only"),
    choice(1, "Sempre", "Sempre attivo", "Always"),
    choice(2, "Solo led allarme", "Solo in caso di allarme", "Alarm LED only"),
)
SHOCK_SENSITIVITY = (
    choice(0, "Bassa", "Bassa", "Low"),
    choice(1, "Media", "Media", "Medium"),
    choice(2, "Normale", "Normale", "Normal"),
    choice(3, "Alta", "Alta", "High"),
)
ALARM_MODES = (
    choice(0, "Standard", "Standard", "Standard"),
    choice(1, "PET", "Modo PET, per chi ha animali", "Pet"),
)
MICROWAVE_RANGE = tuple(
    choice(n, f"{(n + 1) * 10}%", f"{(n + 1) * 10}%", f"{(n + 1) * 10}%") for n in range(10)
)


def _s(offset: int, **bits: int):
    return lambda i: Bits(SENSORS + 2 * i + offset, **bits)


def _sensor_b3(shift: int, width: int):
    return _wt(WT_SENSORS, 3, shift=shift, width=width)


def _sensor_b4(shift: int, width: int):
    return _wt(WT_SENSORS, 4, shift=shift, width=width)


def _sensor_params() -> tuple[Param, ...]:
    aux_b3 = (SENSOR_TACTO, SENSOR_VIBRO)
    led_flag = (SENSOR_TACTO, SENSOR_VIBRO, SENSOR_TAURO_IR)
    pulses = (SENSOR_TACTO, SENSOR_VIBRO, SENSOR_VELAR)
    newer = (SENSOR_VELAR, SENSOR_PRAESIDIO, SENSOR_SCUDO)
    pro = (SENSOR_PRAESIDIO, SENSOR_SCUDO)
    shock_pulses_read, shock_pulses_write = _offset_int(_sensor_b4(0, 3), 1)
    praesidio_ir = (_sensor_b3(0, 2), _sensor_b3(2, 2))
    ir_upper_read, ir_upper_write = _any_bits(praesidio_ir[0])
    ir_lower_read, ir_lower_write = _any_bits(praesidio_ir[1])
    return (
        _serial(SENSOR_CODES, "Codice stampato sul sensore"),
        _model_param(
            _sensor_model,
            lambda i: Bits(SENSOR_CODES + 4 * i),
            SENSOR_MODELS,
            "Tipo di sensore, ricavato dal codice",
            "sensor",
        ),
        param(
            "receiver",
            "Ricevitore",
            "Ricevitore che gestisce il sensore",
            "Receiver",
            Kind.INT,
            _s(1, width=4),
            minimum=1,
            maximum=4,
        ),
        param(
            "supervision",
            "Supervisione",
            "Segnala se il sensore non si fa sentire",
            "Supervision",
            Kind.BOOL,
            _s(1, shift=4, width=1),
        ),
        param(
            "microwave_disabled",
            "Disabilita MW",
            "Spegne la microonda",
            "Microwave disabled",
            Kind.BOOL,
            _s(1, shift=5, width=1),
        ),
        param(
            "microwave_disabled_when_disarmed",
            "Disabilita MW a impianto disinserito",
            "Spegne la microonda quando l'impianto è disinserito",
            "Microwave off when disarmed",
            Kind.BOOL,
            _s(1, shift=6, width=1),
        ),
        param(
            "inertial_disabled",
            "Disabilita anti strappo inerziale",
            "Spegne l'antistrappo",
            "Inertial anti-tear disabled",
            Kind.BOOL,
            _s(1, shift=7, width=1),
        ),
        param(
            "supervision_hours",
            "Durata supervisione",
            "Ore senza segnali prima del guasto",
            "Supervision time",
            Kind.INT,
            _s(0),
            minimum=1,
            maximum=15,
            unit="h",
            applies=_models(SENSOR_UNKNOWN, SENSOR_NONE),
        ),
        param(
            "missed_pings",
            "Numero di ping attesi prima della mancata connessione",
            "Controlli radio persi prima del guasto",
            "Missed pings",
            Kind.INT,
            _s(0),
            minimum=3,
            maximum=15,
            applies=_models(*KNOWN_SENSORS),
        ),
        param(
            "ping_interval",
            "Intervallo di ping",
            "Ogni quanto il sensore si fa sentire",
            "Ping interval",
            Kind.INT,
            _wt(WT_SENSORS, 0),
            minimum=1,
            maximum=100,
            unit="s",
            applies=_models(*KNOWN_SENSORS),
        ),
        param(
            "repeater",
            "Utilizza ripetitore",
            "Il sensore passa da un ripetitore",
            "Use repeater",
            Kind.BOOL,
            _wt(WT_SENSORS, 4, shift=7, width=1),
            applies=_models(*KNOWN_SENSORS),
        ),
        param(
            "repeater_number",
            "Numero ripetitore",
            "Ripetitore usato dal sensore",
            "Repeater number",
            Kind.INT,
            _wt(WT_SENSORS, 2, width=4),
            minimum=1,
            maximum=5,
            applies=lambda v: v["model"] in KNOWN_SENSORS and v["repeater"],
        ),
        param(
            "aux_zone",
            "Utilizzo zona radio differente per ingresso AUX",
            "Zona radio dell'ingresso ausiliario, 0 se è la stessa del sensore",
            "Auxiliary input zone",
            Kind.INT,
            _wt(WT_SENSORS, 1),
            minimum=0,
            maximum=MAX_ZONE,
            applies=_models(*pulses),
        ),
        param(
            "main_input",
            "Abilita reed interno/ingresso EXT",
            "Usa il contatto interno o l'ingresso esterno",
            "Main input",
            Kind.BOOL,
            _sensor_b3(2, 1),
            applies=_models(SENSOR_TACTO),
        ),
        param(
            "aux_input",
            "Abilita ingresso AUX",
            "Usa l'ingresso ausiliario",
            "Auxiliary input",
            Kind.BOOL,
            _sensor_b3(1, 1),
            applies=_models(*aux_b3),
        ),
        param(
            "velar_aux_input",
            "Abilita ingresso AUX",
            "Usa l'ingresso ausiliario",
            "Auxiliary input",
            Kind.BOOL,
            _sensor_b4(0, 1),
            applies=_models(SENSOR_VELAR),
        ),
        param(
            "aux_pulses",
            "Numero impulsi ingresso AUX",
            "Impulsi che fanno scattare l'ingresso ausiliario",
            "Auxiliary input pulses",
            Kind.INT,
            _sensor_b3(4, 4),
            minimum=1,
            maximum=15,
            applies=_models(*pulses),
        ),
        param(
            "led_always",
            "Utilizzo led di segnalazione",
            "Il LED segnala sempre, non solo in prova di passaggio",
            "LED always on",
            Kind.BOOL,
            _sensor_b3(0, 1),
            applies=_models(*led_flag),
        ),
        param(
            "led_mode",
            "Utilizzo led di segnalazione",
            "Quando il LED del sensore segnala",
            "LED mode",
            Kind.ENUM,
            _sensor_b4(1, 2),
            choices=SENSOR_LED,
            applies=_models(*newer),
        ),
        param(
            "shock_sensitivity",
            "Sensibilità di rivelazione",
            "Sensibilità dell'urto",
            "Shock sensitivity",
            Kind.ENUM,
            _sensor_b3(2, 2),
            choices=SHOCK_SENSITIVITY,
            applies=_models(SENSOR_VIBRO),
        ),
        param(
            "shock_pulses",
            "Numero impulsi sensore shock",
            "Urti che fanno scattare l'allarme",
            "Shock pulses",
            Kind.INT,
            _sensor_b4(0, 3),
            minimum=1,
            maximum=8,
            read=shock_pulses_read,
            write=shock_pulses_write,
            applies=_models(SENSOR_VIBRO),
        ),
        param(
            "ir_high",
            "Sensibilità di rivelazione",
            "Sensibilità alta dell'infrarosso",
            "High IR sensitivity",
            Kind.BOOL,
            _sensor_b3(0, 1),
            applies=_models(SENSOR_VELAR),
        ),
        param(
            "tauro_ir_high",
            "Sensibilità di rivelazione",
            "Sensibilità alta dell'infrarosso",
            "High IR sensitivity",
            Kind.BOOL,
            _sensor_b3(1, 1),
            applies=_models(SENSOR_TAURO_IR),
        ),
        param(
            "ir_upper_high",
            "Sensibilità di rivelazione IR Sup.",
            "Sensibilità alta dell'infrarosso alto",
            "High upper IR sensitivity",
            Kind.BOOL,
            praesidio_ir[0],
            read=ir_upper_read,
            write=ir_upper_write,
            applies=_models(*pro),
        ),
        param(
            "ir_lower_high",
            "Sensibilità di rivelazione IR Inf.",
            "Sensibilità alta dell'infrarosso basso",
            "High lower IR sensitivity",
            Kind.BOOL,
            praesidio_ir[1],
            read=ir_lower_read,
            write=ir_lower_write,
            applies=_models(*pro),
        ),
        param(
            "microwave_range",
            "Sensibilità di rivelazione MW",
            "Portata della microonda",
            "Microwave range",
            Kind.ENUM,
            _sensor_b3(4, 4),
            choices=MICROWAVE_RANGE,
            applies=_models(*pro),
        ),
        param(
            "alarm_mode",
            "Modo di funzionamento",
            "Modo normale o modo PET",
            "Alarm mode",
            Kind.ENUM,
            _sensor_b4(0, 1),
            choices=ALARM_MODES,
            applies=_models(*pro),
        ),
        param(
            "sleep_time",
            "Tempo inibizione",
            "Pausa del sensore dopo un allarme",
            "Inhibit time",
            Kind.ENUM,
            _sensor_b4(4, 2),
            choices=SLEEP_TIMES,
            applies=_models(*newer),
        ),
        param(
            "tauro_sleep_time",
            "Tempo inibizione",
            "Pausa del sensore dopo un allarme",
            "Inhibit time",
            Kind.ENUM,
            _sensor_b3(2, 2),
            choices=SLEEP_TIMES,
            applies=_models(SENSOR_TAURO_IR),
        ),
        param(
            "buzzer",
            "Abilita buzzer",
            "Il sensore emette il bip",
            "Buzzer",
            Kind.BOOL,
            _sensor_b4(3, 1),
            applies=_models(SENSOR_PRAESIDIO),
        ),
        param(
            "mask",
            "Abilita MASK",
            "Segnala se qualcuno copre il sensore",
            "Mask",
            Kind.BOOL,
            _sensor_b4(6, 1),
            applies=_models(*newer),
        ),
    )


RADIO_SENSORS = Table(
    key="radio_sensors",
    section=SECTION,
    label_it="Sensori radio",
    plain_it="Sensori senza fili",
    label_en="Radio sensors",
    count=64,
    params=_sensor_params(),
)

# Remotes

REMOTE_FUNCTIONS = (
    choice(0, "Nessuna", "Il tasto non fa nulla", "None"),
    choice(1, "Inserimento", "Inserisce le aree", "Arm"),
    choice(2, "Disinserimento", "Disinserisce le aree", "Disarm"),
    choice(3, "Ins./Dis.", "Inserisce o disinserisce a ogni pressione", "Arm or disarm"),
    choice(4, "Interrogazione", "Mostra lo stato delle aree", "Query"),
    choice(5, "Comando", "Attiva o disattiva un'uscita", "Command"),
    choice(6, "Comando att.", "Attiva o disattiva l'uscita di un attuatore", "Actuator command"),
    choice(7, "Scenario", "Avvia uno scenario", "Scenario"),
    choice(8, "Rapina", "Dà l'allarme di rapina", "Robbery"),
)
(
    F_NONE,
    F_ARM,
    F_DISARM,
    F_ARM_DISARM,
    F_QUERY,
    F_COMMAND,
    F_ACTUATOR,
    F_SCENARIO,
    F_ROBBERY,
) = range(9)


def _button(button: int, offset: int, **bits: int):
    return lambda i: Bits(REMOTES + 8 * i + 2 * (button - 1) + offset, **bits)


def _button_params(n: int) -> tuple[Param, ...]:
    function = f"button_{n}_function"
    lbl_it, lbl_en = f" (tasto {n})", f" (button {n})"
    plain = f" del tasto {n}"

    def when(*functions: int):
        return lambda v: v[function] in functions

    return (
        param(
            function,
            f"Funzione{lbl_it}",
            f"Che cosa fa il tasto {n}",
            f"Function{lbl_en}",
            Kind.ENUM,
            _button(n, 0, shift=4, width=4),
            choices=REMOTE_FUNCTIONS,
        ),
        param(
            f"button_{n}_siren_signal",
            f"Sirena Ins/Dis{lbl_it}",
            f"Fa suonare le sirene all'inserimento e al disinserimento{plain}",
            f"Siren on arm and disarm{lbl_en}",
            Kind.BOOL,
            _button(n, 0, width=1),
            applies=when(F_ARM, F_DISARM, F_ARM_DISARM),
        ),
        param(
            f"button_{n}_robbery_siren",
            f"Attiva sirene{lbl_it}",
            f"Fa suonare la sirena durante la rapina{plain}",
            f"Robbery siren{lbl_en}",
            Kind.BOOL,
            _button(n, 0, width=1),
            applies=when(F_ROBBERY),
        ),
        param(
            f"button_{n}_forced_arm",
            f"Ins. forz.{lbl_it}",
            f"Inserisce anche con zone aperte{plain}",
            f"Forced arming{lbl_en}",
            Kind.BOOL,
            _button(n, 0, shift=1, width=1),
            applies=when(F_ARM, F_ARM_DISARM),
        ),
        areas_param(
            _button(n, 1),
            f"Aree{plain}",
            key=f"button_{n}_areas",
            applies=when(F_ARM, F_DISARM, F_ARM_DISARM, F_QUERY, F_ROBBERY),
        ),
        param(
            f"button_{n}_command",
            f"Comando{lbl_it}",
            f"Uscita comandata{plain}",
            f"Command output{lbl_en}",
            Kind.INT,
            _button(n, 1),
            minimum=1,
            maximum=76,
            applies=when(F_COMMAND),
        ),
        param(
            f"button_{n}_actuator_output",
            f"Comando att.{lbl_it}",
            f"Uscita dell'attuatore comandata{plain}",
            f"Actuator output{lbl_en}",
            Kind.INT,
            _button(n, 1),
            minimum=1,
            maximum=64,
            applies=when(F_ACTUATOR),
        ),
        param(
            f"button_{n}_scenario",
            f"Scenario{lbl_it}",
            f"Scenario avviato{plain}",
            f"Scenario{lbl_en}",
            Kind.INT,
            _button(n, 1),
            minimum=1,
            maximum=10,
            applies=when(F_SCENARIO),
        ),
    )


RADIO_REMOTES = Table(
    key="radio_remotes",
    section=SECTION,
    label_it="Radiocomandi",
    plain_it="Radiocomandi a 4 tasti",
    label_en="Radio remotes",
    count=32,
    params=(
        _serial(REMOTE_CODES, "Codice stampato sul radiocomando", sensitive=True),
        param(
            "description",
            "Descrizione",
            "Nome del radiocomando",
            "Description",
            Kind.TEXT,
            lambda i: Bits(REMOTE_LABELS + LABEL_LEN * i, size=LABEL_LEN),
        ),
        param(
            "sms_on_arm_disarm",
            "Invio SMS Ins./Dis.",
            "Manda un SMS a ogni inserimento e disinserimento",
            "SMS on arm and disarm",
            Kind.BOOL,
            _button(1, 0, shift=2, width=1),
        ),
        param(
            "temporary",
            "Temporaneo",
            "Radiocomando abilitato solo a certe ore",
            "Temporary",
            Kind.BOOL,
            _button(1, 0, shift=3, width=1),
        ),
        *(p for n in range(1, 5) for p in _button_params(n)),
    ),
)

# Actuators

(
    A_RADIO_ONE,
    A_RADIO_TWO,
    A_WIRED_ONE,
    A_WIRED_TWO,
    A_THERMOSTAT_EXT_ONE,
    A_THERMOSTAT_EXT_TWO,
    A_THERMOSTAT_EXT_NONE,
    A_THERMOSTAT_ONE,
    A_THERMOSTAT_TWO,
    A_THERMOSTAT_NONE,
    A_WIRED_DIMMER,
    A_DIN_FOUR,
    A_DIN_AUX_FOUR,
    A_LOAD_TWO,
    A_LOAD_FOUR,
    A_LOAD_AUX_FOUR,
    A_SHUTTER_503,
    A_LIGHTS_503,
    A_SHUTTER_220,
    A_LIGHTS_220,
    A_WIRED_LIGHTS_DIMMER,
    A_SHUTTER_RADIO,
    A_LIGHTS_RADIO,
) = range(23)
_ACTUATOR_NAMES = (
    "Attuat. radio presa passante, 1 uscita",
    "Attuat. radio con 2 uscite",
    "Attuat. bus con 1 uscita",
    "Attuat. bus con 2 uscite",
    "Termostato bus da esterno, 1 uscita",
    "Termostato bus da esterno, 2 uscite",
    "Termostato bus da esterno, senza uscite",
    "Termostato bus, 1 uscita",
    "Termostato bus, 2 uscite",
    "Termostato bus, senza uscite",
    "Attuat. bus con dimmer, 2 uscite",
    "Attuat. bus barra DIN, 4 uscite",
    "Attuat. bus barra DIN con ingressi, 4 uscite",
    "Controllo carichi, 2 uscite",
    "Controllo carichi, 4 uscite",
    "Controllo carichi con ingressi, 4 uscite",
    "Attuat. bus tapparella micro",
    "Attuat. bus luci micro",
    "Attuat. bus tapparella slim",
    "Attuat. bus luci slim",
    "Attuat. bus luci dimmer",
    "Attuat. radio tapparella slim",
    "Attuat. radio luci slim",
)
ACTUATOR_MODELS = tuple(choice(n, name, name, name) for n, name in enumerate(_ACTUATOR_NAMES))
LOAD_MODELS = (A_LOAD_TWO, A_LOAD_FOUR, A_LOAD_AUX_FOUR)
SHUTTER_MODELS = (A_SHUTTER_503, A_SHUTTER_220, A_SHUTTER_RADIO)
FUNCTION_MODELS = (A_WIRED_DIMMER, A_DIN_FOUR, A_DIN_AUX_FOUR, A_WIRED_LIGHTS_DIMMER)
SHUTTER_MODULE_MODELS = (A_WIRED_TWO, A_WIRED_DIMMER, A_DIN_FOUR, A_DIN_AUX_FOUR, *SHUTTER_MODELS)

_CODE_MODELS = {
    "51": A_LOAD_FOUR,
    "52": A_LOAD_TWO,
    "53": A_LOAD_TWO,
    "54": A_WIRED_LIGHTS_DIMMER,
    "55": A_WIRED_TWO,
    "56": A_THERMOSTAT_TWO,
    "57": A_THERMOSTAT_EXT_TWO,
    "58": A_WIRED_DIMMER,
    "59": A_DIN_FOUR,
    "61": A_LOAD_AUX_FOUR,
    "65": A_WIRED_ONE,
    "69": A_DIN_AUX_FOUR,
    "70": A_SHUTTER_503,
    "71": A_LIGHTS_503,
    "72": A_SHUTTER_220,
    "73": A_LIGHTS_220,
    "76": A_THERMOSTAT_NONE,
}
FUNCTIONS = (
    choice(0, "Non definita", "Nessuna funzione scelta", "Undefined"),
    choice(1, "Tapparelle", "Comanda tapparelle", "Shutters"),
    choice(2, "Luci", "Comanda luci", "Lights"),
)
AUX_KEYS = (
    choice(0, "A/C centralizzata", "Apre e chiude tutto", "Central open and close"),
    choice(1, "Blocco/Stop", "Ferma la tapparella", "Stop"),
)


def _actuator_out(i: int) -> int:
    return ACTUATORS + 6 * i


def _actuator_model(image: Image, index: int) -> int:
    """Model from the code, the receiver number and the number of outputs of the actuator."""
    first = image[_actuator_out(index)]
    receiver, two_outputs = (first >> 4) & 7, bool(first & 8)
    code = _hex_model(image, ACTUATOR_CODES, index)
    default = A_WIRED_TWO
    if code and receiver == 0:
        return _CODE_MODELS.get(code[:2], default)
    if code and receiver > 0:
        if code[0] == "A":
            return A_SHUTTER_RADIO if code[1] == "0" else A_LIGHTS_RADIO
        return default
    if receiver > 0:
        return A_RADIO_TWO if two_outputs else A_RADIO_ONE
    return A_RADIO_ONE


def _ex(offset: int, **bits: int):
    return lambda i: Bits(ACTUATOR_EX + 2 * i + offset, **bits)


def _read_offset(image: Image, index: int) -> int:
    raw = Bits(ACTUATOR_EX + 2 * index, width=4).read(image)
    if raw == 15:
        return 0
    return -((raw & 7) + 1) if raw & 8 else raw & 7


def _write_offset(buf: bytearray, index: int, value: int) -> None:
    if not -7 <= value <= 7:
        raise ValueError("the temperature offset is from -7 to 7")
    Bits(ACTUATOR_EX + 2 * index, width=4).write(buf, value if value >= 0 else -value - 1 + 8)


def _out_bit(n: int, offset: int, shift: int, width: int = 1):
    return lambda i: Bits(_actuator_out(i) + 3 * (n - 1) + offset, shift=shift, width=width)


def _ex_bits(n: int, low_bit: int, high_bit: int):
    """Bit `low_bit` for output 1 and `high_bit` for output 2 of byte 1 of the actuator flags."""
    return lambda i: Bits(ACTUATOR_EX + 2 * i + 1, shift=low_bit if n == 1 else high_bit, width=1)


def _dimmable_codec(n: int):
    """Output flag "dimmable". A one output actuator also keeps the flag in its output record."""
    flag = _ex_bits(n, 5, 7)

    def read(image: Image, index: int) -> bool:
        return bool(flag(index).read(image))

    def write(buf: bytearray, index: int, value: bool) -> None:
        flag(index).write(buf, int(bool(value)))
        if not buf[_actuator_out(index)] & 8:
            _out_bit(n, 0, 0)(index).write(buf, int(bool(value)))

    return read, write


def _read_only(what: str):
    def write(buf: bytearray, index: int, value: Any) -> None:
        raise ValueError(f"the {what} cannot be changed: the panel tool never leaves it set")

    return write


def _flag_pair(low_bit: int, high_bit: int):
    """A switch kept in two bits of byte 1 of the actuator flags: read from one, written to both."""

    def read(image: Image, index: int) -> bool:
        return bool(Bits(ACTUATOR_EX + 2 * index + 1, shift=low_bit, width=1).read(image))

    def write(buf: bytearray, index: int, value: bool) -> None:
        bits = Bits(ACTUATOR_EX + 2 * index + 1, shift=low_bit, width=1)
        other = Bits(ACTUATOR_EX + 2 * index + 1, shift=high_bit, width=1)
        bits.write(buf, int(bool(value)))
        other.write(buf, int(bool(value)))

    return read, write


_low_power_read, _low_power_write = _flag_pair(5, 7)
_dc_read, _dc_write = _flag_pair(4, 6)


def _output_params(n: int) -> tuple[Param, ...]:
    pre = f"out{n}_"
    lbl_it, lbl_en = f" (uscita {n})", f" (output {n})"
    plain = f" dell'uscita {n}"
    dimmable_read, dimmable_write = _dimmable_codec(n)

    def load(v: Values) -> bool:
        return bool(v[pre + "load_control"]) or v["model"] in LOAD_MODELS

    return (
        param(
            pre + "command_type",
            f"Tipo comando{lbl_it}",
            f"Che cosa comanda l'uscita {n}",
            f"Command type{lbl_en}",
            Kind.ENUM,
            _out_bit(n, 1, 0, 8),
            choices=COMMAND_TYPES,
            applies=lambda v: not load(v),
        ),
        param(
            pre + "load_type",
            f"Tipo carico{lbl_it}",
            f"Che carico è collegato all'uscita {n}",
            f"Load type{lbl_en}",
            Kind.ENUM,
            _out_bit(n, 1, 0, 8),
            choices=LOAD_TYPES,
            applies=load,
        ),
        param(
            pre + "load_control",
            f"Controllo carichi{lbl_it}",
            f"L'uscita {n} è sotto controllo carichi",
            f"Load control{lbl_en}",
            Kind.BOOL,
            _wt(WT_ACTUATORS, 3, shift=n - 1, width=1),
            write=_read_only("load control flag"),
        ),
        param(
            pre + "pulse",
            f"Tipo uscita{lbl_it}",
            f"Uscita {n} a impulso invece che fissa",
            f"Pulse output{lbl_en}",
            Kind.BOOL,
            _out_bit(n, 0, 0),
            applies=lambda v: bool(v["two_outputs"]),
        ),
        param(
            pre + "clip",
            f"Funzione CLIP{lbl_it}",
            f"Comando con squillo gratuito{plain}",
            f"CLIP function{lbl_en}",
            Kind.BOOL,
            _out_bit(n, 0, 1),
        ),
        param(
            pre + "climate",
            f"Uscita clima{lbl_it}",
            f"Uscita {n} per il termostato della tastiera",
            f"Climate output{lbl_en}",
            Kind.BOOL,
            _out_bit(n, 0, 2),
        ),
        param(
            pre + "event_mode",
            f"Modo evento{lbl_it}",
            f"Come si combinano gli eventi{plain}",
            f"Event mode{lbl_en}",
            Kind.ENUM,
            _out_bit(n, 0, 7),
            choices=EVENT_MODES,
        ),
        param(
            pre + "duration",
            f"Durata{lbl_it}",
            f"Durata dell'impulso{plain}",
            f"Duration{lbl_en}",
            Kind.INT,
            _out_bit(n, 2, 0, 8),
            minimum=1,
            maximum=240,
            unit="s",
            applies=lambda v: bool(v["two_outputs"]) and bool(v[pre + "pulse"]),
        ),
        param(
            pre + "dimmable",
            f"Dimmerabile{lbl_it}",
            f"Luce regolabile{plain}",
            f"Dimmable{lbl_en}",
            Kind.BOOL,
            _ex_bits(n, 5, 7),
            read=dimmable_read,
            write=dimmable_write,
            applies=lambda v: v["model"] in FUNCTION_MODELS and v["function"] != 1,
        ),
        param(
            pre + "remote_load_activation",
            f"Abilita comando remoto{lbl_it}",
            f"Si può riattaccare il carico da remoto{plain}",
            f"Remote load activation{lbl_en}",
            Kind.BOOL,
            _ex_bits(n, 5, 7),
            applies=lambda v: v["model"] in LOAD_MODELS,
        ),
        param(
            pre + "timed_by_zone",
            f"Attivazione temporizzata da zona{lbl_it}",
            f"Una zona accende l'uscita {n} per un tempo",
            f"Timed by zone{lbl_en}",
            Kind.BOOL,
            _ex_bits(n, 0, 1),
        ),
        param(
            pre + "voltage",
            f"Tensione di funzionamento{lbl_it}",
            f"Tensione{plain}",
            f"Operating voltage{lbl_en}",
            Kind.INT,
            lambda i: Bits(ACTUATOR_AUX + 10 * i + 5 * (n - 1)),
            minimum=1,
            maximum=250,
            unit="V",
        ),
        areas_param(
            lambda i: Bits(ACTUATOR_AUX + 10 * i + 5 * (n - 1) + 1),
            f"Aree{plain}",
            key=pre + "areas",
        ),
        param(
            pre + "description",
            f"Descrizione{lbl_it}",
            f"Nome{plain}",
            f"Description{lbl_en}",
            Kind.TEXT,
            lambda i: Bits(ACTUATOR_LABELS + LABEL_LEN * (2 * i + n - 1), size=LABEL_LEN),
        ),
    )


RADIO_ACTUATORS = Table(
    key="radio_actuators",
    section=SECTION,
    label_it="Moduli domotici",
    plain_it="Attuatori e termostati radio e su bus",
    label_en="Actuators",
    count=32,
    params=(
        _serial(ACTUATOR_CODES, "Codice stampato sull'attuatore"),
        _model_param(
            _actuator_model,
            lambda i: Bits(ACTUATOR_CODES + 4 * i),
            ACTUATOR_MODELS,
            "Tipo di attuatore, ricavato dal codice",
            "actuator",
        ),
        param(
            "receiver",
            "Ricevitore",
            "Ricevitore radio, 0 se l'attuatore è sul bus",
            "Receiver",
            Kind.INT,
            lambda i: Bits(_actuator_out(i), shift=4, width=3),
            minimum=0,
            maximum=4,
        ),
        param(
            "two_outputs",
            "Tipo attuatore",
            "L'attuatore ha due uscite",
            "Two outputs",
            Kind.BOOL,
            lambda i: Bits(_actuator_out(i), shift=3, width=1),
        ),
        param(
            "ping_interval",
            "Intervallo di ping",
            "Ogni quanto l'attuatore si fa sentire",
            "Ping interval",
            Kind.INT,
            _wt(WT_ACTUATORS, 0),
            minimum=1,
            maximum=100,
            unit="s",
        ),
        param(
            "repeater_number",
            "Numero ripetitore",
            "Ripetitore usato dall'attuatore, 0 se nessuno",
            "Repeater number",
            Kind.INT,
            _wt(WT_ACTUATORS, 2, width=4),
            minimum=0,
            maximum=5,
        ),
        param(
            "function",
            "Funzione",
            "Che cosa comanda il modulo",
            "Function",
            Kind.ENUM,
            _ex(0, shift=4, width=3),
            choices=FUNCTIONS,
            applies=_models(*FUNCTION_MODELS, *LOAD_MODELS),
        ),
        param(
            "temperature_offset",
            "Offset temperatura",
            "Correzione della temperatura misurata",
            "Temperature offset",
            Kind.INT,
            _ex(0, width=4),
            minimum=-7,
            maximum=7,
            read=_read_offset,
            write=_write_offset,
            applies=_models(A_THERMOSTAT_TWO),
        ),
        param(
            "shutter_module",
            "Modulo Tapparella",
            "Il modulo comanda una tapparella",
            "Shutter module",
            Kind.BOOL,
            _ex(0, shift=7, width=1),
            applies=_models(*SHUTTER_MODULE_MODELS),
        ),
        param(
            "dc",
            "Funzionamento",
            "Le uscite lavorano in corrente continua",
            "DC outputs",
            Kind.BOOL,
            _ex(1, shift=4, width=1),
            read=_dc_read,
            write=_dc_write,
            applies=_models(A_WIRED_DIMMER, A_WIRED_LIGHTS_DIMMER),
        ),
        param(
            "low_power",
            "Attivazione low power",
            "Motore della tapparella a bassa potenza",
            "Low power",
            Kind.BOOL,
            _ex(1, shift=5, width=1),
            read=_low_power_read,
            write=_low_power_write,
            applies=lambda v: v["model"] in FUNCTION_MODELS and v["function"] == 1,
        ),
        param(
            "aux_keys",
            "Funzione tasti Aux",
            "Che cosa fanno i tasti ausiliari",
            "Auxiliary keys",
            Kind.ENUM,
            _ex(1, shift=5, width=1),
            choices=AUX_KEYS,
            applies=_models(*SHUTTER_MODELS),
        ),
        param(
            "aux_zone_1",
            "Zona Aux 1",
            "Il primo ingresso ausiliario è una zona",
            "Auxiliary zone 1",
            Kind.BOOL,
            _ex(1, shift=2, width=1),
            applies=_models(A_SHUTTER_503, A_LIGHTS_503),
        ),
        param(
            "pulse_zone_2",
            "Zona Pulse 2",
            "Il secondo ingresso è una zona a impulso",
            "Pulse zone 2",
            Kind.BOOL,
            _ex(1, shift=3, width=1),
            applies=_models(A_SHUTTER_503),
        ),
        param(
            "aux_zone_2",
            "Zona Aux 2",
            "Il secondo ingresso ausiliario è una zona",
            "Auxiliary zone 2",
            Kind.BOOL,
            _ex(1, shift=3, width=1),
            applies=_models(A_LIGHTS_503),
        ),
        *(p for n in (1, 2) for p in _output_params(n)),
    ),
)

# Radio sirens

(SIREN_INDOOR_PRO, SIREN_OUTDOOR_PRO, SIREN_OUTDOOR) = range(3)
SIREN_MODELS = (
    choice(SIREN_INDOOR_PRO, "Mini Sirya Indoor", "Mini Sirya Indoor", "Mini Sirya Indoor"),
    choice(
        SIREN_OUTDOOR_PRO, "Sirya e-Sound Outdoor", "Sirya e-Sound Outdoor", "Sirya e-Sound Outdoor"
    ),
    choice(
        SIREN_OUTDOOR, "Sirya Sound Plus Outdoor", "Sirya Sound Plus Outdoor", "Sirya Sound Plus"
    ),
    choice(SENSOR_UNKNOWN, "Sconosciuto", "Codice non riconosciuto", "Unknown"),
    choice(SENSOR_NONE, "Nessuna", "Posizione libera", "None"),
)
PRO_SIRENS = (SIREN_INDOOR_PRO, SIREN_OUTDOOR_PRO)
VOLUMES = (
    choice(0, "Basso", "Volume basso", "Low"),
    choice(1, "Medio", "Volume medio", "Medium"),
    choice(2, "Alto", "Volume alto", "High"),
)
WT_VOLUMES = tuple(choice(n + 1, c.label_it, c.plain_it, c.label_en) for n, c in enumerate(VOLUMES))
ARMED_STATES = (
    choice(0, "Nessuno", "Nessuna segnalazione", "None"),
    choice(1, "Modo 1 (spia gialla centrale)", "Spia gialla al centro della sirena", "Mode 1"),
    choice(2, "Modo 2", "LED laterali", "Mode 2"),
    choice(3, "Modo 3", "Tutti i LED", "Mode 3"),
)


def _siren_model(image: Image, index: int) -> int:
    code = _hex_model(image, SIREN_RF_CODES, index)
    if not code or code[:2] == "FE":
        return SENSOR_NONE
    if code[0] == "B":
        return {"1": SIREN_INDOOR_PRO, "0": SIREN_OUTDOOR_PRO}.get(code[1], SIREN_OUTDOOR)
    return SENSOR_UNKNOWN


def _rf_siren(offset: int, **bits: int):
    return lambda i: Bits(SIREN_RF_SLOTS + 4 * i + offset, **bits)


RADIO_SIRENS = Table(
    key="radio_sirens",
    section=SECTION,
    label_it="Sirene radio",
    plain_it="Sirene senza fili",
    label_en="Radio sirens",
    count=2,
    params=(
        _serial(SIREN_RF_CODES, "Codice stampato sulla sirena"),
        _model_param(
            _siren_model,
            lambda i: Bits(SIREN_RF_CODES + 4 * i),
            SIREN_MODELS,
            "Tipo di sirena, ricavato dal codice",
            "siren",
        ),
        param(
            "receiver",
            "Ricevitore",
            "Ricevitore che gestisce la sirena",
            "Receiver",
            Kind.INT,
            _rf_siren(0, shift=4, width=4),
            minimum=1,
            maximum=4,
        ),
        param(
            "tone",
            "Tono",
            "Suono della sirena",
            "Tone",
            Kind.ENUM,
            _rf_siren(0, width=4),
            choices=tones(),
        ),
        param(
            "tamper_report",
            "Gestione segnalazione manomissione",
            "Segnala la manomissione della sirena",
            "Tamper reporting",
            Kind.BOOL,
            _rf_siren(1, width=1),
        ),
        param(
            "alarm_when_stay_armed",
            "Inserimento resta",
            "Suona anche con l'inserimento parziale",
            "Alarm when stay armed",
            Kind.BOOL,
            _rf_siren(1, shift=1, width=1),
        ),
        param(
            "armed_state_signal",
            "Segnalazione stato inserito",
            "Come mostra che l'impianto è inserito",
            "Armed state signal",
            Kind.ENUM,
            _rf_siren(1, shift=2, width=2),
            choices=ARMED_STATES,
        ),
        param(
            "supervision",
            "Supervisione",
            "Segnala se la sirena non si fa sentire",
            "Supervision",
            Kind.BOOL,
            _rf_siren(1, shift=4, width=1),
        ),
        param(
            "volume",
            "Volume",
            "Volume della sirena",
            "Volume",
            Kind.ENUM,
            _rf_siren(1, shift=5, width=2),
            choices=VOLUMES,
            applies=lambda v: v["model"] not in PRO_SIRENS,
        ),
        param(
            "volume_wt",
            "Volume",
            "Volume della sirena",
            "Volume",
            Kind.ENUM,
            _wt(WT_SIRENS, 3, width=2),
            choices=WT_VOLUMES,
            applies=_models(*PRO_SIRENS),
        ),
        param(
            "supervision_hours",
            "Durata supervisione",
            "Ore senza segnali prima del guasto",
            "Supervision time",
            Kind.INT,
            _rf_siren(2),
            minimum=2,
            maximum=15,
            unit="h",
            applies=lambda v: v["model"] not in PRO_SIRENS,
        ),
        param(
            "missed_pings",
            "Numero di ping attesi prima della mancata connessione",
            "Controlli radio persi prima del guasto",
            "Missed pings",
            Kind.INT,
            _rf_siren(2),
            minimum=3,
            maximum=15,
            applies=_models(*PRO_SIRENS),
        ),
        param(
            "ping_interval",
            "Intervallo di ping",
            "Ogni quanto la sirena si fa sentire",
            "Ping interval",
            Kind.INT,
            _wt(WT_SIRENS, 0),
            minimum=1,
            maximum=100,
            unit="s",
            applies=_models(*PRO_SIRENS),
        ),
        param(
            "repeater",
            "Utilizza ripetitore",
            "La sirena passa da un ripetitore",
            "Use repeater",
            Kind.BOOL,
            _wt(WT_SIRENS, 3, shift=7, width=1),
            applies=_models(*PRO_SIRENS),
        ),
        param(
            "repeater_number",
            "Numero ripetitore",
            "Ripetitore usato dalla sirena, 0 se nessuno",
            "Repeater number",
            Kind.INT,
            _wt(WT_SIRENS, 2, width=4),
            minimum=0,
            maximum=5,
            applies=_models(*PRO_SIRENS),
        ),
        areas_param(_rf_siren(3), "Aree che fanno suonare la sirena"),
    ),
)

# Repeaters


def _repeater(offset: int, **bits: int):
    return lambda i: Bits(WT_REPEATERS + WT_RECORD * i + offset, **bits)


RADIO_REPEATERS = Table(
    key="radio_repeaters",
    section=SECTION,
    label_it="Ripetitori",
    plain_it="Ripetitori radio",
    label_en="Radio repeaters",
    count=5,
    params=(
        hex_param(
            "serial_code",
            "Codice",
            "Codice stampato sul ripetitore",
            "Serial code",
            lambda i: Bits(WT_REPEATER_CODES + 4 * i, size=4),
            blank_when_unset=True,
        ),
        param(
            "receiver",
            "Ricevitore",
            "Ricevitore che gestisce il ripetitore",
            "Receiver",
            Kind.INT,
            _repeater(0, width=4),
            minimum=1,
            maximum=4,
        ),
        param(
            "supervision",
            "Verifica connessione radio",
            "Segnala se il ripetitore non si fa sentire",
            "Supervision",
            Kind.BOOL,
            _repeater(0, shift=6, width=1),
        ),
        param(
            "tamper_report",
            "Gestione segnalazione manomissione",
            "Segnala la manomissione del ripetitore",
            "Tamper reporting",
            Kind.BOOL,
            _repeater(0, shift=7, width=1),
        ),
    ),
)

TABLES: tuple[Table, ...] = (
    RECEIVERS_TABLE,
    RADIO_SENSORS,
    RADIO_REMOTES,
    RADIO_ACTUATORS,
    RADIO_SIRENS,
    RADIO_REPEATERS,
)
