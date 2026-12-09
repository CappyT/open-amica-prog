"""Frame cipher of the Amica LAN protocol (TCP port 5000).

A frame is: [total length][swap index][key offset][5 positions][5 filler bytes][payload].
The payload starts at offset 13. Byte 0 is plain. Every other byte is XOR-ed with the
fixed general key. Inside, bytes 3.. are XOR-ed with the 36-byte session key (the panel
sends that key in the first frame, protected with the fixed internal key), five bytes
are permuted by one of six tables, and five filler bytes are swapped into the payload.

The key and table constants are interoperability data: the panel only accepts frames
built with them.
"""

import random
from typing import Protocol

from .errors import ChecksumError

PAYLOAD_OFFSET = 13
SESSION_KEY_LENGTH = 36
KEY_FRAME_LENGTH = PAYLOAD_OFFSET + SESSION_KEY_LENGTH
MAX_PAYLOAD = 255 - PAYLOAD_OFFSET

GENERAL_KEY = bytes(
    [
        36, 21, 103, 72, 18, 226, 169, 176, 23, 1, 250, 31, 86, 11, 92, 3,
        36, 61, 199, 152, 81, 104, 193, 212, 169, 26, 73, 83, 220, 170, 56, 20,
        246, 188, 32, 81, 157, 96, 231, 54,
    ]
)  # fmt: skip

INTERNAL_KEY = bytes([165, 52, 33, 9, 136, 84, 23, 229, 60, 26, 98, 32, 103, 4, 193, 69])

TRANSPOSITIONS = (
    (3, 4, 0, 2, 1),
    (2, 0, 4, 1, 3),
    (4, 1, 2, 3, 0),
    (4, 2, 3, 0, 1),
    (1, 3, 4, 0, 2),
    (3, 0, 1, 4, 2),
)


class RandomSource(Protocol):
    def randint(self, a: int, b: int, /) -> int: ...


def checksum(data: bytes) -> int:
    """XOR of all bytes."""
    result = 0
    for byte in data:
        result ^= byte
    return result


def _xor_cyclic(data: bytearray, start: int, key: bytes, key_offset: int = 0) -> None:
    for i in range(start, len(data)):
        data[i] ^= key[(i - start + key_offset) % len(key)]


def _permute(data: bytearray, table: tuple[int, ...]) -> None:
    window = bytes(data[3 + table[i]] for i in range(5))
    data[3:8] = window


def _unpermute(data: bytearray, table: tuple[int, ...]) -> None:
    window = bytearray(5)
    for i in range(5):
        window[table[i]] = data[3 + i]
    data[3:8] = window


def _seal(
    data: bytearray, rng: RandomSource, inner_key: bytes, max_offset: int, *, offset_in_key: bool
) -> bytes:
    """Randomise the header of a frame with a plain payload, then apply the XOR layers.

    The session key starts at the frame offset byte; the internal key (key frame) starts at 0.
    """
    span = min(len(data) - PAYLOAD_OFFSET, 240)
    positions = [rng.randint(8, span + 12) for _ in range(5)]
    swap_index = rng.randint(3, span + 12)
    offset = rng.randint(0, max_offset)
    data[0] = len(data)
    data[1] = swap_index
    data[2] = offset
    for i in range(5):
        data[3 + i] = positions[i]
        data[8 + i] = rng.randint(0, 255)
    for i in range(5):
        data[positions[i]], data[8 + i] = data[8 + i], data[positions[i]]
    _permute(data, TRANSPOSITIONS[offset % 6])
    _xor_cyclic(data, 3, inner_key, offset if offset_in_key else 0)
    data[swap_index], data[2] = data[2], data[swap_index]
    _xor_cyclic(data, 1, GENERAL_KEY)
    return bytes(data)


def encrypt_frame(payload: bytes, session_key: bytes, rng: RandomSource | None = None) -> bytes:
    """Build a frame that carries `payload` (checksum byte included by the caller)."""
    if not 0 < len(payload) <= MAX_PAYLOAD:
        raise ValueError(f"payload length must be 1..{MAX_PAYLOAD}, got {len(payload)}")
    if len(session_key) != SESSION_KEY_LENGTH:
        raise ValueError(f"session key must be {SESSION_KEY_LENGTH} bytes")
    data = bytearray(PAYLOAD_OFFSET) + payload
    rng = rng or random.SystemRandom()
    return _seal(data, rng, session_key, SESSION_KEY_LENGTH - 1, offset_in_key=True)


def decrypt_frame(frame: bytes, session_key: bytes) -> bytes:
    """Return the payload of a frame. Raises ChecksumError when the frame is undecodable."""
    if len(frame) <= PAYLOAD_OFFSET:
        raise ChecksumError(f"frame of {len(frame)} bytes has no payload")
    data = bytearray(frame)
    _xor_cyclic(data, 1, GENERAL_KEY)
    swap_index = data[1]
    if swap_index >= len(data):
        raise ChecksumError("swap index outside the frame")
    data[swap_index], data[2] = data[2], data[swap_index]
    offset = data[2]
    _xor_cyclic(data, 3, session_key, offset)
    _unpermute(data, TRANSPOSITIONS[offset % 6])
    _unswap_fillers(data)
    return bytes(data[PAYLOAD_OFFSET:])


def _unswap_fillers(data: bytearray) -> None:
    for i in range(4, -1, -1):
        position = data[3 + i]
        if position >= len(data):
            raise ChecksumError("filler position outside the frame")
        data[position], data[8 + i] = data[8 + i], data[position]


def encrypt_key_frame(session_key: bytes, rng: RandomSource | None = None) -> bytes:
    """Build the first frame of a session (panel side). Used by the simulator."""
    if len(session_key) != SESSION_KEY_LENGTH:
        raise ValueError(f"session key must be {SESSION_KEY_LENGTH} bytes")
    rng = rng or random.SystemRandom()
    data = bytearray(PAYLOAD_OFFSET) + session_key
    return _seal(data, rng, INTERNAL_KEY, len(TRANSPOSITIONS) - 1, offset_in_key=False)


def decrypt_key_frame(frame: bytes) -> bytes:
    """Return the 36-byte session key from the first frame the panel sends."""
    if len(frame) != KEY_FRAME_LENGTH:
        raise ChecksumError(f"key frame must be {KEY_FRAME_LENGTH} bytes, got {len(frame)}")
    data = bytearray(frame)
    _xor_cyclic(data, 1, GENERAL_KEY)
    swap_index = data[1]
    if swap_index >= len(data):
        raise ChecksumError("swap index outside the frame")
    data[swap_index], data[2] = data[2], data[swap_index]
    table = data[2]
    if table >= len(TRANSPOSITIONS):
        raise ChecksumError("transposition table index out of range")
    _xor_cyclic(data, 3, INTERNAL_KEY)
    _unpermute(data, TRANSPOSITIONS[table])
    _unswap_fillers(data)
    return bytes(data[PAYLOAD_OFFSET:])
