"""Scenarios: 10 scenarios of 16 actions each. The actions are a table of their own.

Action element `n` belongs to scenario `n // ACTIONS` and is its action `n % ACTIONS`.
"""

from collections.abc import Mapping
from typing import Any

from open_amica_prog.sections.model import Bits, Choice, Kind, Param, Table, read_value

SCENARIOS = 10
ACTIONS = 16
BASE = 16471
ACTION_SIZE = 5
SCENARIO_SIZE = 2 + ACTIONS * ACTION_SIZE
LABEL_ADDR = BASE + SCENARIO_SIZE * SCENARIOS
LABEL_SIZE = 16

ACT_NONE, ACT_ARM, ACT_DISARM, ACT_ON, ACT_OFF, ACT_BYPASS_ON, ACT_BYPASS_OFF = range(7)
ACT_CHIME_ON, ACT_CHIME_OFF, ACT_DELAY, ACT_SCENARIO, ACT_ON_TIMED = range(7, 12)
OUTPUTS = 76

Values = Mapping[str, Any]


def _p(key, label_it, plain_it, label_en, kind, locate, **extra) -> Param:
    return Param(key, label_it, plain_it, label_en, kind, locate, **extra)


def _scenario(index: int) -> int:
    return BASE + SCENARIO_SIZE * index


def _action(index: int) -> int:
    scenario, action = divmod(index, ACTIONS)
    return _scenario(scenario) + 2 + ACTION_SIZE * action


def _arg(offset: int, **bits):
    return lambda i: Bits(_action(i) + 1 + offset, **bits)


def _types(*kinds: int):
    return lambda v: v["type"] in kinds


def _is_radio(v: Values) -> bool:
    return not 1 <= v["output"] <= OUTPUTS


def _choices(*rows: tuple[str, str, str]) -> tuple[Choice, ...]:
    return tuple(Choice(raw, *row) for raw, row in enumerate(rows))


_SCENARIO_TYPES = _choices(
    ("Inserimento", "Inserisce o disinserisce le aree", "Arming"),
    ("Comando", "Comanda uscite e funzioni", "Command"),
)

_ACTION_TYPES = _choices(
    ("Nessuna", "Nessuna azione", "None"),
    ("Inserimento", "Inserisce delle aree", "Arm"),
    ("Disinserimento", "Disinserisce delle aree", "Disarm"),
    ("Attiva comando", "Accende un'uscita", "Output on"),
    ("Disattiva comando", "Spegne un'uscita", "Output off"),
    ("Attiva bypass", "Esclude una zona", "Bypass on"),
    ("Disattiva bypass", "Riammette una zona", "Bypass off"),
    ("Attiva Chime", "Attiva il chime di una zona", "Chime on"),
    ("Disattiva Chime", "Disattiva il chime di una zona", "Chime off"),
    ("Ritardo", "Aspetta prima dell'azione dopo", "Delay"),
    ("Scenario", "Avvia un altro scenario", "Scenario"),
    ("Attiva comando temporizzato", "Accende un'uscita per un tempo", "Timed output on"),
)

SCENARIOS_TABLE = Table(
    key="scenarios",
    section="scenarios",
    label_it="Scenari",
    plain_it="Scenari",
    label_en="Scenarios",
    count=SCENARIOS,
    params=(
        _p(
            "name",
            "Descrizione",
            "Nome dello scenario",
            "Scenario description",
            Kind.TEXT,
            lambda i: Bits(LABEL_ADDR + LABEL_SIZE * i, size=LABEL_SIZE),
        ),
        _p(
            "enabled",
            "Seleziona scenario",
            "Scenario attivo",
            "Enabled",
            Kind.BOOL,
            lambda i: Bits(_scenario(i), shift=1, width=1),
        ),
        _p(
            "require_code",
            "Rich. Codice",
            "Chiede il codice",
            "Code required",
            Kind.BOOL,
            lambda i: Bits(_scenario(i), width=1),
        ),
        _p(
            "type",
            "Tipo",
            "Che cosa fa",
            "Scenario type",
            Kind.ENUM,
            lambda i: Bits(_scenario(i), shift=4, width=4),
            choices=_SCENARIO_TYPES,
        ),
        _p(
            "icon",
            "Icona",
            "Icona",
            "Icon",
            Kind.INT,
            lambda i: Bits(_scenario(i) + 1),
            minimum=0,
            maximum=30,
        ),
    ),
)

ACTIONS_TABLE = Table(
    key="scenario_actions",
    section="scenarios",
    label_it="Azioni degli scenari",
    plain_it="Azioni degli scenari",
    label_en="Scenario actions",
    count=SCENARIOS * ACTIONS,
    params=(
        _p(
            "type",
            "Azione",
            "Che cosa fa",
            "Action",
            Kind.ENUM,
            lambda i: Bits(_action(i), width=5),
            choices=_ACTION_TYPES,
        ),
        _p(
            "forced",
            "Ins. forz.",
            "Inserisce anche con zone aperte",
            "Forced",
            Kind.BOOL,
            lambda i: Bits(_action(i), shift=6, width=1),
            applies=_types(ACT_ARM, ACT_DISARM),
        ),
        _p(
            "stay",
            "Ins. resta",
            "Inserimento con presenti in casa",
            "Stay",
            Kind.BOOL,
            lambda i: Bits(_action(i), shift=7, width=1),
            applies=_types(ACT_ARM, ACT_DISARM),
        ),
        _p(
            "areas",
            "Aree",
            "Aree interessate",
            "Areas",
            Kind.BITSET,
            _arg(0),
            applies=_types(ACT_ARM, ACT_DISARM),
        ),
        _p(
            "zone",
            "Zona",
            "Zona interessata",
            "Zone",
            Kind.INT,
            _arg(0, size=2),
            minimum=1,
            maximum=199,
            applies=_types(ACT_BYPASS_ON, ACT_BYPASS_OFF, ACT_CHIME_ON, ACT_CHIME_OFF),
        ),
        _p(
            "delay",
            "Ritardo",
            "Attesa prima dell'azione dopo",
            "Delay",
            Kind.INT,
            _arg(0),
            minimum=1,
            maximum=240,
            applies=_types(ACT_DELAY),
        ),
        _p(
            "scenario",
            "Scenario",
            "Scenario da avviare",
            "Scenario",
            Kind.INT,
            _arg(0),
            minimum=1,
            maximum=SCENARIOS,
            applies=_types(ACT_SCENARIO),
        ),
        _p(
            "output",
            "Comando",
            "Uscita da comandare",
            "Output",
            Kind.INT,
            _arg(0),
            minimum=0,
            maximum=OUTPUTS,
            applies=_types(ACT_ON, ACT_OFF, ACT_ON_TIMED),
        ),
        _p(
            "radio_activator",
            "Comando",
            "Attivatore radio da comandare",
            "Radio activator",
            Kind.INT,
            _arg(1),
            minimum=1,
            maximum=32,
            applies=lambda v: v["type"] in (ACT_ON, ACT_OFF, ACT_ON_TIMED) and _is_radio(v),
        ),
        _p(
            "radio_button",
            "Comando",
            "Tasto dell'attivatore radio",
            "Radio button",
            Kind.INT,
            _arg(2),
            minimum=1,
            maximum=2,
            applies=lambda v: v["type"] in (ACT_ON, ACT_OFF, ACT_ON_TIMED) and _is_radio(v),
        ),
        _p(
            "dimmer",
            "Intensità dimmer",
            "Intensità della luce",
            "Dimmer level",
            Kind.INT,
            _arg(3),
            minimum=1,
            maximum=7,
            applies=lambda v: v["type"] in (ACT_ON, ACT_OFF) and _is_radio(v),
        ),
        _p(
            "duration",
            "Durata (sec)",
            "Per quanto tempo resta acceso",
            "Duration",
            Kind.INT,
            _arg(3),
            minimum=1,
            maximum=240,
            unit="s",
            applies=_types(ACT_ON_TIMED),
        ),
    ),
)

TABLES: tuple[Table, ...] = (SCENARIOS_TABLE, ACTIONS_TABLE)


def scenario_actions(image: bytes, scenario: int) -> list[dict[str, Any]]:
    """Decoded actions of one scenario (0-based), in order, without the empty slots."""
    if not 0 <= scenario < SCENARIOS:
        raise IndexError(f"scenario {scenario} out of 0..{SCENARIOS - 1}")
    first = scenario * ACTIONS
    actions = (
        {p.key: read_value(p, image, first + n) for p in ACTIONS_TABLE.params}
        for n in range(ACTIONS)
    )
    return [a for a in actions if a["type"] != ACT_NONE]
