"""Codes (section 7): the four fixed codes and the 48 user codes, from address 7103.

Layout of the section, all lengths in bytes:

- 7103: code options (bit 0 = six digits).
- 7104, 7110, 7116, 7122: technician, master, remote access and system test code, 6 each.
- 7128: 48 user records of 9 bytes: authority, flags, areas, code (6).
- then 48 descriptions (16), 48 output command masks (10), 48 radio actuator masks (4) and
  48 scenario masks (2). The section ends at 9096.

A code is stored as 6 ASCII digits. A user code that is not set is six 0xFF bytes. In four digit
mode (bit 0 of 7103 clear) the code is the first 4 digits and the last two are "00". The codec reads
the mode bit, shows 4 or 6 digits and refuses a code of the other length.
"""

from collections.abc import Callable, Mapping
from typing import Any

from open_amica_prog.sections.model import Bits, Choice, Kind, Param, Table

OPTIONS = 7103
PRIMARY = {"technician": 7104, "master": 7110, "remote": 7116, "test": 7122}
USERS = 7128
USER_COUNT = 48
USER_RECORD = 9
LABELS = USERS + USER_RECORD * USER_COUNT
LABEL_LEN = 16
COMMANDS = LABELS + LABEL_LEN * USER_COUNT
COMMAND_BYTES = 10
OUTPUT_COUNT = 76
RF_COMMANDS = COMMANDS + COMMAND_BYTES * USER_COUNT
RF_COMMAND_BYTES = 4
SCENARIOS = RF_COMMANDS + RF_COMMAND_BYTES * USER_COUNT
SCENARIO_BYTES = 2
SCENARIO_COUNT = 10

CODE_LEN = 6
UNSET = 0xFF
DIGITS = b"0123456789"

AUTHORITY_COMMAND = 3
AUTHORITY_TECHNICIAN = 2

AUTHORITIES = (
    Choice(0, "Ins./Dis.", "Inserisce e disinserisce", "Arm and disarm"),
    Choice(1, "Inserimento", "Può solo inserire", "Arm only"),
    Choice(2, "Accesso Tecnico", "Accesso da tecnico", "Technical access"),
    Choice(3, "Comando", "Solo comandi, scenari e attuatori", "Command only"),
)

DIGIT_MODES = (
    Choice(0, "4 cifre", "Codici di 4 cifre", "4 digits"),
    Choice(1, "6 cifre", "Codici di 6 cifre", "6 digits"),
)


def _digits(data: bytes | bytearray) -> int:
    return 6 if data[OPTIONS] & 1 else 4


def _read_code(address: Callable[[int], int], *, may_be_unset: bool):
    """Return the code, "" for an unset user code, None for any other bytes.

    The code has 6 digits in six digit mode and its first 4 digits in four digit mode.
    """

    def read(image: bytes, index: int) -> str | None:
        raw = image[address(index) : address(index) + CODE_LEN]
        if all(b in DIGITS for b in raw):
            return raw.decode("ascii")[: _digits(image)]
        if may_be_unset and raw == bytes([UNSET]) * CODE_LEN:
            return ""
        return None

    return read


def _write_code(address: Callable[[int], int], *, may_be_unset: bool):
    """None leaves the bytes as they are: it stands for a stored value that is not a code.

    In four digit mode the panel stores the code followed by "00".
    """

    def write(buf: bytearray, index: int, value: str | None) -> None:
        if value is None:
            return
        digits = _digits(buf)
        if value == "" and may_be_unset:
            data = bytes([UNSET]) * CODE_LEN
        elif len(value) == digits and value.isascii() and value.isdigit():
            data = value.ljust(CODE_LEN, "0").encode("ascii")
        else:
            raise ValueError(f"a code is {digits} digits" + (" or empty" if may_be_unset else ""))
        buf[address(index) : address(index) + CODE_LEN] = data

    return write


def _code_param(
    address: Callable[[int], int],
    *,
    may_be_unset: bool,
    label_it: str,
    plain_it: str,
    label_en: str,
):
    return Param(
        "code",
        label_it,
        plain_it,
        label_en,
        Kind.DIGITS,
        lambda i: Bits(address(i), size=CODE_LEN),
        sensitive=True,
        read=_read_code(address, may_be_unset=may_be_unset),
        write=_write_code(address, may_be_unset=may_be_unset),
    )


def _primary(key: str, label_it: str, plain_it: str, label_en: str) -> Table:
    def address(_i: int) -> int:
        return PRIMARY[key]

    return Table(
        key=f"{key}_code",
        section="codes",
        label_it=label_it,
        plain_it=plain_it,
        label_en=label_en,
        count=1,
        params=(
            _code_param(
                address,
                may_be_unset=False,
                label_it="Codice",
                plain_it=plain_it,
                label_en=label_en,
            ),
        ),
    )


def _not_command(values: Mapping[str, Any]) -> bool:
    return values["authority"] != AUTHORITY_COMMAND


def _full_rights(values: Mapping[str, Any]) -> bool:
    return values["authority"] not in (AUTHORITY_TECHNICIAN, AUTHORITY_COMMAND)


def _user_flag(key, label_it, plain_it, label_en, shift, applies):
    return Param(
        key,
        label_it,
        plain_it,
        label_en,
        Kind.BOOL,
        lambda i: Bits(USERS + USER_RECORD * i + 1, shift=shift, width=1),
        applies=applies,
    )


def _user_address(i: int) -> int:
    return USERS + USER_RECORD * i + 3


TABLES: tuple[Table, ...] = (
    Table(
        key="code_options",
        section="codes",
        label_it="Numero cifre codice",
        plain_it="Lunghezza dei codici",
        label_en="Code length",
        count=1,
        params=(
            Param(
                "digits",
                "Numero cifre codice",
                "Quante cifre hanno i codici",
                "Code digits",
                Kind.ENUM,
                lambda _i: Bits(OPTIONS, shift=0, width=1),
                choices=DIGIT_MODES,
            ),
        ),
    ),
    _primary("technician", "Codice Tecnico", "Codice dell'installatore", "Technician code"),
    _primary("master", "Codice Master", "Codice principale dell'utente", "Master code"),
    _primary(
        "remote", "Codice Accesso Remoto", "Codice per comandare da remoto", "Remote access code"
    ),
    _primary("test", "Codice Test Impianto", "Codice per provare l'impianto", "System test code"),
    Table(
        key="user_codes",
        section="codes",
        label_it="Codici Utente",
        plain_it="Codici degli utenti",
        label_en="User codes",
        count=USER_COUNT,
        params=(
            _code_param(
                _user_address,
                may_be_unset=True,
                label_it="Codice",
                plain_it="Codice dell'utente",
                label_en="Code",
            ),
            Param(
                "description",
                "Descrizione",
                "Nome dell'utente",
                "Description",
                Kind.TEXT,
                lambda i: Bits(LABELS + LABEL_LEN * i, size=LABEL_LEN),
            ),
            Param(
                "authority",
                "Livello di autorità",
                "Cosa può fare",
                "Authority level",
                Kind.ENUM,
                lambda i: Bits(USERS + USER_RECORD * i),
                choices=AUTHORITIES,
            ),
            Param(
                "areas",
                "Aree associate",
                "Aree che gestisce",
                "Areas",
                Kind.BITSET,
                lambda i: Bits(USERS + USER_RECORD * i + 2),
                applies=_not_command,
            ),
            _user_flag(
                "quick_arm",
                "Ins./Dis. rapido aree",
                "Inserimento rapido delle aree",
                "Quick arm",
                0,
                _full_rights,
            ),
            _user_flag(
                "exclusion",
                "Abilitato ad escludere zone",
                "Può escludere zone",
                "May bypass zones",
                1,
                _not_command,
            ),
            _user_flag(
                "forced_arm",
                "Inserimento forzato",
                "Inserisce con zone aperte",
                "Forced arming",
                2,
                _full_rights,
            ),
            _user_flag(
                "double_disarm",
                "Funzione doppio disinserimento",
                "Disinserisce in due passaggi",
                "Double disarm",
                3,
                _full_rights,
            ),
            _user_flag(
                "sms_on_arm_disarm",
                "Invio SMS Ins./Dis.",
                "Manda un SMS a ogni inserimento e disinserimento",
                "SMS on arm and disarm",
                4,
                _full_rights,
            ),
            _user_flag(
                "extraordinary_request",
                "Abilita Rich. Straordin.",
                "Può chiedere il lavoro straordinario",
                "Extraordinary request",
                5,
                _not_command,
            ),
            _user_flag("temporary", "Temporaneo", "Codice temporaneo", "Temporary", 6, None),
            _user_flag("patrol", "Ronda", "Codice di ronda", "Patrol", 7, _full_rights),
            Param(
                "commands",
                "Comandi",
                "Uscite che può comandare",
                "Output commands",
                Kind.BITSET,
                lambda i: Bits(
                    COMMANDS + COMMAND_BYTES * i, size=COMMAND_BYTES, width=OUTPUT_COUNT
                ),
            ),
            Param(
                "rf_commands",
                "Comandi attuatori",
                "Attuatori radio che può comandare",
                "Radio actuator commands",
                Kind.BITSET,
                lambda i: Bits(RF_COMMANDS + RF_COMMAND_BYTES * i, size=RF_COMMAND_BYTES),
            ),
            Param(
                "scenarios",
                "Scenari",
                "Scenari che può avviare",
                "Scenarios",
                Kind.BITSET,
                lambda i: Bits(
                    SCENARIOS + SCENARIO_BYTES * i, size=SCENARIO_BYTES, width=SCENARIO_COUNT
                ),
            ),
        ),
    ),
)
