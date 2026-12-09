"""Zones section, other tables: entry and exit delays, AND groups, shared zone timings."""

from open_amica_prog.sections.model import Bits, Kind, Param, Table

DELAYS = 4
DELAY_ADDR = 2757
AND_GROUPS = 32
AND_ADDR = 2591
AND_SIZE = 5
AND_FLAGS_ADDR = AND_ADDR + AND_GROUPS * AND_SIZE
SETTINGS_ADDR = 2765


def _p(key, label_it, plain_it, label_en, kind, locate, **extra) -> Param:
    return Param(key, label_it, plain_it, label_en, kind, locate, **extra)


def _timing(key, label_it, plain_it, label_en, offset, maximum, unit) -> Param:
    return _p(
        key,
        label_it,
        plain_it,
        label_en,
        Kind.INT,
        lambda _: Bits(SETTINGS_ADDR + offset),
        minimum=1,
        maximum=maximum,
        unit=unit,
    )


DELAYS_TABLE = Table(
    key="zone_delays",
    section="zones",
    label_it="Ritardi zone",
    plain_it="Ritardi delle zone ritardate",
    label_en="Zone delays",
    count=DELAYS,
    params=(
        _p(
            "entry_delay",
            "Ritardo ingresso",
            "Tempo per disinserire all'ingresso",
            "Entry delay",
            Kind.INT,
            lambda i: Bits(DELAY_ADDR + i),
            minimum=1,
            maximum=240,
            unit="s",
        ),
        _p(
            "exit_delay",
            "Ritardo uscita",
            "Tempo per uscire dopo l'inserimento",
            "Exit delay",
            Kind.INT,
            lambda i: Bits(DELAY_ADDR + DELAYS + i),
            minimum=1,
            maximum=240,
            unit="s",
        ),
    ),
)

AND_GROUPS_TABLE = Table(
    key="zone_and_groups",
    section="zones",
    label_it="Gruppi zone AND",
    plain_it="Coppie di zone che devono scattare insieme",
    label_en="Zone AND groups",
    count=AND_GROUPS,
    params=(
        _p(
            "first_zone",
            "Prima zona",
            "Prima zona della coppia",
            "First zone",
            Kind.INT,
            lambda i: Bits(AND_ADDR + AND_SIZE * i, size=2),
            minimum=0,
            maximum=199,
        ),
        _p(
            "second_zone",
            "Seconda zona",
            "Seconda zona della coppia",
            "Second zone",
            Kind.INT,
            lambda i: Bits(AND_ADDR + AND_SIZE * i + 2, size=2),
            minimum=0,
            maximum=200,
        ),
        _p(
            "duration",
            "Durata (secondi)",
            "Tempo entro cui devono scattare",
            "Duration",
            Kind.INT,
            lambda i: Bits(AND_ADDR + AND_SIZE * i + 4),
            minimum=1,
            maximum=240,
            unit="s",
        ),
        _p(
            "directional",
            "Direzionale",
            "Conta l'ordine di scatto",
            "Directional",
            Kind.BOOL,
            lambda i: Bits(AND_FLAGS_ADDR + i // 8, shift=i % 8, width=1),
        ),
    ),
)

SETTINGS_TABLE = Table(
    key="zone_settings",
    section="zones",
    label_it="Zone - Altri parametri",
    plain_it="Tempi comuni a tutte le zone",
    label_en="Zones, other parameters",
    count=1,
    params=(
        _timing(
            "pulse_window",
            "Durata conteggio impulsi (sec)",
            "Tempo per contare gli scatti",
            "Pulse counting window",
            0,
            240,
            "s",
        ),
        _timing(
            "chime_buzzer_duration",
            "Durata chime buzzer (sec)",
            "Durata del suono di chime",
            "Chime buzzer duration",
            1,
            240,
            "s",
        ),
        _timing(
            "chime_audio_repeats",
            "Ripetizioni chime audio",
            "Quante volte ripete l'annuncio",
            "Audio chime repeats",
            2,
            9,
            None,
        ),
        _timing(
            "patrol_duration",
            "Durata ronda (min)",
            "Durata della ronda",
            "Patrol duration",
            3,
            240,
            "min",
        ),
    ),
)

TABLES: tuple[Table, ...] = (DELAYS_TABLE, AND_GROUPS_TABLE, SETTINGS_TABLE)
