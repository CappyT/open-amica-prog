import random

import pytest

from open_amica_prog.sections.model import (
    Bits,
    Choice,
    Kind,
    Param,
    Table,
    decode,
    encode,
)

BASE = 100
DIM = 6
LABELS = 200
LABEL_LEN = 6


def _param(key, kind, locate, **extra):
    return Param(key, key, key, key, kind, locate, **extra)


TABLE = Table(
    key="things",
    section="zones",
    label_it="Cose",
    plain_it="Cose",
    label_en="Things",
    count=3,
    params=(
        _param(
            "mode",
            Kind.ENUM,
            lambda i: Bits(BASE + DIM * i, width=4),
            choices=(Choice(0, "a", "a", "a"), Choice(3, "b", "b", "b")),
        ),
        _param("level", Kind.INT, lambda i: Bits(BASE + DIM * i, shift=4), maximum=9),
        _param("alarm", Kind.BOOL, lambda i: Bits(BASE + DIM * i + 1, shift=3, width=1)),
        _param("areas", Kind.BITSET, lambda i: Bits(BASE + DIM * i + 2)),
        _param("number", Kind.INT, lambda i: Bits(BASE + DIM * i + 4, size=2)),
        _param("name", Kind.TEXT, lambda i: Bits(LABELS + LABEL_LEN * i, size=LABEL_LEN)),
    ),
)


def _image(seed: int = 1) -> bytes:
    return random.Random(seed).randbytes(512)


def test_bits_read_little_endian_with_shift_and_width():
    image = bytes([0b1011_0110, 0x34, 0x12])
    assert Bits(0, width=4).read(image) == 0b0110
    assert Bits(0, shift=4).read(image) == 0b1011
    assert Bits(1, size=2).read(image) == 0x1234


def test_bits_write_keeps_the_other_bits():
    buf = bytearray([0xFF, 0xFF])
    Bits(0, size=2, shift=3, width=5).write(buf, 0)
    assert buf == bytearray([0b0000_0111, 0xFF])


def test_bits_write_refuses_a_value_that_does_not_fit():
    with pytest.raises(ValueError):
        Bits(0, width=3).write(bytearray(1), 8)


def test_decode_then_encode_without_changes_is_identical():
    image = _image()
    assert encode(TABLE, image, {}) == image


def test_reencoding_every_decoded_value_is_identical():
    image = bytearray(_image(2))
    for index in range(TABLE.count):
        image[BASE + DIM * index] = 0x30  # mode 0, level 3: inside the declared range
        image[LABELS + LABEL_LEN * index : LABELS + LABEL_LEN * (index + 1)] = b"ab\xff\xff\xff\xff"
    image = bytes(image)
    elements = decode(TABLE, image)
    changes = {(i, k): v for i, values in enumerate(elements) for k, v in values.items()}
    assert encode(TABLE, image, changes) == image


@pytest.mark.parametrize(
    ("key", "value", "changed"),
    [
        ("mode", 3, {BASE + DIM}),
        ("level", 9, {BASE + DIM}),
        ("alarm", True, {BASE + DIM + 1}),
        ("areas", frozenset({1, 8}), {BASE + DIM + 2}),
        ("number", 0x0102, {BASE + DIM + 4, BASE + DIM + 5}),
        ("name", "Porta", set(range(LABELS + LABEL_LEN, LABELS + 2 * LABEL_LEN))),
    ],
)
def test_a_change_touches_only_its_bytes(key, value, changed):
    image = bytes(512)
    out = encode(TABLE, image, {(1, key): value})
    assert {i for i in range(len(image)) if image[i] != out[i]} <= changed
    assert decode(TABLE, out)[1][key] == value


def test_text_stops_at_fill_or_zero_and_pads_with_fill():
    image = bytearray(512)
    image[LABELS : LABELS + LABEL_LEN] = b"ab\x00cd\xff"
    assert decode(TABLE, bytes(image))[0]["name"] == "ab"
    out = encode(TABLE, bytes(image), {(0, "name"): "xyz"})
    assert out[LABELS : LABELS + LABEL_LEN] == b"xyz\xff\xff\xff"


@pytest.mark.parametrize(
    ("key", "value"),
    [("name", "too long"), ("name", "€"), ("level", 10), ("mode", 2), ("areas", {9})],
)
def test_invalid_values_are_refused(key, value):
    with pytest.raises(ValueError):
        encode(TABLE, bytes(512), {(0, key): value})


def test_unknown_element_or_param_is_refused():
    with pytest.raises(IndexError):
        encode(TABLE, bytes(512), {(3, "mode"): 0})
    with pytest.raises(KeyError):
        encode(TABLE, bytes(512), {(0, "nope"): 0})


def test_unknown_enum_raw_value_still_decodes():
    image = bytearray(512)
    image[BASE] = 0x07
    assert decode(TABLE, bytes(image))[0]["mode"] == 7


def test_reencoding_unchanged_values_keeps_irregular_bytes():
    image = bytearray(512)
    image[BASE] = 0x07 | 0xF0  # mode 7 is not a choice, level 15 is above its maximum
    image[LABELS : LABELS + LABEL_LEN] = b"ab\x00\x00\x00\x00"  # padded with 0x00, not 0xFF
    image = bytes(image)
    values = decode(TABLE, image)[0]
    changes = {(0, k): v for k, v in values.items()}
    assert encode(TABLE, image, changes) == image


ALIASED = Table(
    key="aliased",
    section="zones",
    label_it="Alias",
    plain_it="Alias",
    label_en="Alias",
    count=1,
    params=(
        _param("low", Kind.INT, lambda i: Bits(BASE, width=4)),
        _param("whole", Kind.INT, lambda i: Bits(BASE)),
    ),
)


def test_stale_alias_of_a_changed_key_does_not_write_back():
    image = bytes(512)
    values = decode(ALIASED, image)[0]
    out = encode(ALIASED, image, {(0, "low"): 5, (0, "whole"): values["whole"]})
    assert out[BASE] == 5


def test_conflicting_changes_to_shared_bits_are_refused():
    with pytest.raises(ValueError, match="overlaps"):
        encode(ALIASED, bytes(512), {(0, "low"): 5, (0, "whole"): 0x30})
