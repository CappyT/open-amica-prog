import pytest
from test_zones_support import (
    assert_cases_cover,
    changed_bytes,
    check_roundtrip,
    check_values_read_back,
    panel_image,
    random_image,
)

from open_amica_prog.sections.zones_extra import (
    AND_GROUPS_TABLE,
    DELAYS_TABLE,
    SETTINGS_TABLE,
    TABLES,
)

# (table, element, key, value, fill, {offset: expected byte}), from the vendor layout.
CASES = [
    (DELAYS_TABLE, 1, "entry_delay", 240, 0x00, {2758: 0xF0}),
    (DELAYS_TABLE, 1, "exit_delay", 240, 0x00, {2762: 0xF0}),
    (DELAYS_TABLE, 3, "exit_delay", 1, 0xFF, {2764: 0x01}),
    (AND_GROUPS_TABLE, 3, "first_zone", 199, 0x00, {2606: 0xC7}),
    (AND_GROUPS_TABLE, 3, "first_zone", 0, 0xFF, {2606: 0x00, 2607: 0x00}),
    (AND_GROUPS_TABLE, 3, "second_zone", 200, 0x00, {2608: 0xC8}),
    (AND_GROUPS_TABLE, 3, "duration", 240, 0x00, {2610: 0xF0}),
    (AND_GROUPS_TABLE, 3, "directional", True, 0x00, {2751: 0x08}),
    (AND_GROUPS_TABLE, 9, "directional", True, 0x00, {2752: 0x02}),
    (AND_GROUPS_TABLE, 31, "directional", False, 0xFF, {2754: 0x7F}),
    (SETTINGS_TABLE, 0, "pulse_window", 240, 0x00, {2765: 0xF0}),
    (SETTINGS_TABLE, 0, "chime_buzzer_duration", 240, 0x00, {2766: 0xF0}),
    (SETTINGS_TABLE, 0, "chime_audio_repeats", 9, 0x00, {2767: 0x09}),
    (SETTINGS_TABLE, 0, "patrol_duration", 240, 0x00, {2768: 0xF0}),
]


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
def test_the_cases_cover_every_param(table):
    assert_cases_cover(table, [c[2:] for c in CASES if c[0] is table])


@pytest.mark.parametrize(("table", "index", "key", "value", "fill", "expected"), CASES)
def test_a_change_touches_only_its_bytes(table, index, key, value, fill, expected):
    assert changed_bytes(table, fill, index, key, value) == expected


def test_the_tables_fill_the_gap_before_the_areas():
    assert 2591 + 32 * 5 + 4 == 2755  # AND groups and their flag bytes, then the area flags
    assert 2757 + 2 * 4 == 2765  # delays, then the settings
    assert 2765 + 4 == 2769  # settings, then the zone labels


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
@pytest.mark.parametrize("seed", range(3))
def test_decode_then_encode_is_byte_identical_on_a_random_image(table, seed):
    assert check_roundtrip(table, random_image(seed)) > 0


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
def test_accepted_values_read_back(table):
    image = random_image(7)
    for index in (0, table.count - 1):
        check_values_read_back(table, image, index)


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
def test_roundtrip_on_the_real_image(table):
    check_roundtrip(table, panel_image())
