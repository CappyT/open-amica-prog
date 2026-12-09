from itertools import pairwise

import pytest

from open_amica_prog.image.segments import (
    BLOCK_SIZE,
    EXTRA_SEGMENTS,
    FULL,
    IMAGE_SIZE,
    SECTIONS,
    blocks_for,
    plan_ranges,
)


def test_twelve_sections_in_vendor_order():
    assert [s.label_en for s in SECTIONS][:3] == ["Zones", "Special alarms", "Communicator"]
    assert len(SECTIONS) == 12
    assert len({s.key for s in SECTIONS}) == 12


def test_sections_are_contiguous_and_do_not_overlap():
    for a, b in pairwise(SECTIONS):
        assert a.end == b.address


def test_all_segments_are_inside_the_image_and_disjoint():
    segs = sorted([*SECTIONS, *EXTRA_SEGMENTS], key=lambda s: s.address)
    for s in segs:
        assert s.length > 0
        assert s.address >= 0 and s.end <= IMAGE_SIZE
    for a, b in pairwise(segs):
        assert a.end <= b.address
    assert segs[-1].end == IMAGE_SIZE
    assert SECTIONS[-1].end == min(e.address for e in EXTRA_SEGMENTS if e.key == "clipsir")


def test_required_extras_exist():
    keys = {e.key for e in EXTRA_SEGMENTS}
    for s in SECTIONS:
        assert set(s.requires) <= keys


def test_full_read_block_count():
    assert FULL.length == IMAGE_SIZE
    assert blocks_for(IMAGE_SIZE) == 92
    assert blocks_for(BLOCK_SIZE) == 1
    assert blocks_for(BLOCK_SIZE + 1) == 2


def test_plan_all_sections_is_one_full_range():
    assert plan_ranges() == [FULL]
    assert plan_ranges([s.key for s in SECTIONS]) == [FULL]


def test_plan_selected_includes_required_extras_once():
    ranges = plan_ranges(["zones", "bus_modules"])
    keys = [r.key for r in ranges]
    assert keys.count("sensor_bus") == 1
    assert {"zones", "bus_modules", "header", "zone_aux", "radio_wt"} <= set(keys)
    assert [r.address for r in ranges] == sorted(r.address for r in ranges)


def test_plan_unknown_section():
    with pytest.raises(KeyError):
        plan_ranges(["nope"])
