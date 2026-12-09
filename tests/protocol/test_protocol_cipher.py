import contextlib
import random

import pytest

from open_amica_prog.protocol.cipher import (
    KEY_FRAME_LENGTH,
    MAX_PAYLOAD,
    PAYLOAD_OFFSET,
    checksum,
    decrypt_frame,
    decrypt_key_frame,
    encrypt_frame,
    encrypt_key_frame,
)
from open_amica_prog.protocol.errors import ChecksumError

SESSION_KEY = bytes.fromhex(
    "030a11181f262d343b424950575e656c737a81888f969da4abb2b9c0c7ced5dce3eaf1f8"
)


class Scripted:
    """Random source that returns fixed values and checks that they fit the requested range."""

    def __init__(self, values):
        self.values = list(values)

    def randint(self, a, b):
        value = self.values.pop(0)
        assert a <= value <= b
        return value


# (payload, scripted random values, frame). The frames were produced by an independent
# implementation of the vendor algorithm (the ha-combivox encryption module).
FRAME_VECTORS = [
    pytest.param(
        bytes.fromhex("03010507"),
        [8, 10, 12, 9, 15, 11, 17, 0xA5, 0x5A, 0x3C, 0xC3, 0x7E],
        "112f9b14c19062338870d4eba395cdc8d1",
        id="version-request",
    ),
    pytest.param(
        bytes.fromhex("30000100eedf"),
        [9, 8, 16, 12, 10, 5, 35, 1, 2, 3, 4, 5],
        "132117934231f9a1ae3328cb2424420d579487",
        id="read-request-key-offset-35",
    ),
    pytest.param(
        bytes(range(0x10, 0x24)),
        [8, 20, 30, 31, 32, 25, 4, 0xFF, 0, 0x80, 0x7F, 0x11],
        "213db06c711fde8c0d49708f6223763d6ab1a05e0ed4d5707dadc7908229f6a4ef",
        id="twenty-byte-payload",
    ),
    pytest.param(
        bytes([6]),
        [13, 8, 9, 10, 11, 3, 2, 1, 2, 3, 4, 5],
        "0e270f655804ce89862f47b64900",
        id="ack",
    ),
]

KEY_FRAME_VECTORS = [
    pytest.param(
        [8, 9, 10, 11, 12, 4, 3, 1, 2, 3, 4, 5],
        "31202bce4b38e328e502e7c20037212a1ffa5e4f984b2300d0e9a11025cdf0de98b86f18c117dbd6a2f43e8e"
        "8e93283f4c",
        id="table-3",
    ),
    pytest.param(
        [20, 30, 40, 45, 48, 30, 5, 0xAA, 0xBB, 0xCC, 0xDD, 0xEE],
        "313a8eef682ddb09d07a2425fd37212a1ffa5e4f064b2300d0e9a11025cdafde98b86f18c117dbd6aef43e8e"
        "8ead283f5a",
        id="table-5",
    ),
]


@pytest.mark.parametrize(("payload", "script", "frame_hex"), FRAME_VECTORS)
def test_encrypt_matches_vector(payload, script, frame_hex):
    frame = encrypt_frame(payload, SESSION_KEY, Scripted(script))
    assert frame.hex() == frame_hex
    assert frame[0] == len(payload) + PAYLOAD_OFFSET


@pytest.mark.parametrize(("payload", "script", "frame_hex"), FRAME_VECTORS)
def test_decrypt_vector(payload, script, frame_hex):
    assert decrypt_frame(bytes.fromhex(frame_hex), SESSION_KEY) == payload


@pytest.mark.parametrize(("script", "frame_hex"), KEY_FRAME_VECTORS)
def test_key_frame_vector(script, frame_hex):
    assert decrypt_key_frame(bytes.fromhex(frame_hex)) == SESSION_KEY
    assert encrypt_key_frame(SESSION_KEY, Scripted(script)).hex() == frame_hex


def test_round_trip_every_payload_length():
    rng = random.Random(1234)
    for length in range(1, MAX_PAYLOAD + 1):
        key = rng.randbytes(36)
        payload = rng.randbytes(length)
        frame = encrypt_frame(payload, key, rng)
        assert len(frame) == length + PAYLOAD_OFFSET
        assert decrypt_frame(frame, key) == payload


def test_round_trip_key_frame():
    rng = random.Random(99)
    for _ in range(200):
        key = rng.randbytes(36)
        frame = encrypt_key_frame(key, rng)
        assert len(frame) == KEY_FRAME_LENGTH
        assert decrypt_key_frame(frame) == key


def test_system_random_default_round_trips():
    frame = encrypt_frame(b"\x01\x02\x03", SESSION_KEY)
    assert decrypt_frame(frame, SESSION_KEY) == b"\x01\x02\x03"


def test_wrong_session_key_does_not_decrypt():
    frame = encrypt_frame(b"hello world", SESSION_KEY, random.Random(5))
    other = bytes(reversed(SESSION_KEY))
    with contextlib.suppress(ChecksumError):
        assert decrypt_frame(frame, other) != b"hello world"


def test_frame_without_payload_is_rejected():
    with pytest.raises(ChecksumError):
        decrypt_frame(bytes(PAYLOAD_OFFSET), SESSION_KEY)


def test_key_frame_with_wrong_length_is_rejected():
    with pytest.raises(ChecksumError):
        decrypt_key_frame(bytes(KEY_FRAME_LENGTH - 1))


@pytest.mark.parametrize("payload", [b"", bytes(MAX_PAYLOAD + 1)])
def test_encrypt_rejects_bad_payload_length(payload):
    with pytest.raises(ValueError, match="payload length"):
        encrypt_frame(payload, SESSION_KEY)


def test_encrypt_rejects_bad_key_length():
    with pytest.raises(ValueError, match="session key"):
        encrypt_frame(b"x", b"short")


def test_checksum():
    assert checksum(b"") == 0
    assert checksum(bytes([0x03, 0x01, 0x05])) == 0x07
    assert checksum(bytes([0xFF, 0xFF])) == 0
