"""General functions (section 6): siren relay, keypad lock, language and the two panel messages.

The section holds 59 bytes from address 7044. The keypad message lives in the `general_ex` segment.
"""

from open_amica_prog.sections.model import Bits, Choice, Kind, Param, Table

BASE = 7044
MAINTENANCE_MESSAGE = BASE + 9
KEYPAD_MESSAGE = 18435
MAINTENANCE_MESSAGE_LEN = 50
KEYPAD_MESSAGE_LEN = 48

LANGUAGES = (
    Choice(0, "Italiano", "Italiano", "Italian"),
    Choice(1, "English", "Inglese", "English"),
    Choice(2, "Deutsch", "Tedesco", "German"),
    Choice(3, "Français", "Francese", "French"),
    Choice(4, "Español", "Spagnolo", "Spanish"),
    Choice(7, "Non definita", "Non ancora scelta", "Undefined"),
)

TAMPER_CONTACTS = (
    Choice(0, "Norm. aperta", "A riposo il contatto è aperto", "Normally open"),
    Choice(1, "Norm. chiusa", "A riposo il contatto è chiuso", "Normally closed"),
)


def _at(offset: int, **kw):
    return lambda _i: Bits(BASE + offset, **kw)


def _lock_applies(values) -> bool:
    return values["code_attempts"] > 0


TABLES: tuple[Table, ...] = (
    Table(
        key="general_functions",
        section="general_functions",
        label_it="Funzioni generali",
        plain_it="Impostazioni generali della centrale",
        label_en="General functions",
        count=1,
        params=(
            Param(
                "siren_duration",
                "Durata sirena (min)",
                "Per quanto tempo suona la sirena",
                "Siren duration",
                Kind.INT,
                _at(0),
                minimum=1,
                maximum=9,
                unit="min",
            ),
            Param(
                "siren_on_stay_arm",
                "Ins. resta",
                "Sirena anche con inserimento Resta",
                "Siren on stay arming",
                Kind.BOOL,
                _at(1, shift=0, width=1),
            ),
            Param(
                "siren_on_arm_disarm",
                "Attivazione durante Ins./Dis.",
                "Sirena a ogni inserimento e disinserimento",
                "Siren on arm and disarm",
                Kind.BOOL,
                _at(1, shift=1, width=1),
            ),
            Param(
                "siren_areas",
                "Aree associate",
                "Aree che fanno suonare la sirena",
                "Siren areas",
                Kind.BITSET,
                _at(2),
            ),
            Param(
                "code_attempts",
                "Tentativi ins. codice",
                "Codici sbagliati prima del blocco",
                "Code attempts",
                Kind.INT,
                _at(3),
                minimum=0,
                maximum=99,
            ),
            Param(
                "keypad_lock_minutes",
                "Durata blocco tastiera (min)",
                "Per quanto resta bloccata la tastiera",
                "Keypad lock time",
                Kind.INT,
                _at(4),
                minimum=0,
                maximum=240,
                unit="min",
                applies=_lock_applies,
            ),
            Param(
                "battery_central",
                "Batteria centrale",
                "Livello batteria centrale",
                "Panel battery",
                Kind.INT,
                _at(5),
                minimum=0,
                maximum=100,
                unit="%",
                advanced="Nascosti nel programma del costruttore",
            ),
            Param(
                "battery_system",
                "Batteria sistema",
                "Livello batteria sistema",
                "System battery",
                Kind.INT,
                _at(6),
                minimum=0,
                maximum=100,
                unit="%",
                advanced="Nascosti nel programma del costruttore",
            ),
            Param(
                "tamper_contact",
                "Manomissione Centrale",
                "Contatto antimanomissione",
                "Panel tamper contact",
                Kind.ENUM,
                _at(7, shift=0, width=1),
                choices=TAMPER_CONTACTS,
            ),
            Param(
                "language",
                "Seleziona lingua",
                "Lingua della centrale",
                "Panel language",
                Kind.ENUM,
                _at(7, shift=1, width=3),
                choices=LANGUAGES,
            ),
            Param(
                "maintenance_months",
                "Manutenzione (mesi)",
                "Mesi alla prossima manutenzione",
                "Maintenance interval",
                Kind.INT,
                _at(8),
                minimum=0,
                maximum=120,
                unit="mesi",
            ),
            Param(
                "maintenance_message",
                "Mess. manutenzione",
                "Messaggio di manutenzione",
                "Maintenance message",
                Kind.TEXT,
                lambda _i: Bits(MAINTENANCE_MESSAGE, size=MAINTENANCE_MESSAGE_LEN),
            ),
            Param(
                "keypad_message",
                "Messaggio su tastiera personalizzato",
                "Messaggio mostrato sulla tastiera",
                "Custom keypad message",
                Kind.TEXT,
                lambda _i: Bits(KEYPAD_MESSAGE, size=KEYPAD_MESSAGE_LEN),
            ),
        ),
    ),
)
