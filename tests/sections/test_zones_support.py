"""Helpers shared by the zones, areas and scenarios tests. Holds no tests."""

import random
from pathlib import Path

import pytest

from open_amica_prog.sections.model import (
    Kind,
    Param,
    Table,
    decode,
    encode,
    read_value,
)

IMAGE_SIZE = 21711
PANEL = Path(__file__).resolve().parents[2] / "local" / "panel.oapimg"


def random_image(seed: int) -> bytes:
    return random.Random(seed).randbytes(IMAGE_SIZE)


def panel_image() -> bytes:
    if not PANEL.exists():
        pytest.skip(f"{PANEL} is missing")
    from open_amica_prog.image import ProgrammingImage

    return ProgrammingImage.load(PANEL).data


def check_roundtrip(table: Table, image: bytes) -> int:
    """Re-encode each decoded value alone, then all together: the image must not change.

    Returns the number of values re-encoded.
    """
    changes = {}
    for index, values in enumerate(decode(table, image)):
        for param in table.params:
            change = {(index, param.key): values[param.key]}
            assert encode(table, image, change) == image, (table.key, index, param.key)
            changes.update(change)
    assert encode(table, image, changes) == image
    return len(changes)


def sample_values(param: Param) -> list:
    if param.kind is Kind.BOOL:
        return [False, True]
    if param.kind is Kind.INT:
        return [param.minimum, param.maximum]
    if param.kind is Kind.ENUM:
        return [c.raw for c in param.choices]
    if param.kind is Kind.BITSET:
        return [frozenset(), frozenset({1}), frozenset({1, 3, 8})]
    return ["", "Ab c", "0123456789abcdef"]


def check_values_read_back(table: Table, image: bytes, index: int, skip=frozenset()) -> None:
    """Every sample value that the model accepts reads back as written, on any random image."""
    for param in table.params:
        if param.key in skip:
            continue
        for value in sample_values(param):
            out = encode(table, image, {(index, param.key): value})
            assert read_value(param, out, index) == value, (table.key, param.key, value)


def changed_bytes(table: Table, fill: int, index: int, key: str, value) -> dict[int, int]:
    """Encode one change into an image filled with `fill`. Returns {offset: new byte}."""
    image = bytes([fill]) * IMAGE_SIZE
    out = encode(table, image, {(index, key): value})
    return {i: b for i, b in enumerate(out) if b != fill}


def assert_cases_cover(table: Table, cases, extra=frozenset()) -> None:
    assert {case[0] for case in cases} | set(extra) == {p.key for p in table.params}
