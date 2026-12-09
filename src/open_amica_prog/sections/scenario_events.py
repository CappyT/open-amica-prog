"""Event codes of the scenarios section: 12 little endian 16-bit numbers at 17451 (24 bytes)."""

from .model import Bits, Kind, Param, Table

SECTION = "scenarios"
BASE = 17451
COUNT = 12

TABLES: tuple[Table, ...] = (
    Table(
        key="event_codes",
        section=SECTION,
        label_it="Codici evento",
        plain_it="Codici numerici degli eventi",
        label_en="Event codes",
        count=COUNT,
        params=(
            Param(
                "code",
                "Codice evento",
                "Numero che identifica l'evento",
                "Event code",
                Kind.INT,
                lambda i: Bits(BASE + 2 * i, size=2),
                minimum=0,
                maximum=0xFFFF,
            ),
        ),
    ),
)
