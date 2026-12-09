"""Time programs section: summer and winter time, 8 weekly programs, 16 holidays.

Section `time_programs` starts at 15039, 1432 bytes:
  0..3 and 4..7  automatic summer time and winter time (bit 0 of the first byte of each group)
  8..855         16 program slots of 53 bytes (the vendor tool uses the first 8)
  856..919       16 holidays of 4 bytes: start day, start month, end day, end month
  920..1175      16 program descriptions of 16 bytes
  1176..1431     16 holiday descriptions of 16 bytes
A program slot holds the weekday mask, two time windows of 25 bytes and the holiday mask.
"""

from .communicator_codecs import (
    choice,
    enabled_param,
    members,
    param,
    sentinel_param,
)
from .model import Bits, Kind, Param, Table

SECTION = "time_programs"
BASE = 15039
PROGRAMS = 8
SLOT = 53
SLOTS_START = BASE + 8
WINDOW = 25
HOLIDAYS = 16
HOLIDAYS_START = SLOTS_START + 16 * SLOT
PROGRAM_TEXT = HOLIDAYS_START + HOLIDAYS * 4
HOLIDAY_TEXT = PROGRAM_TEXT + 16 * 16
MAX_OUTPUTS = 76
MAX_COMMANDS = MAX_OUTPUTS + 64

ACTIVITY_NONE, ACTIVITY_ARM, ACTIVITY_COMMAND, ACTIVITY_CODES = 0, 1, 2, 3
ACTIVITY_KEYS, ACTIVITY_REMOTES, ACTIVITY_SCENARIO = 4, 5, 6

_WEEKDAYS = (
    choice(1, "lun", "Lunedì", "Mon"),
    choice(2, "mar", "Martedì", "Tue"),
    choice(3, "mer", "Mercoledì", "Wed"),
    choice(4, "gio", "Giovedì", "Thu"),
    choice(5, "ven", "Venerdì", "Fri"),
    choice(6, "sab", "Sabato", "Sat"),
    choice(7, "dom", "Domenica", "Sun"),
)

TIME_SETTINGS = Table(
    key="time_settings",
    section=SECTION,
    label_it="Ora legale e ora solare",
    plain_it="Cambio automatico dell'ora",
    label_en="Summer and winter time",
    count=1,
    params=(
        param(
            "summer_time",
            "Ora legale",
            "Passa da sola all'ora legale",
            "Summer time",
            Kind.BOOL,
            lambda _i: Bits(BASE, width=1),
        ),
        param(
            "winter_time",
            "Ora solare",
            "Passa da sola all'ora solare",
            "Winter time",
            Kind.BOOL,
            lambda _i: Bits(BASE + 4, width=1),
        ),
    ),
)


def _slot(offset: int, **bits: int):
    return lambda i: Bits(SLOTS_START + SLOT * i + offset, **bits)


def _window(number: int, offset: int, **bits: int):
    return _slot(1 + WINDOW * (number - 1) + offset, **bits)


def _command_param(number: int, prefix: str) -> Param:
    """Output 1..76 in byte 5, or radio actuator command 77..140 in bytes 6 and 7."""
    first, second, third = _window(number, 5), _window(number, 6), _window(number, 7)

    def read(image: bytes, index: int) -> int:
        output = first(index).read(image)
        if 0 < output <= MAX_OUTPUTS:
            return output
        actuator, command = second(index).read(image), third(index).read(image)
        if 0 < actuator <= 32:
            return (actuator - 1) * 2 + (2 if command == 2 else 1) + MAX_OUTPUTS
        return 0

    def write(buf: bytearray, index: int, value: int) -> None:
        if not 1 <= value <= MAX_COMMANDS:
            raise ValueError(f"command {value} is outside 1..{MAX_COMMANDS}")
        if value <= MAX_OUTPUTS:
            raw = (value, 0, 0)
        else:
            raw = (0, (value - MAX_OUTPUTS - 1) // 2 + 1, (value - MAX_OUTPUTS - 1) % 2 + 1)
        for locate, byte in zip((first, second, third), raw, strict=True):
            locate(index).write(buf, byte)

    return param(
        f"{prefix}_command",
        "Comando",
        "Uscita o attuatore da accendere o spegnere",
        "Command",
        Kind.INT,
        first,
        minimum=1,
        maximum=MAX_COMMANDS,
        applies=lambda v: v[f"{prefix}_activity"] == ACTIVITY_COMMAND,
        read=read,
        write=write,
    )


def _time_params(prefix: str, number: int, edge: str, offset: int, edge_it: str, edge_en: str):
    key = f"{prefix}_{edge}"
    return (
        enabled_param(
            f"{key}_enabled",
            f"Ora {edge_it}",
            f"Fascia {number}: l'ora di {edge_it} è impostata",
            f"{edge_en.capitalize()} time set",
            (
                (_window(number, offset), 0),
                (_window(number, offset + 1), 0),
            ),
        ),
        sentinel_param(
            f"{key}_hour",
            f"Ora {edge_it}, ore",
            f"Fascia {number}: ore di {edge_it}",
            f"{edge_en.capitalize()} hour",
            _window(number, offset),
            0,
            23,
            applies=lambda v: v[f"{key}_enabled"],
        ),
        sentinel_param(
            f"{key}_minute",
            f"Ora {edge_it}, minuti",
            f"Fascia {number}: minuti di {edge_it}",
            f"{edge_en.capitalize()} minute",
            _window(number, offset + 1),
            0,
            59,
            applies=lambda v: v[f"{key}_enabled"],
        ),
    )


def _window_params(number: int) -> tuple[Param, ...]:
    prefix = f"window_{number}"
    plain_suffix = f" (fascia {number})"

    def when(activity: int):
        return lambda v: v[f"{prefix}_activity"] == activity

    return (
        *_time_params(prefix, number, "start", 0, "inizio", "start"),
        *_time_params(prefix, number, "end", 2, "fine", "end"),
        param(
            f"{prefix}_activity",
            "Attività",
            f"Che cosa fa nella fascia {number}",
            "Activity",
            Kind.ENUM,
            _window(number, 4),
            choices=(
                choice(ACTIVITY_NONE, "Nessuna", "Niente", "None"),
                choice(ACTIVITY_ARM, "Ins./Dis.", "Inserisce le aree", "Arm/disarm"),
                choice(ACTIVITY_COMMAND, "Att./Disatt. comando", "Comanda un'uscita", "Command"),
                choice(ACTIVITY_CODES, "Abil./Disabil. codici", "Abilita i codici", "Codes"),
                choice(ACTIVITY_KEYS, "Abil./Disabil. chiavi", "Abilita le chiavi", "Keys"),
                choice(
                    ACTIVITY_REMOTES,
                    "Abil./Disabil. radiocomandi",
                    "Abilita i radiocomandi",
                    "Remotes",
                ),
                choice(ACTIVITY_SCENARIO, "Scenario", "Esegue uno scenario", "Scenario"),
            ),
        ),
        param(
            f"{prefix}_areas",
            "Aree",
            f"Aree da inserire{plain_suffix}",
            "Areas",
            Kind.BITSET,
            _window(number, 5),
            choices=members("Area", "Area", "Area", 8),
            applies=when(ACTIVITY_ARM),
        ),
        param(
            f"{prefix}_forced",
            "Ins. forz.",
            f"Inserisce anche con zone aperte{plain_suffix}",
            "Forced arming",
            Kind.BOOL,
            _window(number, 6, shift=0, width=1),
            applies=when(ACTIVITY_ARM),
        ),
        param(
            f"{prefix}_notice_beep",
            "Bip avviso straordinario",
            f"Bip di avviso prima dello straordinario{plain_suffix}",
            "Overtime notice beep",
            Kind.BOOL,
            _window(number, 6, shift=1, width=1),
            applies=when(ACTIVITY_ARM),
        ),
        param(
            f"{prefix}_send_sms",
            "Invio SMS Ins./Dis.",
            f"Manda un SMS all'inserimento e al disinserimento{plain_suffix}",
            "Send arm/disarm SMS",
            Kind.BOOL,
            _window(number, 6, shift=2, width=1),
            applies=when(ACTIVITY_ARM),
        ),
        param(
            f"{prefix}_notice_minutes",
            "Durata avviso straordinario (min)",
            f"Minuti di avviso prima dell'inserimento{plain_suffix}",
            "Overtime notice duration",
            Kind.INT,
            _window(number, 7),
            minimum=0,
            maximum=30,
            unit="min",
            applies=when(ACTIVITY_ARM),
        ),
        param(
            f"{prefix}_overtime_hours",
            "Numero ore straordinario",
            f"Ore di straordinario concesse{plain_suffix}",
            "Overtime hours",
            Kind.INT,
            _window(number, 8),
            minimum=1,
            maximum=3,
            unit="h",
            applies=when(ACTIVITY_ARM),
        ),
        _command_param(number, prefix),
        param(
            f"{prefix}_scenario",
            "Scenario",
            f"Scenario da eseguire{plain_suffix}",
            "Scenario",
            Kind.INT,
            _window(number, 5),
            minimum=1,
            maximum=10,
            applies=when(ACTIVITY_SCENARIO),
        ),
        param(
            f"{prefix}_codes",
            "Codici",
            f"Codici utente da abilitare{plain_suffix}",
            "Codes",
            Kind.BITSET,
            _window(number, 5, size=6),
            choices=members("Codice", "Codice", "Code", 48),
            applies=when(ACTIVITY_CODES),
        ),
        param(
            f"{prefix}_keys",
            "Chiavi",
            f"Chiavi da abilitare{plain_suffix}",
            "Keys",
            Kind.BITSET,
            _window(number, 5, size=6),
            choices=members("Chiave", "Chiave", "Key", 48),
            applies=when(ACTIVITY_KEYS),
        ),
        param(
            f"{prefix}_remotes",
            "Radiocomandi",
            f"Radiocomandi da abilitare{plain_suffix}",
            "Remote controls",
            Kind.BITSET,
            _window(number, 5, size=4),
            choices=members("Radiocomando", "Radiocomando", "Remote", 32),
            applies=when(ACTIVITY_REMOTES),
        ),
        param(
            f"{prefix}_start_zone",
            "Zona condizione inizio",
            f"Zona che deve essere a riposo per iniziare{plain_suffix}",
            "Start condition zone",
            Kind.INT,
            _window(number, 21, size=2),
            minimum=0,
            maximum=199,
        ),
        param(
            f"{prefix}_end_zone",
            "Zona condizione fine",
            f"Zona che deve essere a riposo per finire{plain_suffix}",
            "End condition zone",
            Kind.INT,
            _window(number, 23, size=2),
            minimum=0,
            maximum=199,
        ),
    )


TIME_PROGRAMS = Table(
    key="time_programs",
    section=SECTION,
    label_it="Programmatore orario",
    plain_it="Programmi settimanali",
    label_en="Time programs",
    count=PROGRAMS,
    params=(
        param(
            "description",
            "Descrizione",
            "Nome del programma",
            "Description",
            Kind.TEXT,
            lambda i: Bits(PROGRAM_TEXT + 16 * i, size=16),
        ),
        param(
            "enabled",
            "On/Off",
            "Programma acceso",
            "On/Off",
            Kind.BOOL,
            _slot(0, shift=7, width=1),
        ),
        param(
            "weekdays",
            "Giorni della settimana",
            "Giorni in cui il programma vale",
            "Weekdays",
            Kind.BITSET,
            _slot(0, width=7),
            choices=_WEEKDAYS,
        ),
        param(
            "holidays",
            "Festivi",
            "Festivi in cui il programma vale",
            "Holidays",
            Kind.BITSET,
            _slot(51, size=2),
            choices=members("Festivo", "Festivo", "Holiday", HOLIDAYS),
        ),
        *_window_params(1),
        *_window_params(2),
    ),
)


def _holiday(offset: int):
    return lambda i: Bits(HOLIDAYS_START + 4 * i + offset)


def _date_params(edge: str, offset: int, edge_it: str, edge_en: str):
    return (
        enabled_param(
            f"{edge}_enabled",
            f"Data {edge_it}",
            f"La data di {edge_it} è impostata",
            f"{edge_en.capitalize()} date set",
            ((_holiday(offset), 1), (_holiday(offset + 1), 1)),
        ),
        sentinel_param(
            f"{edge}_day",
            f"Data {edge_it}, giorno",
            f"Giorno di {edge_it}",
            f"{edge_en.capitalize()} day",
            _holiday(offset),
            1,
            31,
            applies=lambda v: v[f"{edge}_enabled"],
        ),
        sentinel_param(
            f"{edge}_month",
            f"Data {edge_it}, mese",
            f"Mese di {edge_it}",
            f"{edge_en.capitalize()} month",
            _holiday(offset + 1),
            1,
            12,
            applies=lambda v: v[f"{edge}_enabled"],
        ),
    )


HOLIDAY_TABLE = Table(
    key="holidays",
    section=SECTION,
    label_it="Festivi",
    plain_it="Giorni festivi",
    label_en="Holidays",
    count=HOLIDAYS,
    params=(
        param(
            "description",
            "Descrizione",
            "Nome del festivo",
            "Description",
            Kind.TEXT,
            lambda i: Bits(HOLIDAY_TEXT + 16 * i, size=16),
        ),
        *_date_params("start", 0, "inizio", "start"),
        *_date_params("end", 2, "fine", "end"),
    ),
)

TABLES: tuple[Table, ...] = (TIME_SETTINGS, TIME_PROGRAMS, HOLIDAY_TABLE)
