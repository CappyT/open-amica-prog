"""Bus modules section, part 2: sirens, power supplies, expanders and load control.

The tamper, bus fault (`NO_BUS_OFFSET`) and installed bits of every module family are the three
bitmasks that `bus_modules.py` documents: byte 0 keypads, bytes 1..2 input expanders, byte 3
output expanders, byte 4 power supplies, byte 5 radio receivers, byte 6 sirens, byte 7 inserters.

Records after the inserters (offsets from `BASE`):
  89..96    sirens, 4 x 2 bytes: options, areas
  97..104   power supplies, 4 x 2 bytes: options, areas
  161..174  input expanders, 14 x 1 byte: areas
  175..178  output expanders, 4 x 1 byte: areas
The second tone and area group of each siren and its approach, standby and memory options are
in the extra segment `modbus_ex` at 19090, 4 x 2 bytes. Then come 32 x 2 bytes for the actuators
(`radio.py`) and the load control from 19162: 8 load outputs, then seven bytes of load settings.
"""

from collections.abc import Callable

from .bus_modules import BASE, INSTALLED, NO_BUS_OFFSET
from .communicator_codecs import choice, members, param
from .model import Bits, Choice, Kind, Param, Table

SECTION = "bus_modules"
SIRENS = BASE + 89
POWER_SUPPLIES = BASE + 97
INPUT_EXPANDER_AREAS = BASE + 161
OUTPUT_EXPANDER_AREAS = BASE + 175
SIREN_EXTRA = 19090
SIREN_FAMILY, POWER_FAMILY, INPUT_FAMILY, OUTPUT_FAMILY = 6, 4, 1, 3
LOAD_OUTPUTS = 19162
LOAD_COUNT = 8
LOAD_FLAGS = LOAD_OUTPUTS + LOAD_COUNT
MAX_LOAD_OUTPUT = 176


def tones(count: int = 8) -> tuple[Choice, ...]:
    """Choice `n` is tone `n + 1`: the panel stores the tone number minus one."""
    return tuple(choice(n, f"Tono {n + 1}", f"Tono {n + 1}", f"Tone {n + 1}") for n in range(count))


def module_flags(family: int) -> tuple[Param, ...]:
    """Installed, tamper and bus fault bits of the module `index` of a family of modules.

    A family of up to 8 modules is one byte, a family of 14 input expanders spans two bytes.
    """

    def bit(base: int) -> Callable[[int], Bits]:
        return lambda i: Bits(base + family + i // 8, shift=i % 8, width=1)

    return (
        param(
            "installed",
            "Programmato",
            "Il modulo è collegato al bus",
            "Installed",
            Kind.BOOL,
            bit(INSTALLED),
        ),
        param(
            "tamper_report",
            "Gestione segnalazione manomissione",
            "Segnala la manomissione del modulo",
            "Tamper reporting",
            Kind.BOOL,
            bit(BASE),
        ),
        param(
            "bus_fault_report",
            "Gestione segnalazione mancato collegamento su bus",
            "Segnala se il modulo non risponde sul bus",
            "Bus fault reporting",
            Kind.BOOL,
            bit(BASE + NO_BUS_OFFSET),
        ),
    )


def areas_param(locate: Callable[[int], Bits], plain: str, key: str = "areas", **extra) -> Param:
    return param(
        key,
        "Aree associate",
        plain,
        "Areas",
        Kind.BITSET,
        locate,
        choices=members("Area", "Area", "Area", 8),
        **extra,
    )


def _siren(offset: int, **bits: int):
    return lambda i: Bits(SIRENS + 2 * i + offset, **bits)


def _siren_extra(offset: int, **bits: int):
    return lambda i: Bits(SIREN_EXTRA + 2 * i + offset, **bits)


ARM_SIGNALS = (
    choice(0, "Nessuna", "Nessuna segnalazione", "None"),
    choice(1, "Sirena", "Sirena alla massima potenza", "Siren"),
    choice(2, "Solo lampeggiante", "Solo il lampeggiante", "Flasher only"),
    choice(3, "Tono", "Tono più basso e meno fastidioso", "Tone"),
)
ARMED_STATE_MODES = (
    choice(0, "Nessuno", "Nessuna segnalazione", "None"),
    choice(1, "Modo 1 (spia gialla centrale)", "Spia gialla al centro della sirena", "Mode 1"),
    choice(2, "Modo 2", "LED laterali", "Mode 2"),
    choice(3, "Modo 3", "Tutti i LED", "Mode 3"),
)
APPROACH_REGULATION = (
    choice(0, "Escluso", "Non attiva", "Off"),
    *(choice(n, f"{n} s", f"{n} secondi", f"{n} s") for n in range(1, 8)),
)

SIRENS_TABLE = Table(
    key="sirens",
    section=SECTION,
    label_it="Sirene",
    plain_it="Sirene collegate al bus",
    label_en="Bus sirens",
    count=4,
    params=(
        *module_flags(SIREN_FAMILY),
        param(
            "arm_signal",
            "Beep in inserimento/disinserimento",
            "Come segnala l'inserimento e il disinserimento",
            "Arm and disarm signal",
            Kind.ENUM,
            _siren(0, width=2),
            choices=ARM_SIGNALS,
        ),
        param(
            "alarm_when_stay_armed",
            "Inserimento resta",
            "Suona anche con l'inserimento parziale",
            "Alarm when stay armed",
            Kind.BOOL,
            _siren(0, shift=2, width=1),
        ),
        param(
            "tone",
            "Tono",
            "Suono della sirena",
            "Tone",
            Kind.ENUM,
            _siren(0, shift=3, width=3),
            choices=tones(),
        ),
        param(
            "armed_state_signal",
            "Segnalazione stato inserito",
            "Come mostra che l'impianto è inserito",
            "Armed state signal",
            Kind.ENUM,
            _siren(0, shift=6, width=2),
            choices=ARMED_STATE_MODES,
        ),
        areas_param(_siren(1), "Aree che fanno suonare la sirena"),
        param(
            "tone_2",
            "Tono (secondo gruppo)",
            "Suono per il secondo gruppo di aree",
            "Tone, second group",
            Kind.ENUM,
            _siren_extra(0, shift=5, width=3),
            choices=tones(),
        ),
        param(
            "areas_2",
            "Aree (secondo gruppo)",
            "Aree del secondo gruppo",
            "Areas, second group",
            Kind.BITSET,
            _siren_extra(1),
            choices=members("Area", "Area", "Area", 8),
        ),
        param(
            "approach_regulation",
            "Regolazione avvicinamento",
            "Tempo di regolazione dell'avvicinamento",
            "Approach regulation",
            Kind.ENUM,
            _siren_extra(0, width=3),
            choices=APPROACH_REGULATION,
        ),
        param(
            "alarm_memory_signal",
            "Segnalazione memoria allarme",
            "Mostra che c'è stato un allarme",
            "Alarm memory signal",
            Kind.BOOL,
            _siren_extra(0, shift=3, width=1),
        ),
        param(
            "standby_signal",
            "Segnalazione stand-by",
            "Mostra che la sirena è in attesa",
            "Standby signal",
            Kind.BOOL,
            _siren_extra(0, shift=4, width=1),
        ),
    ),
)


def _power(offset: int, **bits: int):
    return lambda i: Bits(POWER_SUPPLIES + 2 * i + offset, **bits)


POWER_SUPPLIES_TABLE = Table(
    key="power_supplies",
    section=SECTION,
    label_it="Alimentatori",
    plain_it="Alimentatori collegati al bus",
    label_en="Power supplies",
    count=4,
    params=(
        *module_flags(POWER_FAMILY),
        param(
            "arm_signal",
            "Ins./Dis.",
            "Segnala l'inserimento e il disinserimento",
            "Arm and disarm signal",
            Kind.BOOL,
            _power(0, width=1),
        ),
        param(
            "alarm_when_stay_armed",
            "Inserimento resta",
            "Suona anche con l'inserimento parziale",
            "Alarm when stay armed",
            Kind.BOOL,
            _power(0, shift=1, width=1),
        ),
        areas_param(_power(1), "Aree che fanno suonare la sirena sul relè"),
    ),
)

INPUT_EXPANDERS = Table(
    key="input_expanders",
    section=SECTION,
    label_it="Espansioni ingressi",
    plain_it="Espansioni degli ingressi",
    label_en="Input expanders",
    count=14,
    params=(
        *module_flags(INPUT_FAMILY),
        areas_param(lambda i: Bits(INPUT_EXPANDER_AREAS + i), "Aree del modulo"),
    ),
)

OUTPUT_EXPANDERS = Table(
    key="output_expanders",
    section=SECTION,
    label_it="Espansioni uscite",
    plain_it="Espansioni delle uscite",
    label_en="Output expanders",
    count=4,
    params=(
        *module_flags(OUTPUT_FAMILY),
        areas_param(lambda i: Bits(OUTPUT_EXPANDER_AREAS + i), "Aree del modulo"),
    ),
)

LOAD_CONTROL = Table(
    key="load_control",
    section=SECTION,
    label_it="Controllo carichi",
    plain_it="Controllo del consumo elettrico",
    label_en="Load control",
    count=1,
    params=(
        param(
            "power_limit",
            "Soglia di potenza",
            "Consumo massimo prima di staccare i carichi",
            "Power limit",
            Kind.INT,
            lambda _i: Bits(LOAD_FLAGS + 1),
            minimum=10,
            maximum=210,
            unit="x 100 W",
        ),
        param(
            "shed_delay",
            "Ritardo di distacco carico non prioritario",
            "Attesa prima di staccare un carico",
            "Shed delay",
            Kind.INT,
            lambda _i: Bits(LOAD_FLAGS + 2),
            minimum=1,
            maximum=60,
            unit="s",
        ),
        param(
            "restore_delay",
            "Tempo di ripristino carico non prioritario",
            "Attesa prima di riattaccare un carico",
            "Restore delay",
            Kind.INT,
            lambda _i: Bits(LOAD_FLAGS + 3),
            minimum=1,
            maximum=60,
            unit="min",
        ),
        param(
            "local_alert",
            "Avviso locale tramite bip tastiera",
            "Bip sulla tastiera quando si supera la soglia",
            "Local alert",
            Kind.BOOL,
            lambda _i: Bits(LOAD_FLAGS + 4, shift=7, width=1),
        ),
        param(
            "local_alert_duration",
            "Durata avviso locale",
            "Durata del bip sulla tastiera",
            "Local alert duration",
            Kind.INT,
            lambda _i: Bits(LOAD_FLAGS + 4, width=7),
            minimum=1,
            maximum=20,
            unit="s",
        ),
    ),
)


def _write_load(buf: bytearray, index: int, value: int) -> None:
    """0 is empty, 1..64 an actuator output, 101..176 a panel output plus 100."""
    value = int(value)
    if not (value == 0 or 1 <= value <= 64 or 101 <= value <= MAX_LOAD_OUTPUT):
        raise ValueError(f"load {value}: valid values are 0, 1..64 and 101..{MAX_LOAD_OUTPUT}")
    buf[LOAD_OUTPUTS + index] = value


LOAD_PRIORITIES = Table(
    key="load_priorities",
    section=SECTION,
    label_it="Priorità carichi",
    plain_it="Carichi controllati, in ordine di priorità",
    label_en="Load priorities",
    count=LOAD_COUNT,
    params=(
        param(
            "load",
            "Carico",
            "Uscita collegata al carico",
            "Load output",
            Kind.INT,
            lambda i: Bits(LOAD_OUTPUTS + i),
            minimum=0,
            maximum=MAX_LOAD_OUTPUT,
            write=_write_load,
        ),
        param(
            "manual_only",
            "Distaccabile solo manualmente",
            "Il carico si stacca solo a mano",
            "Manual shed only",
            Kind.BOOL,
            lambda i: Bits(LOAD_FLAGS, shift=i, width=1),
        ),
        param(
            "count_in_total",
            "Includi nel calcolo della potenza totale",
            "Il consumo del carico conta nel totale",
            "Count in total power",
            Kind.BOOL,
            lambda i: Bits(LOAD_FLAGS + 5, shift=i, width=1),
        ),
        param(
            "auto_restore",
            "Riattiva automaticamente dopo il tempo di ripristino",
            "Riattacca il carico da solo",
            "Restore automatically",
            Kind.BOOL,
            lambda i: Bits(LOAD_FLAGS + 6, shift=i, width=1),
        ),
    ),
)

TABLES: tuple[Table, ...] = (
    SIRENS_TABLE,
    POWER_SUPPLIES_TABLE,
    INPUT_EXPANDERS,
    OUTPUT_EXPANDERS,
    LOAD_CONTROL,
    LOAD_PRIORITIES,
)
