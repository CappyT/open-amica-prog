"""Special alarms (section 2): 9 fixed events, 2 bytes each, from address 6081."""

from dataclasses import dataclass

from open_amica_prog.sections.model import Bits, Kind, Param, Table

ADDRESS = 6081
RECORD = 2


@dataclass(frozen=True, slots=True)
class SpecialAlarm:
    """Fixed identity of one element of the `special_alarms` table.

    The vendor tool shows a different set of columns for each alarm. `Param.applies` only sees the
    decoded values of the element, so the per-element rules live here, indexed like the table.
    `signal` says what the shared bit 2 means: "siren" (tamper) or "beep" (the alarms that use it).
    `delay_max` is None when the vendor tool hides the delay. `delay_unit` is "s" or "min".
    """

    key: str
    label_it: str
    plain_it: str
    label_en: str
    signal: str | None
    has_sms: bool
    has_voice: bool
    delay_max: int | None
    delay_unit: str | None


ALARMS: tuple[SpecialAlarm, ...] = (
    SpecialAlarm(
        "tamper",
        "Manomissione",
        "Manomissione della centrale",
        "Tamper",
        "siren",
        True,
        True,
        None,
        None,
    ),
    SpecialAlarm(
        "low_battery",
        "Batteria scarica",
        "Batteria della centrale scarica",
        "Low battery",
        "beep",
        True,
        True,
        None,
        None,
    ),
    SpecialAlarm(
        "mains_loss",
        "Assenza rete",
        "Manca la corrente di rete",
        "Mains loss",
        "beep",
        True,
        True,
        255,
        "min",
    ),
    SpecialAlarm("robbery", "Rapina", "Rapina", "Robbery", None, True, True, 255, "s"),
    SpecialAlarm(
        "duress", "Coercizione", "Codice sotto minaccia", "Duress", None, True, True, 255, "s"
    ),
    SpecialAlarm(
        "phone_line_loss",
        "Assenza linea telefonica",
        "Manca la linea telefonica",
        "Phone line loss",
        "beep",
        True,
        True,
        255,
        "s",
    ),
    SpecialAlarm(
        "general_fault",
        "Avaria generale",
        "Guasto generale",
        "General fault",
        None,
        True,
        True,
        None,
        None,
    ),
    SpecialAlarm(
        "mains_return",
        "Ritorno rete",
        "Torna la corrente di rete",
        "Mains return",
        None,
        True,
        True,
        255,
        "s",
    ),
    SpecialAlarm(
        "gsm_fault",
        "Anomalia GSM",
        "Guasto del modulo GSM",
        "GSM fault",
        "beep",
        False,
        True,
        255,
        "min",
    ),
)


def _bit(shift: int):
    return lambda i: Bits(ADDRESS + RECORD * i, shift=shift, width=1)


TABLES: tuple[Table, ...] = (
    Table(
        key="special_alarms",
        section="special_alarms",
        label_it="Allarmi speciali",
        plain_it="Guasti e avvisi della centrale",
        label_en="Special alarms",
        count=len(ALARMS),
        params=(
            Param(
                "voice_call",
                "Evento fonia",
                "Chiama per telefono",
                "Voice call event",
                Kind.BOOL,
                _bit(0),
            ),
            Param("sms", "Evento SMS", "Invia un SMS", "SMS event", Kind.BOOL, _bit(1)),
            Param(
                "local_signal",
                "Attiva sirene / Attiva bip",
                "Segnalazione acustica locale",
                "Sirens / beep",
                Kind.BOOL,
                _bit(2),
            ),
            Param(
                "delay",
                "Ritardo segnalazione",
                "Attesa prima di segnalare",
                "Reporting delay",
                Kind.INT,
                lambda i: Bits(ADDRESS + RECORD * i + 1),
                minimum=0,
                maximum=255,
            ),
        ),
    ),
)
