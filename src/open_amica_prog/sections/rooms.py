"""Rooms section: 8 rooms of 96 bytes, each with a climate setup and the items it groups.

Section `rooms` starts at 17551, 768 bytes. One room:
  0       icon number (0 or 0xFF: room not programmed)
  1       map number
  2..6    thermostat, climate manager, heating output, cooling output, remote climate command
  7       bit 0: external climate
  8..49   zones (42 bytes, one bit each)
  50..53  areas (32 bits)
  54..71  output commands (144 bits)
  72..79  radio actuator commands (64 bits)
  80..95  description
"""

from .communicator_codecs import members, param
from .model import Bits, Kind, Param, Table

SECTION = "rooms"
BASE = 17551
ROOM = 96
ROOMS = 8
UNPROGRAMMED = (0x00, 0xFF)
DEFAULT_ICON = 1


def _room(offset: int, **bits: int):
    return lambda i: Bits(BASE + ROOM * i + offset, **bits)


def _programmed_param() -> Param:
    icon = _room(0)

    def read(image: bytes, index: int) -> bool:
        return icon(index).read(image) not in UNPROGRAMMED

    def write(buf: bytearray, index: int, value: bool) -> None:
        icon(index).write(buf, DEFAULT_ICON if value else 0)

    return param(
        "programmed",
        "Programmato",
        "L'ambiente è in uso",
        "Programmed",
        Kind.BOOL,
        icon,
        read=read,
        write=write,
    )


def _applies_programmed(values) -> bool:
    return values["programmed"]


def _climate(key: str, offset: int, it: str, plain: str, en: str) -> Param:
    return param(
        key,
        it,
        plain,
        en,
        Kind.INT,
        _room(offset),
        minimum=0,
        maximum=255,
        applies=_applies_programmed,
    )


ROOMS_TABLE = Table(
    key="rooms",
    section=SECTION,
    label_it="Ambienti",
    plain_it="Ambienti della casa",
    label_en="Rooms",
    count=ROOMS,
    params=(
        _programmed_param(),
        param(
            "description",
            "Descrizione",
            "Nome dell'ambiente",
            "Description",
            Kind.TEXT,
            _room(80, size=16),
            applies=_applies_programmed,
        ),
        param(
            "icon",
            "Icona",
            "Numero dell'icona dell'ambiente (0: non programmato)",
            "Icon",
            Kind.INT,
            _room(0),
            minimum=0,
            maximum=255,
        ),
        param(
            "map",
            "Mappa",
            "Numero della mappa dell'ambiente",
            "Map",
            Kind.INT,
            _room(1),
            minimum=0,
            maximum=255,
            applies=_applies_programmed,
        ),
        _climate(
            "thermostat",
            2,
            "Termostato",
            "Numero del termostato dell'ambiente (0: nessuno)",
            "Thermostat",
        ),
        _climate(
            "climate_manager",
            3,
            "Simplya per la gestione clima",
            "Tastiera Simplya che gestisce il clima (0: nessuna)",
            "Climate manager",
        ),
        _climate(
            "heating_output",
            4,
            "Uscita comando caldaia (inverno)",
            "Uscita che accende la caldaia (0: nessuna)",
            "Heating output",
        ),
        _climate(
            "cooling_output",
            5,
            "Uscita comando clima (estate)",
            "Uscita che accende il condizionatore (0: nessuna)",
            "Cooling output",
        ),
        _climate(
            "remote_climate_command",
            6,
            "Comando remoto fonia/SMS",
            "Uscita comandata da telefono (0: nessuna)",
            "Remote voice/SMS command",
        ),
        param(
            "external_climate",
            "Esterno (2PIR+MW)",
            "Il termostato è esterno",
            "External climate",
            Kind.BOOL,
            _room(7, width=1),
            applies=_applies_programmed,
        ),
        param(
            "zones",
            "Zone",
            "Zone dell'ambiente",
            "Zones",
            Kind.BITSET,
            _room(8, size=42),
            applies=_applies_programmed,
        ),
        param(
            "areas",
            "Aree",
            "Aree dell'ambiente",
            "Areas",
            Kind.BITSET,
            _room(50, size=4),
            choices=members("Area", "Area", "Area", 32),
            applies=_applies_programmed,
        ),
        param(
            "commands",
            "Comandi",
            "Uscite comandate dall'ambiente",
            "Commands",
            Kind.BITSET,
            _room(54, size=18),
            applies=_applies_programmed,
        ),
        param(
            "rf_commands",
            "Comandi attuatori",
            "Comandi degli attuatori radio dell'ambiente",
            "Actuator commands",
            Kind.BITSET,
            _room(72, size=8),
            applies=_applies_programmed,
        ),
    ),
)

TABLES: tuple[Table, ...] = (ROOMS_TABLE,)
