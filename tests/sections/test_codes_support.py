"""Helpers shared by the codec tests of special alarms, general functions, codes and outputs.

This module holds no tests. Each case lists, by hand from the vendor layout, the bytes that a
change may touch: {offset: (mask, bits)}. The bytes of the result at those offsets are
`(old & ~mask) | bits`. Every other byte stays as it is.
"""

import random
from collections.abc import Callable
from pathlib import Path

import pytest

from open_amica_prog.image.image import ProgrammingImage
from open_amica_prog.sections.model import Table, decode, encode

IMAGE_SIZE = 21711
REAL_IMAGE = Path(__file__).resolve().parents[2] / "local" / "panel.oapimg"


def span(address: int, data: bytes) -> dict[int, tuple[int, int]]:
    return {address + n: (0xFF, b) for n, b in enumerate(data)}


def padded(address: int, text: str, size: int) -> dict[int, tuple[int, int]]:
    return span(address, text.encode("latin-1").ljust(size, b"\xff"))


def base_images() -> list[bytes]:
    return [bytes(IMAGE_SIZE), b"\xff" * IMAGE_SIZE, random.Random(7).randbytes(IMAGE_SIZE)]


def check_change(
    table: Table,
    index: int,
    key: str,
    value,
    spec: dict[int, tuple[int, int]],
    prepare: Callable[[bytes], bytes] | None = None,
):
    for base in base_images():
        if prepare is not None:
            base = prepare(base)
        out = encode(table, base, {(index, key): value})
        for offset in range(IMAGE_SIZE):
            if offset in spec:
                mask, bits = spec[offset]
                assert out[offset] == (base[offset] & ~mask & 0xFF) | bits, offset
            else:
                assert out[offset] == base[offset], offset
        assert decode(table, out)[index][key] == value


def reencode(table: Table, image: bytes) -> bytes:
    changes = {
        (i, k): v for i, values in enumerate(decode(table, image)) for k, v in values.items()
    }
    return encode(table, image, changes)


def check_roundtrip(tables: tuple[Table, ...], seeds=range(5)):
    for seed in seeds:
        image = random.Random(seed).randbytes(IMAGE_SIZE)
        for table in tables:
            assert reencode(table, image) == image, (table.key, seed)


def check_real_image(tables: tuple[Table, ...]):
    if not REAL_IMAGE.exists():
        pytest.skip("local/panel.oapimg is not present")
    image = ProgrammingImage.load(REAL_IMAGE).data
    for table in tables:
        assert reencode(table, image) == image, table.key
