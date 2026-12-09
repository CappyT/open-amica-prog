"""Proximity keys (bus modules section): 48 keys with a code, a label and 8 inserter entries.

- Code: 8 bytes at 10 + 8 * key, in the extra segment `header`. A first byte of 0xFF means no key.
- Inserter entries: 10871 + 16 * key + 2 * inserter, 2 bytes each. Byte 0: bit 0 partial arming,
  bit 1 forced arming, bit 2 duress, bit 3 patrol, bits 5..7 type. Byte 1 depends on the type:
  areas (arm and disarm, arm only), output number (command) or scenario number.
- Bit 4 of byte 0 of the first entry is the key flag "SMS on arm and disarm". Bit 4 of byte 0 of
  the second entry is the key flag "temporary".
- Label: 11639 + 16 * key.
"""

from .bus_devices import areas_param
from .communicator_codecs import choice, param
from .model import Bits, Image, Kind, Param, Table

SECTION = "bus_modules"
HEADER = 10
CODE_LEN = 8
ENTRIES = 10871
ENTRY_SIZE = 2
INSERTERS = 8
KEY_SIZE = ENTRY_SIZE * INSERTERS
KEY_COUNT = 48
LABELS = ENTRIES + KEY_SIZE * KEY_COUNT
LABEL_LEN = 16
UNSET = 0xFF
MAX_OUTPUT = 76
MAX_SCENARIO = 10

TYPE_UNUSED, TYPE_ARM_DISARM, TYPE_ARM_ONLY, TYPE_COMMAND, TYPE_SCENARIO = range(5)
KEY_TYPES = (
    choice(TYPE_UNUSED, "Inutilizzata", "Non usata su questo inseritore", "Unused"),
    choice(TYPE_ARM_DISARM, "Ins./Dis.", "Inserisce e disinserisce", "Arm and disarm"),
    choice(TYPE_ARM_ONLY, "Inserimento", "Solo inserisce", "Arm only"),
    choice(TYPE_COMMAND, "Comando", "Comanda un'uscita", "Command"),
    choice(TYPE_SCENARIO, "Scenario", "Avvia uno scenario", "Scenario"),
)
_ARMING = (TYPE_ARM_DISARM, TYPE_ARM_ONLY)


def _read_code(image: Image, index: int) -> str:
    raw = bytes(image[HEADER + CODE_LEN * index : HEADER + CODE_LEN * (index + 1)])
    return "" if raw[0] == UNSET else raw.hex().upper()


def _write_code(buf: bytearray, index: int, value: str) -> None:
    if value == "":
        data = bytes([UNSET]) * CODE_LEN
    else:
        if len(value) != 2 * CODE_LEN or not value.isascii():
            raise ValueError(f"a key code is {2 * CODE_LEN} hexadecimal digits or empty")
        try:
            data = bytes.fromhex(value)
        except ValueError:
            raise ValueError(f"{value!r} is not hexadecimal") from None
        if data[0] == UNSET:
            raise ValueError("a key code cannot start with FF: the panel reads it as no key")
    start = HEADER + CODE_LEN * index
    buf[start : start + CODE_LEN] = data


def _entry(inserter: int, offset: int, **bits: int):
    return lambda i: Bits(ENTRIES + KEY_SIZE * i + ENTRY_SIZE * inserter + offset, **bits)


def _inserter_params(n: int) -> tuple[Param, ...]:
    """Parameters of the key on inserter `n` (1..8), 0-based `inserter = n - 1`."""
    inserter = n - 1
    type_key = f"inserter_{n}_type"
    lbl_it, lbl_en = f" (inseritore {n})", f" (inserter {n})"
    plain_it = f" sull'inseritore {n}"

    def when(*types: int):
        return lambda v: v[type_key] in types

    return (
        param(
            type_key,
            f"Tipo{lbl_it}",
            f"Che cosa fa la chiave{plain_it}",
            f"Type{lbl_en}",
            Kind.ENUM,
            _entry(inserter, 0, shift=5, width=3),
            choices=KEY_TYPES,
        ),
        param(
            f"inserter_{n}_partial",
            f"Parzializzazione{lbl_it}",
            f"Sceglie quali aree inserire avvicinando la chiave{plain_it}",
            f"Partial arming{lbl_en}",
            Kind.BOOL,
            _entry(inserter, 0, width=1),
            applies=when(*_ARMING),
        ),
        param(
            f"inserter_{n}_forced_arm",
            f"Inserimento forzato{lbl_it}",
            f"Inserisce anche con zone aperte{plain_it}",
            f"Forced arming{lbl_en}",
            Kind.BOOL,
            _entry(inserter, 0, shift=1, width=1),
            applies=when(*_ARMING),
        ),
        param(
            f"inserter_{n}_duress",
            f"Coercizione{lbl_it}",
            f"Dà l'allarme di coercizione al disinserimento{plain_it}",
            f"Duress{lbl_en}",
            Kind.BOOL,
            _entry(inserter, 0, shift=2, width=1),
            applies=when(TYPE_ARM_DISARM),
        ),
        param(
            f"inserter_{n}_patrol",
            f"Ronda{lbl_it}",
            f"Reinserisce da solo dopo il disinserimento{plain_it}",
            f"Patrol{lbl_en}",
            Kind.BOOL,
            _entry(inserter, 0, shift=3, width=1),
            applies=when(TYPE_ARM_DISARM),
        ),
        areas_param(
            _entry(inserter, 1),
            f"Aree che la chiave inserisce{plain_it}",
            key=f"inserter_{n}_areas",
            applies=when(*_ARMING),
        ),
        param(
            f"inserter_{n}_command",
            f"Comando{lbl_it}",
            f"Uscita che la chiave comanda{plain_it}",
            f"Command output{lbl_en}",
            Kind.INT,
            _entry(inserter, 1),
            minimum=1,
            maximum=MAX_OUTPUT,
            applies=when(TYPE_COMMAND),
        ),
        param(
            f"inserter_{n}_scenario",
            f"Scenario{lbl_it}",
            f"Scenario che la chiave avvia{plain_it}",
            f"Scenario{lbl_en}",
            Kind.INT,
            _entry(inserter, 1),
            minimum=1,
            maximum=MAX_SCENARIO,
            applies=when(TYPE_SCENARIO),
        ),
    )


KEYS = Table(
    key="keys",
    section=SECTION,
    label_it="Chiavi",
    plain_it="Chiavi di prossimità",
    label_en="Keys",
    count=KEY_COUNT,
    params=(
        Param(
            "code",
            "Codice",
            "Codice della chiave",
            "Code",
            Kind.DIGITS,
            lambda i: Bits(HEADER + CODE_LEN * i, size=CODE_LEN),
            sensitive=True,
            read=_read_code,
            write=_write_code,
        ),
        param(
            "description",
            "Descrizione",
            "Nome della chiave",
            "Description",
            Kind.TEXT,
            lambda i: Bits(LABELS + LABEL_LEN * i, size=LABEL_LEN),
        ),
        param(
            "sms_on_arm_disarm",
            "Invio SMS Ins./Dis.",
            "Manda un SMS a ogni inserimento e disinserimento",
            "SMS on arm and disarm",
            Kind.BOOL,
            lambda i: Bits(ENTRIES + KEY_SIZE * i, shift=4, width=1),
        ),
        param(
            "temporary",
            "Temporanea",
            "Chiave abilitata solo a certe ore",
            "Temporary",
            Kind.BOOL,
            lambda i: Bits(ENTRIES + KEY_SIZE * i + ENTRY_SIZE, shift=4, width=1),
        ),
        *(p for n in range(1, INSERTERS + 1) for p in _inserter_params(n)),
    ),
)

TABLES: tuple[Table, ...] = (KEYS,)
