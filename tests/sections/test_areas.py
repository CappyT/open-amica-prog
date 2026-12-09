import pytest
from test_zones_support import (
    assert_cases_cover,
    changed_bytes,
    check_roundtrip,
    check_values_read_back,
    panel_image,
    random_image,
)

from open_amica_prog.image.segments import EXTRA_SEGMENTS, section
from open_amica_prog.sections.areas import AREAS_TABLE

TABLE = AREAS_TABLE

# (key, element, value, fill, {offset: expected byte}), from the vendor layout.
CASES = [
    ("quick_arming", 3, True, 0x00, {2755: 0x08}),
    ("quick_arming", 7, False, 0xFF, {2755: 0x7F}),
    ("sms_on_arm", 3, True, 0x00, {2756: 0x08}),
    ("sms_on_arm", 0, False, 0xFF, {2756: 0xFE}),
    ("sms_quick_arming", 3, True, 0x00, {18401: 0x08}),
    ("sms_quick_arming", 7, True, 0x00, {18401: 0x80}),
]


def test_the_cases_cover_every_stored_param():
    assert_cases_cover(TABLE, CASES, extra={"name"})


@pytest.mark.parametrize(("key", "index", "value", "fill", "expected"), CASES)
def test_a_change_touches_only_its_bytes(key, index, value, fill, expected):
    assert changed_bytes(TABLE, fill, index, key, value) == expected


def test_the_name_is_16_bytes_padded_with_ff():
    got = changed_bytes(TABLE, 0x00, 3, "name", "Garage")
    assert got == {6001 + n: b for n, b in enumerate(b"Garage" + b"\xff" * 10)}


def test_layout_matches_the_section_and_the_extra_segments():
    assert section("zones").end == 5953 + 8 * 16
    zone_ex = {s.key: s for s in EXTRA_SEGMENTS}["zone_ex"]
    assert (zone_ex.address, zone_ex.length) == (18401, 1)


@pytest.mark.parametrize("seed", range(3))
def test_decode_then_encode_is_byte_identical_on_a_random_image(seed):
    assert check_roundtrip(TABLE, random_image(seed)) > 10


def test_accepted_values_read_back():
    image = random_image(5)
    for index in range(TABLE.count):
        check_values_read_back(TABLE, image, index)


def test_roundtrip_on_the_real_image():
    check_roundtrip(TABLE, panel_image())
