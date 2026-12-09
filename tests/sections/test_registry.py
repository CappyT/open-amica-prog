"""Checks over every table of every section."""

import random

import pytest

from open_amica_prog.image.segments import EXTRA_SEGMENTS, IMAGE_SIZE, SECTIONS, section
from open_amica_prog.sections import TABLES
from open_amica_prog.sections.model import decode, encode

EXTRAS = {s.key: s for s in EXTRA_SEGMENTS}


def test_table_keys_are_unique():
    keys = [t.key for t in TABLES]
    assert len(keys) == len(set(keys))


def test_every_section_has_a_table():
    assert {s.key for s in SECTIONS} == {t.section for t in TABLES}


def test_every_located_param_sits_in_its_section_or_declared_extra_segment():
    for table in TABLES:
        sec = section(table.section)
        ranges = [(sec.address, sec.end)] + [
            (EXTRAS[k].address, EXTRAS[k].end) for k in sec.requires
        ]
        for p in table.params:
            for i in range(table.count):
                b = p.locate(i)
                assert any(lo <= b.address and b.address + b.size <= hi for lo, hi in ranges), (
                    table.key,
                    p.key,
                    i,
                    b,
                )


@pytest.mark.parametrize("seed", range(3))
def test_raw_random_image_reencodes_identically(seed):
    image = random.Random(seed).randbytes(IMAGE_SIZE)
    for table in TABLES:
        values = decode(table, image)
        changes = {(i, k): v for i, row in enumerate(values) for k, v in row.items()}
        assert encode(table, image, changes) == image, table.key
