"""Communicator section: telephone numbers, call options, SIM and anti-jammer parameters.

Layout (addresses are absolute). Section `communicator` starts at 6099, 417 bytes:
16 telephone entries of 24 bytes, then 33 bytes of general options. Two more areas outside the
section belong to the same screens: the siren notice of each number (`clipsir`, 4 bytes per
number from 18319) and the anti-jammer number, interval and confirmation (from 18383).
"""

from .communicator_codecs import (
    choice,
    enabled_param,
    members,
    number_param,
    param,
    sentinel_param,
)
from .model import Bits, Choice, Kind, Param, Table

SECTION = "communicator"
BASE = 6099
ENTRY = 24
ENTRIES = 16
NUMBER_LEN = 16
OPTIONS = BASE + ENTRY * ENTRIES
SIREN_NOTICE = 18319
SIREN_NOTICE_LEN = 4
JAMMER = SIREN_NOTICE + SIREN_NOTICE_LEN * ENTRIES
MAX_OUTPUTS = 76
MAX_RF_ACTUATORS = 64

SPECIAL_EVENTS: tuple[tuple[str, str, str], ...] = (
    ("Coercizione", "Codice di coercizione", "Duress"),
    ("Rapina", "Rapina", "Robbery"),
    ("Manomissione", "Manomissione", "Tamper"),
    ("Batteria scarica", "Batteria scarica", "Low battery"),
    ("Assenza linea", "Linea telefonica assente", "Line loss"),
    ("Assenza rete", "Corrente di rete assente", "Mains loss"),
    ("Ritorno rete", "Corrente di rete tornata", "Mains restored"),
    ("Avaria generale", "Guasto generale", "General fault"),
    ("Ins./Dis.", "Inserimento e disinserimento", "Arm/disarm"),
    ("Basso credito residuo", "Credito SIM basso", "Low SIM credit"),
    ("Scadenza SIM", "SIM in scadenza", "SIM expiry"),
    ("Test", "Messaggio di prova periodico", "Periodic test"),
    ("Eco", "Risposta a un comando SMS", "Echo of an SMS command"),
    ("Ins./Dis. fallito", "Inserimento o disinserimento non riuscito", "Arm/disarm failed"),
)


def _entry(offset: int, **bits: int):
    return lambda i: Bits(BASE + ENTRY * i + offset, **bits)


def _siren(offset: int, **bits: int):
    return lambda i: Bits(SIREN_NOTICE + SIREN_NOTICE_LEN * i + offset, **bits)


def _special_choices(count: int) -> tuple[Choice, ...]:
    return tuple(
        choice(n, it, plain, en) for n, (it, plain, en) in enumerate(SPECIAL_EVENTS[:count], 1)
    )


def _clip_actuator_param() -> Param:
    """Two bytes hold one number: byte 22 for odd numbers, byte 23 for even numbers."""
    odd, even = _entry(22), _entry(23)

    def read(image: bytes, index: int) -> int:
        first, second = odd(index).read(image), even(index).read(image)
        if first:
            return first * 2 - 1
        return second * 2

    def write(buf: bytearray, index: int, value: int) -> None:
        if not 0 <= value <= MAX_RF_ACTUATORS:
            raise ValueError(f"actuator {value} is outside 0..{MAX_RF_ACTUATORS}")
        odd(index).write(buf, (value + 1) // 2 if value % 2 else 0)
        even(index).write(buf, value // 2 if value % 2 == 0 else 0)

    return param(
        "clip_actuator",
        "Abilitazione CLIP attuatori",
        "Attuatore radio comandato da questo numero",
        "CLIP actuator",
        Kind.INT,
        odd,
        minimum=0,
        maximum=MAX_RF_ACTUATORS,
        read=read,
        write=write,
    )


def _siren_notice_applies(values) -> bool:
    return bool(values["notice_sirens"])


PHONE_NUMBERS = Table(
    key="phone_numbers",
    section=SECTION,
    label_it="Numeri telefonici",
    plain_it="Rubrica della centrale",
    label_en="Telephone numbers",
    count=ENTRIES,
    params=(
        number_param(
            "number",
            "Numero di telefono",
            "Numero da chiamare o abilitato",
            "Telephone number",
            _entry(0, size=NUMBER_LEN),
        ),
        param(
            "voice_events",
            "Eventi fonia",
            "Eventi che fanno partire la chiamata vocale",
            "Voice events",
            Kind.BITSET,
            _entry(16, width=8),
            choices=members("Evento", "Evento", "Event", 8),
        ),
        param(
            "sms_events",
            "Eventi SMS",
            "Eventi che fanno partire l'SMS",
            "SMS events",
            Kind.BITSET,
            _entry(17, width=8),
            choices=members("Evento", "Evento", "Event", 8),
        ),
        param(
            "special_voice_events",
            "Eventi fonia speciali",
            "Eventi di sistema segnalati con la chiamata vocale",
            "Special voice events",
            Kind.BITSET,
            _entry(20, width=8),
            choices=_special_choices(8),
        ),
        param(
            "special_sms_events",
            "Eventi SMS speciali",
            "Eventi di sistema segnalati con l'SMS",
            "Special SMS events",
            Kind.BITSET,
            _entry(18, size=2, width=14),
            choices=_special_choices(14),
        ),
        param(
            "remote_voice_access",
            "Abilitazione accesso remoto fonia",
            "Può chiamare la centrale e usare il menu vocale",
            "Remote voice access",
            Kind.BOOL,
            _entry(19, shift=6, width=1),
        ),
        param(
            "remote_sms_access",
            "Abilitazione invio comandi SMS",
            "Può mandare comandi alla centrale con un SMS",
            "Remote SMS commands",
            Kind.BOOL,
            _entry(19, shift=7, width=1),
        ),
        param(
            "clip_output",
            "Abilitazione CLIP uscite",
            "Uscita comandata dallo squillo di questo numero",
            "CLIP output",
            Kind.INT,
            _entry(21),
            minimum=0,
            maximum=MAX_OUTPUTS,
        ),
        _clip_actuator_param(),
        param(
            "notice_sirens",
            "Sirene da attivare",
            "Sirene che suonano come avviso a questo numero",
            "Sirens to activate",
            Kind.BITSET,
            _siren(0, width=4),
            choices=members("Sirena", "Sirena", "Siren", 4),
        ),
        param(
            "notice_duration",
            "Durata avviso (secondi)",
            "Per quanto tempo suona l'avviso",
            "Notice duration",
            Kind.INT,
            _siren(2),
            minimum=0,
            maximum=255,
            unit="s",
            applies=_siren_notice_applies,
        ),
        param(
            "notice_level",
            "Livello sonoro sirena",
            "Volume dell'avviso",
            "Siren level",
            Kind.ENUM,
            _siren(3, shift=2, width=2),
            choices=(
                choice(0, "Nessuno", "Nessun suono", "None"),
                choice(1, "Basso", "Basso", "Low"),
                choice(2, "Medio", "Medio", "Medium"),
                choice(3, "Alto", "Alto", "High"),
            ),
            applies=_siren_notice_applies,
        ),
        param(
            "notice_tone",
            "Tono avviso sirena",
            "Suono dell'avviso",
            "Siren tone",
            Kind.ENUM,
            _siren(3, width=1),
            choices=(
                choice(0, "Tono 1", "Tono 1", "Tone 1"),
                choice(1, "Tono 2", "Tono 2", "Tone 2"),
            ),
            applies=lambda v: bool(v["notice_sirens"]) and v["notice_level"] != 0,
        ),
        param(
            "notice_flashing",
            "Attiva lampeggiante",
            "Accende anche il lampeggiante",
            "Flashing light",
            Kind.BOOL,
            _siren(3, shift=1, width=1),
            applies=_siren_notice_applies,
        ),
        param(
            "guardian_alert",
            "Allerta guardiano",
            "Numero del guardiano: chiamata di sola conferma",
            "Guardian alert",
            Kind.BOOL,
            _siren(3, shift=4, width=1),
        ),
    ),
)


def _option(offset: int, **bits: int):
    return lambda _i: Bits(OPTIONS + offset, **bits)


def _jammer(offset: int, **bits: int):
    return lambda _i: Bits(JAMMER + offset, **bits)


# Calendar bytes of the SIM expiry: day, month, year - 2000, then a fixed time of 09:00.
_SIM_DAY, _SIM_MONTH, _SIM_YEAR, _SIM_HOUR, _SIM_MINUTE = (OPTIONS + 23 + n for n in range(5))
_VENDOR_DEFAULT_YEAR = 20

COMMUNICATOR_SETTINGS = Table(
    key="communicator_settings",
    section=SECTION,
    label_it="Comunicatore telefonico",
    plain_it="Opzioni di chiamata e della SIM",
    label_en="Communicator",
    count=1,
    params=(
        param(
            "calls",
            "Numero di chiamate",
            "Quante volte prova a chiamare ogni numero",
            "Number of calls",
            Kind.INT,
            _option(0, width=4),
            minimum=1,
            maximum=9,
        ),
        param(
            "message_repeats",
            "Ripetizione messaggio",
            "Quante volte ripete il messaggio vocale",
            "Message repeats",
            Kind.INT,
            _option(0, shift=4, width=4),
            minimum=1,
            maximum=9,
        ),
        param(
            "sms_count",
            "Numero di SMS",
            "Quanti SMS invia per ogni evento",
            "Number of SMS",
            Kind.INT,
            _option(1, width=4),
            minimum=1,
            maximum=9,
        ),
        param(
            "rings",
            "Numero di squilli (0=disattivato)",
            "Squilli prima che la centrale risponda",
            "Number of rings",
            Kind.INT,
            _option(1, shift=4, width=4),
            minimum=0,
            maximum=15,
        ),
        param(
            "dial_type",
            "Tipo di selezione",
            "Come compone il numero sulla linea fissa",
            "Dialling type",
            Kind.ENUM,
            _option(2, width=1),
            choices=(
                choice(0, "Multifrequenza", "A toni", "Tone"),
                choice(1, "Decadica", "A impulsi", "Pulse"),
            ),
        ),
        param(
            "skip_answering_machine",
            "Risposta automatica al 1° squillo (salto segreteria)",
            "Risponde al primo squillo per saltare la segreteria",
            "Skip answering machine",
            Kind.BOOL,
            _option(2, shift=1, width=1),
        ),
        param(
            "line_check",
            "Controllo linea",
            "Controlla che la linea fissa funzioni",
            "Line check",
            Kind.BOOL,
            _option(2, shift=2, width=1),
        ),
        param(
            "gsm_use",
            "Modo di utilizzo del cellulare",
            "Se il GSM è la linea principale o di riserva",
            "GSM use",
            Kind.ENUM,
            _option(2, shift=3, width=1),
            choices=(
                choice(0, "Prioritario", "Linea principale", "Priority"),
                choice(1, "Backup", "Linea di riserva", "Backup"),
            ),
        ),
        param(
            "credit_check",
            "Abilita controllo credito residuo",
            "Controlla il credito della SIM",
            "Credit check",
            Kind.BOOL,
            _option(2, shift=4, width=1),
        ),
        param(
            "tone_check",
            "Controllo toni di linea",
            "Quali toni della linea fissa controlla",
            "Line tone check",
            Kind.ENUM,
            _option(2, shift=5, width=2),
            choices=(
                choice(0, "Totale", "Tutti i toni", "Full"),
                choice(1, "Parziale", "Solo alcuni toni", "Partial"),
                choice(2, "Nessuno", "Nessun controllo", "None"),
            ),
        ),
        number_param(
            "multicontrol_number",
            "Numero Multicontrol",
            "Numero del servizio Multicontrol",
            "Multicontrol number",
            _option(3, size=NUMBER_LEN),
        ),
        param(
            "credit_threshold",
            "Soglia credito residuo",
            "Sotto questa soglia la centrale segnala il credito basso",
            "Credit threshold",
            Kind.INT,
            _option(19),
            minimum=0,
            maximum=9,
        ),
        param(
            "international_prefix",
            "Prefisso internazionale",
            "Prefisso del paese, senza il segno più",
            "International prefix",
            Kind.TEXT,
            _option(20, size=3),
        ),
        enabled_param(
            "sim_expiry_enabled",
            "Scadenza SIM",
            "La centrale ricorda la scadenza della SIM",
            "SIM expiry set",
            (
                (lambda _i: Bits(_SIM_DAY), 1),
                (lambda _i: Bits(_SIM_MONTH), 1),
                (lambda _i: Bits(_SIM_YEAR), _VENDOR_DEFAULT_YEAR),
            ),
            also_set=lambda _i: ((_SIM_HOUR, 9), (_SIM_MINUTE, 0)),
            also_clear=lambda _i: ((_SIM_HOUR, 0xFF), (_SIM_MINUTE, 0xFF)),
        ),
        sentinel_param(
            "sim_expiry_day",
            "Scadenza SIM, giorno",
            "Giorno di scadenza della SIM",
            "SIM expiry day",
            lambda _i: Bits(_SIM_DAY),
            1,
            31,
            applies=lambda v: v["sim_expiry_enabled"],
        ),
        sentinel_param(
            "sim_expiry_month",
            "Scadenza SIM, mese",
            "Mese di scadenza della SIM",
            "SIM expiry month",
            lambda _i: Bits(_SIM_MONTH),
            1,
            12,
            applies=lambda v: v["sim_expiry_enabled"],
        ),
        sentinel_param(
            "sim_expiry_year",
            "Scadenza SIM, anno (dal 2000)",
            "Anno di scadenza della SIM, contato dal 2000",
            "SIM expiry year (since 2000)",
            lambda _i: Bits(_SIM_YEAR),
            0,
            99,
            applies=lambda v: v["sim_expiry_enabled"],
        ),
        param(
            "sim_auto_extension",
            "Incremento automatico scadenza (mesi)",
            "Mesi aggiunti alla scadenza a ogni ricarica",
            "Automatic expiry extension",
            Kind.INT,
            _option(28),
            minimum=0,
            maximum=12,
            unit="mesi",
        ),
        enabled_param(
            "test_sms_enabled",
            "Test SMS",
            "Invia un SMS di prova ogni giorno",
            "Daily test SMS",
            (
                (lambda _i: Bits(OPTIONS + 29), 0),
                (lambda _i: Bits(OPTIONS + 30), 0),
            ),
        ),
        sentinel_param(
            "test_sms_hour",
            "Test SMS, ora",
            "Ora dell'SMS di prova",
            "Test SMS hour",
            lambda _i: Bits(OPTIONS + 29),
            0,
            23,
            applies=lambda v: v["test_sms_enabled"],
        ),
        sentinel_param(
            "test_sms_minute",
            "Test SMS, minuti",
            "Minuti dell'SMS di prova",
            "Test SMS minute",
            lambda _i: Bits(OPTIONS + 30),
            0,
            59,
            applies=lambda v: v["test_sms_enabled"],
        ),
        param(
            "anti_jammer",
            "Anti jammer su squillo",
            "Sensibilità del controllo anti disturbo GSM",
            "Anti-jammer",
            Kind.ENUM,
            _option(31, width=2),
            choices=(
                choice(0, "Disattivato", "Spento", "Off"),
                choice(1, "Alto", "Alta", "High"),
                choice(2, "Medio", "Media", "Medium"),
                choice(3, "Basso", "Bassa", "Low"),
            ),
        ),
        param(
            "country",
            "Nazione",
            "Paese della linea telefonica",
            "Country",
            Kind.ENUM,
            _option(32),
            choices=(
                choice(0, "Italia", "Italia", "Italy"),
                choice(1, "UK", "Regno Unito", "UK"),
                choice(2, "Germania", "Germania", "Germany"),
                choice(3, "Francia", "Francia", "France"),
                choice(4, "Spagna", "Spagna", "Spain"),
            ),
        ),
        number_param(
            "jammer_number",
            "Numero di telefono remoto controllore",
            "Numero che controlla la centrale contro i disturbi GSM",
            "Anti-jammer controller number",
            _jammer(0, size=NUMBER_LEN),
        ),
        param(
            "jammer_interval",
            "Intervallo di controllo (min)",
            "Ogni quanti minuti controlla il disturbo",
            "Anti-jammer interval",
            Kind.INT,
            _jammer(16),
            minimum=5,
            maximum=240,
            unit="min",
        ),
        param(
            "jammer_confirm",
            "Tipo di conferma preallarme",
            "Come il controllore conferma il preallarme",
            "Pre-alarm confirmation",
            Kind.ENUM,
            _jammer(17),
            choices=(
                choice(0, "solo squillo", "Basta lo squillo", "Ring only"),
                choice(1, "conferma su risposta", "Serve la risposta", "Answer"),
            ),
        ),
    ),
)

TABLES: tuple[Table, ...] = (PHONE_NUMBERS, COMMUNICATOR_SETTINGS)
