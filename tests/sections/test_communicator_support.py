"""Helpers shared by the section table tests, and tests of the shared codecs.

The expected bytes in the table tests are written by hand from the vendor layout. These helpers
only apply a change, compare the changed offsets and run the generic round trip checks.
"""

import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from open_amica_prog.image.image import ProgrammingImage
from open_amica_prog.sections.communicator_codecs import (
    enabled_param,
    hex_param,
    number_codec,
    sentinel_param,
)
from open_amica_prog.sections.model import Bits, Kind, Param, Table, decode, encode

IMAGE_SIZE = 21711
LOCAL_IMAGE = Path(__file__).resolve().parents[2] / "local" / "panel.oapimg"
DERIVED = frozenset({"model"})


@dataclass(frozen=True)
class Case:
    """Change `key` of element `index` to `value` on an image of zeros plus `base`.

    `expected` maps each offset that changes to its new byte.
    """

    index: int
    key: str
    value: Any
    expected: dict[int, int]
    base: dict[int, int] = field(default_factory=dict)


def case(index: int, key: str, value: Any, expected: dict[int, int], base=None) -> Case:
    return Case(index, key, value, expected, base or {})


def text_bytes(address: int, text: str, size: int, fill: int = 0xFF) -> dict[int, int]:
    """Bytes of a text field of `size` bytes: the characters, then the fill."""
    data = text.encode("latin-1").ljust(size, bytes([fill]))
    return {address + n: b for n, b in enumerate(data)}


def case_id(item: tuple[str, Case]) -> str:
    table_key, c = item
    return f"{table_key}-{c.index}-{c.key}-{c.value!r}"


def cases_for(cases_by_table: dict[str, list[Case]]) -> list[tuple[str, Case]]:
    return [(key, c) for key, cases in cases_by_table.items() for c in cases]


def assert_case(table: Table, c: Case) -> None:
    before = bytearray(IMAGE_SIZE)
    for offset, byte in c.base.items():
        before[offset] = byte
    after = encode(table, bytes(before), {(c.index, c.key): c.value})
    changed = {n: after[n] for n in range(IMAGE_SIZE) if after[n] != before[n]}
    assert changed == c.expected
    got = decode(table, after)[c.index][c.key]
    assert got == (frozenset(c.value) if table.param(c.key).kind is Kind.BITSET else c.value)


def assert_every_param_has_a_case(tables: tuple[Table, ...], cases: dict[str, list[Case]]) -> None:
    """Each parameter has a byte test. A derived parameter has none: it is not written."""
    by_key = {t.key: t for t in tables}
    assert set(cases) <= set(by_key)
    for table in tables:
        tested = {c.key for c in cases.get(table.key, [])} | DERIVED.intersection(
            p.key for p in table.params
        )
        assert tested == {p.key for p in table.params}, table.key


def random_value(p: Param, rng: random.Random) -> Any:
    bits = p.locate(0)
    width = bits.mask.bit_length()
    if p.key == "serial_code":
        first = bytes([rng.randint(1, 254)])
        return rng.choice(["", (first + rng.randbytes(3)).hex().upper()])
    if p.key == "peripheral_code":
        return rng.randbytes(3).hex().upper()
    if p.kind is Kind.BOOL:
        return rng.random() < 0.5
    if p.kind is Kind.ENUM:
        return rng.choice(p.choices).raw
    if p.kind is Kind.BITSET:
        return frozenset(n for n in range(1, width + 1) if rng.random() < 0.5)
    if p.kind is Kind.INT:
        low = 0 if p.minimum is None else p.minimum
        return rng.randint(low, bits.mask if p.maximum is None else p.maximum)
    if p.kind is Kind.DIGITS:
        return rng.choice(["", "+"]) + "".join(
            rng.choice("0123456789*#") for _ in range(rng.randint(0, bits.size - 1))
        )
    return "".join(rng.choice("ABC abc 0123") for _ in range(rng.randint(0, bits.size)))


def synthetic_image(tables: tuple[Table, ...], seed: int) -> bytes:
    """Random bytes, with a random valid value written into every parameter of every element.

    One change per encode call: params that share bits would overlap inside a single call.
    """
    rng = random.Random(seed)
    image = rng.randbytes(IMAGE_SIZE)
    for table in tables:
        for index in range(table.count):
            for p in table.params:
                if p.key not in DERIVED:
                    image = encode(table, image, {(index, p.key): random_value(p, rng)})
    return image


def assert_reencode_is_identical(tables: tuple[Table, ...], seeds=range(8)) -> None:
    for seed in seeds:
        image = synthetic_image(tables, seed)
        for table in tables:
            values = decode(table, image)
            changes = {(i, k): v for i, row in enumerate(values) for k, v in row.items()}
            assert encode(table, image, changes) == image, (table.key, seed)


def assert_raw_bytes_roundtrip(tables: tuple[Table, ...], seeds=range(4)) -> None:
    """On fully random bytes, re-encoding any decoded value leaves every byte as it was."""
    for seed in seeds:
        image = random.Random(1000 + seed).randbytes(IMAGE_SIZE)
        for table in tables:
            for index, row in enumerate(decode(table, image)):
                for p in table.params:
                    assert encode(table, image, {(index, p.key): row[p.key]}) == image, (
                        table.key,
                        index,
                        p.key,
                    )


def assert_local_image_roundtrip(tables: tuple[Table, ...]) -> None:
    if not LOCAL_IMAGE.exists():
        pytest.skip("local/panel.oapimg is not present")
    data = ProgrammingImage.load(LOCAL_IMAGE).data
    for table in tables:
        values = decode(table, data)
        changes = {(i, k): v for i, row in enumerate(values) for k, v in row.items()}
        assert encode(table, data, changes) == data, table.key


def assert_applies_does_not_raise(tables: tuple[Table, ...]) -> None:
    image = synthetic_image(tables, 99)
    for table in tables:
        for row in decode(table, image):
            for p in table.params:
                if p.applies is not None:
                    assert isinstance(p.applies(row), bool)


def assert_metadata(tables: tuple[Table, ...]) -> None:
    seen: set[str] = set()
    for table in tables:
        assert table.key not in seen and table.key.isidentifier() and table.key.islower()
        seen.add(table.key)
        assert table.label_it and table.plain_it and table.label_en and table.count > 0
        assert len({p.key for p in table.params}) == len(table.params)
        for p in table.params:
            assert p.key.isidentifier() and p.key == p.key.lower(), p.key
            assert p.label_it and p.plain_it and p.label_en, p.key
            assert p.kind is not Kind.ENUM or p.choices, p.key
            for c in p.choices:
                assert c.label_it and c.plain_it and c.label_en, p.key
            if p.kind is Kind.DIGITS:
                assert p.sensitive and p.read and p.write, p.key


def assert_numbers_are_sensitive_and_removal_is_visible(
    tables: tuple[Table, ...], number_keys: set[tuple[str, str]]
) -> None:
    found = {(t.key, p.key) for t in tables for p in t.params if p.kind is Kind.DIGITS}
    assert found == number_keys
    blank = b"\xff" * IMAGE_SIZE
    for table_key, key in number_keys:
        table = next(t for t in tables if t.key == table_key)
        assert all(row[key] == "" for row in decode(table, blank))
        image = encode(table, blank, {(0, key): "+3901"})
        assert decode(table, image)[0][key] == "+3901"
        assert decode(table, encode(table, image, {(0, key): ""}))[0][key] == ""


def test_number_codec_fills_with_ff_and_stops_at_the_first_ff():
    read, write = number_codec(lambda _i: Bits(2, size=6))
    buf = bytearray(10)
    write(buf, 0, "+39*1#")
    assert bytes(buf) == b"\x00\x00+39*1#\x00\x00"
    write(buf, 0, "12")
    assert bytes(buf) == b"\x00\x0012\xff\xff\xff\xff\x00\x00"
    assert read(bytes(buf), 0) == "12"
    assert read(b"\x00\x00" + b"\xff" * 6 + b"\x00\x00", 0) == ""
    assert read(b"\x00\x00" + b"12\xffZZ\xff" + b"\x00\x00", 0) == "12"


def test_number_codec_refuses_a_bad_number():
    read, write = number_codec(lambda _i: Bits(0, size=4))
    buf = bytearray(b"12\xffZ")
    for bad in ("12345", "1 2", "12a", "1+2"):
        with pytest.raises(ValueError):
            write(buf, 0, bad)
    write(buf, 0, "+P#E")
    assert read(bytes(buf), 0) == "+P#E"


def test_hex_param_reads_upper_case_digits_and_blank_when_unset():
    p = hex_param("c", "c", "c", "c", lambda _i: Bits(1, size=2), blank_when_unset=True)
    assert p.read(b"\x00\xab\x01\x00", 0) == "AB01"
    assert p.read(b"\x00\xff\x01\x00", 0) == ""
    assert p.read(b"\x00\x00\x01\x00", 0) == ""
    buf = bytearray(4)
    p.write(buf, 0, "0F10")
    assert bytes(buf) == b"\x00\x0f\x10\x00"
    p.write(buf, 0, "")
    assert bytes(buf) == b"\x00\xff\xff\x00"
    with pytest.raises(ValueError):
        p.write(buf, 0, "0F1")
    with pytest.raises(ValueError):
        p.write(buf, 0, "0g10")


def test_hex_param_without_blank_refuses_the_empty_string():
    p = hex_param("c", "c", "c", "c", lambda _i: Bits(0, size=1), blank_when_unset=False)
    assert p.read(b"\x00", 0) == "00"
    with pytest.raises(ValueError):
        p.write(bytearray(1), 0, "")


def test_sentinel_param_accepts_the_range_and_ff_only():
    p = sentinel_param("h", "h", "h", "h", lambda _i: Bits(0), 0, 23)
    buf = bytearray(1)
    p.write(buf, 0, 23)
    p.write(buf, 0, 255)
    assert buf[0] == 255
    for bad in (24, 254, -1):
        with pytest.raises(ValueError):
            p.write(buf, 0, bad)


def test_enabled_param_sets_defaults_and_clears_every_byte():
    first, second = (lambda _i: Bits(0)), (lambda _i: Bits(1))
    p = enabled_param(
        "e",
        "e",
        "e",
        "e",
        ((first, 5), (second, 6)),
        also_set=lambda _i: ((2, 9),),
        also_clear=lambda _i: ((2, 0xFF),),
    )
    buf = bytearray(b"\xff\x07\x00")
    assert p.read(bytes(buf), 0) is False
    p.write(buf, 0, True)
    assert bytes(buf) == b"\x05\x07\x09"
    p.write(buf, 0, False)
    assert bytes(buf) == b"\xff\xff\xff"
    p.write(buf, 0, False)
    assert bytes(buf) == b"\xff\xff\xff"
