"""Helpers for the tests of the bus device, key and radio tables.

The key code and the remote code are hexadecimal strings that the shared random value helper does
not know, so these helpers draw their own values and reuse the shared checks.
"""

import random
from typing import Any

from test_communicator_support import DERIVED, IMAGE_SIZE, random_value

from open_amica_prog.sections.model import Kind, Param, Table, decode, encode

READ_ONLY = frozenset({"out1_load_control", "out2_load_control"})


def value_for(p: Param, rng: random.Random) -> Any:
    if p.kind is Kind.DIGITS and p.key == "code":
        size = p.locate(0).size
        first = bytes([rng.randint(0, 254)])
        return rng.choice(["", (first + rng.randbytes(size - 1)).hex().upper()])
    if p.key == "load":
        return rng.choice([0, rng.randint(1, 64), rng.randint(101, 176)])
    return random_value(p, rng)


def synthetic_image(tables: tuple[Table, ...], seed: int) -> bytes:
    """Random bytes, with a random valid value written into every parameter of every element."""
    rng = random.Random(seed)
    image = rng.randbytes(IMAGE_SIZE)
    for table in tables:
        for index in range(table.count):
            for p in table.params:
                if p.key not in DERIVED | READ_ONLY:
                    image = encode(table, image, {(index, p.key): value_for(p, rng)})
    return image


def assert_applies_return_booleans(tables: tuple[Table, ...]) -> None:
    image = synthetic_image(tables, 99)
    for table in tables:
        for row in decode(table, image):
            for p in table.params:
                if p.applies is not None:
                    assert isinstance(p.applies(row), bool), (table.key, p.key)
