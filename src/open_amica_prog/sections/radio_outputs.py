"""Events of the 64 outputs of the radio and bus actuators (outputs section, `output_aux`).

Output `i` of the actuators is output `76 + i` of the panel. Its three events are 2 bytes each at
20164 + 1 + 6 * (76 + i): event, then an argument whose meaning depends on the event (areas, zone
or followed output), as for the extra events of `outputs.py`.
"""

from collections.abc import Mapping
from typing import Any

from .model import Bits, Kind, Param, Table
from .outputs import (
    AREA_EVENTS,
    AUX,
    AUX_RECORD,
    COUNT,
    EVENT_FOLLOWS_OUTPUT,
    EXTRA_EVENTS,
    MAX_ZONE,
    ZONE_EVENTS,
)

SECTION = "outputs"
EVENTS_PER_OUTPUT = 3
OUTPUT_COUNT = 64

Values = Mapping[str, Any]


def _address(slot: int, i: int) -> int:
    return AUX + 1 + AUX_RECORD * (COUNT + i) + 2 * (slot - 1)


def _slot_params(slot: int) -> tuple[Param, ...]:
    event = f"event_{slot}"
    lbl_it, lbl_en = f" {slot}", f" {slot}"

    def at(i: int) -> Bits:
        return Bits(_address(slot, i) + 1)

    return (
        Param(
            event,
            f"Tipo evento{lbl_it}",
            f"Quando si attiva{lbl_it}",
            f"Event type{lbl_en}",
            Kind.ENUM,
            lambda i: Bits(_address(slot, i)),
            choices=EXTRA_EVENTS,
        ),
        Param(
            f"areas_{slot}",
            "Aree",
            f"Aree dell'evento{lbl_it}",
            f"Event areas{lbl_en}",
            Kind.BITSET,
            at,
            applies=lambda v: v[event] in AREA_EVENTS,
        ),
        Param(
            f"zone_{slot}",
            "Zona",
            f"Zona dell'evento{lbl_it}",
            f"Event zone{lbl_en}",
            Kind.INT,
            at,
            minimum=0,
            maximum=MAX_ZONE,
            applies=lambda v: v[event] in ZONE_EVENTS,
        ),
        Param(
            f"follow_output_{slot}",
            "Segue uscita",
            f"Uscita seguita{lbl_it}",
            f"Followed output{lbl_en}",
            Kind.INT,
            at,
            minimum=0,
            maximum=COUNT,
            applies=lambda v: v[event] == EVENT_FOLLOWS_OUTPUT,
        ),
    )


RADIO_OUTPUTS = Table(
    key="radio_outputs",
    section=SECTION,
    label_it="Eventi uscite attuatori",
    plain_it="Eventi che attivano le uscite degli attuatori",
    label_en="Actuator output events",
    count=OUTPUT_COUNT,
    params=tuple(p for slot in range(1, EVENTS_PER_OUTPUT + 1) for p in _slot_params(slot)),
)

TABLES: tuple[Table, ...] = (RADIO_OUTPUTS,)
