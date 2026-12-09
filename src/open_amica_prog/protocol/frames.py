"""Plain (pre-encryption) payloads of the Amica LAN protocol.

A request payload ends with an XOR checksum byte. A reply payload of one byte is a status
byte without checksum. A longer reply payload ends with the checksum, which XOR-s to zero
with the data.
"""

from .cipher import checksum
from .errors import ChecksumError

OP_TECHNICIAN_CODE = 0x01
OP_REMOTE_CODE = 0x02
OP_VERSION = 0x03
OP_WRITE = 0x10
OP_READ = 0x30
OP_EXTENDED = 0x80

SUB_IDENTIFY = 0x02
SUB_PROGRAMMING_OLD = 0x05
SUB_PROGRAMMING_NEW = 0x07

ACK = 0x06
BUSY = 0x1B
# The panel reply to a refusal is not documented; the simulator uses this value.
NAK = 0x15

WEB_VERSION_0_REPLY = 21

MAX_READ_BLOCK = 238
MAX_WRITE_BLOCK = 230
PAGE_SIZE = 4096
ADDRESS_LIMIT = 0x10000
# The vendor programmer writes from address 394 (PRGMODPROG) and never below, except in the
# key-programming mode (address 10).
WRITE_FLOOR = 394

# A write of zero bytes at this address closes the programming session.
END_PROGRAMMING_ADDRESS = 0x0201


def seal(body: bytes) -> bytes:
    """Append the XOR checksum."""
    return body + bytes([checksum(body)])


def unseal(payload: bytes) -> bytes:
    """Verify and strip the checksum of a reply payload. One byte is returned as it is."""
    if len(payload) <= 1:
        return payload
    if checksum(payload) != 0:
        raise ChecksumError("reply checksum mismatch")
    return payload[:-1]


def validate_code(code: str) -> None:
    """Raise ValueError unless the code is 1..16 ASCII digits. The message never shows it."""
    if not (code.isascii() and code.isdigit() and 1 <= len(code) <= 16):
        raise ValueError("a panel code is 1..16 digits")


def code_request(opcode: int, code: str) -> bytes:
    validate_code(code)
    return seal(bytes([opcode, len(code)]) + code.encode("ascii"))


def version_request() -> bytes:
    return seal(bytes([OP_VERSION, 0x01, 0x05]))


def identify_request() -> bytes:
    return seal(bytes([OP_EXTENDED, SUB_IDENTIFY]))


def programming_subcommand(web_version: int, firmware_id: int) -> int:
    """Pick the programming header variant, as the vendor programmer does.

    The vendor tests the firmware byte of the identification reply (68 for 6.8), not the
    device type byte.
    """
    if web_version > 0 and firmware_id > 27:
        return SUB_PROGRAMMING_NEW
    return SUB_PROGRAMMING_OLD


def programming_header_request(subcommand: int) -> bytes:
    return seal(bytes([OP_EXTENDED, subcommand]))


def _address_bytes(address: int) -> bytes:
    return bytes([address & 0xFF, address >> 8, 0])


def read_request(address: int, length: int) -> bytes:
    return seal(bytes([OP_READ]) + _address_bytes(address) + bytes([length]))


def write_request(address: int, data: bytes) -> bytes:
    return seal(bytes([OP_WRITE]) + _address_bytes(address) + bytes([len(data)]) + data)


def end_programming_request() -> bytes:
    return write_request(END_PROGRAMMING_ADDRESS, b"")


def split_write(address: int, length: int) -> list[tuple[int, int]]:
    """Split a write into (address, length) blocks: max 230 bytes, never across a 4096 page."""
    blocks = []
    end = address + length
    while address < end:
        page_end = (address // PAGE_SIZE + 1) * PAGE_SIZE
        size = min(MAX_WRITE_BLOCK, end - address, page_end - address)
        blocks.append((address, size))
        address += size
    return blocks


def split_read(address: int, length: int) -> list[tuple[int, int]]:
    """Split a read into (address, length) blocks of max 238 bytes."""
    return [
        (start, min(MAX_READ_BLOCK, address + length - start))
        for start in range(address, address + length, MAX_READ_BLOCK)
    ]
