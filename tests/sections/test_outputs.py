import pytest
from test_codes_support import (
    check_change,
    check_real_image,
    check_roundtrip,
    padded,
)

from open_amica_prog.image.segments import section
from open_amica_prog.sections.model import decode, encode, write_value
from open_amica_prog.sections.outputs import TABLES

TABLE = TABLES[0]

# Output 3: main record at 9096 + 3 * 5 = 9111 (event, argument, duration, type, flags),
# description at 9476 + 3 * 16 = 9524, extra events at 20164 + 1 + 3 * 6 = 20183.
MAIN = [
    ("event", 24, {9111: (0xFF, 24)}),
    ("areas", frozenset({1, 8}), {9112: (0xFF, 0x81)}),
    ("zone", 150, {9112: (0xFF, 150)}),
    ("follow_output", 70, {9112: (0xFF, 70)}),
    ("duration", 200, {9113: (0xFF, 200)}),
    ("command_type", 9, {9114: (0xFF, 9)}),
    ("load_type", 12, {9114: (0xFF, 12)}),
    ("rest_state", 1, {9115: (0x01, 0x01)}),
    ("output_mode", 1, {9115: (0x02, 0x02)}),
    ("clip_function", True, {9115: (0x04, 0x04)}),
    ("climate_output", True, {9115: (0x08, 0x08)}),
    ("zone_command", True, {9115: (0x10, 0x10)}),
    ("timed_by_zone", True, {9115: (0x20, 0x20)}),
    ("load_control", True, {9115: (0x40, 0x40)}),
    ("event_mode", 1, {9115: (0x80, 0x80)}),
    ("description", "Sirena esterna", padded(9524, "Sirena esterna", 16)),
]
EXTRA = [
    ("event_2", 22, {20183: (0xFF, 22)}),
    ("areas_2", frozenset({2, 3}), {20184: (0xFF, 0x06)}),
    ("zone_2", 100, {20184: (0xFF, 100)}),
    ("follow_output_2", 5, {20184: (0xFF, 5)}),
    ("event_3", 19, {20185: (0xFF, 19)}),
    ("areas_3", frozenset({4}), {20186: (0xFF, 0x08)}),
    ("zone_3", 199, {20186: (0xFF, 199)}),
    ("follow_output_3", 76, {20186: (0xFF, 76)}),
    ("event_4", 2, {20187: (0xFF, 2)}),
    ("areas_4", frozenset({1, 2, 3, 4, 5, 6, 7, 8}), {20188: (0xFF, 0xFF)}),
    ("zone_4", 1, {20188: (0xFF, 1)}),
    ("follow_output_4", 1, {20188: (0xFF, 1)}),
]


@pytest.mark.parametrize(("key", "value", "spec"), MAIN + EXTRA, ids=[c[0] for c in MAIN + EXTRA])
def test_a_change_touches_only_its_bytes(key, value, spec):
    check_change(TABLE, 3, key, value, spec)


def test_the_first_and_last_output_stay_inside_their_blocks():
    check_change(TABLE, 0, "event", 7, {9096: (0xFF, 7)})
    check_change(TABLE, 0, "description", "A", padded(9476, "A", 16))
    check_change(TABLE, 0, "event_2", 7, {20165: (0xFF, 7)})
    check_change(TABLE, 75, "load_control", True, {9096 + 375 + 4: (0x40, 0x40)})
    check_change(TABLE, 75, "description", "Z", padded(9476 + 1200, "Z", 16))
    check_change(TABLE, 75, "event_4", 7, {20164 + 1 + 450 + 4: (0xFF, 7)})
    check_change(TABLE, 75, "zone_4", 9, {20164 + 1 + 450 + 5: (0xFF, 9)})


def test_every_parameter_has_a_case():
    assert {c[0] for c in MAIN + EXTRA} == {p.key for p in TABLE.params}


def test_the_layout_adds_up_to_the_section():
    sec = section("outputs")
    assert (sec.address, sec.length, sec.end) == (9096, 1596, 10692)
    assert (TABLE.count, len(TABLE.params)) == (76, 28)
    assert sec.end == 9476 + 16 * 76
    assert 9096 + 5 * 76 == 9476
    assert 20164 + 1 + 6 * 76 <= 20164 + 841


def _image(**changes):
    return encode(TABLE, bytes(21711), {(0, k): v for k, v in changes.items()})


def _values(image):
    return decode(TABLE, image)[0]


def test_the_argument_byte_is_shared_by_areas_zone_and_followed_output():
    out = _image(areas=frozenset({1, 8}))
    assert out[9097] == 0x81
    assert _values(out)["zone"] == 0x81
    assert _values(out)["follow_output"] == 0x81


@pytest.mark.parametrize(
    ("event", "applies"),
    [
        (0, set()),
        (2, {"areas"}),
        (17, {"areas"}),
        (18, {"zone"}),
        (19, {"zone"}),
        (20, set()),
        (24, {"follow_output"}),
    ],
)
def test_the_event_selects_the_meaning_of_the_argument_byte(event, applies):
    values = _values(_image(event=event, zone=10))
    for key in ("areas", "zone", "follow_output"):
        assert TABLE.param(key).applies(values) is (key in applies), key


def test_a_command_output_reads_the_argument_as_zone_or_as_areas():
    plain = _values(_image(event=1, zone=9))
    assert TABLE.param("zone").applies(plain) is True
    assert TABLE.param("areas").applies(plain) is False
    timed = _values(_image(event=1, timed_by_zone=True, areas=frozenset({1})))
    assert TABLE.param("zone").applies(timed) is False
    assert TABLE.param("areas").applies(timed) is True


def test_the_command_flags_depend_on_each_other():
    def applies(key, **fields):
        return TABLE.param(key).applies(_values(_image(event=1, **fields)))

    assert applies("command_type") and not applies("load_type")
    assert applies("load_type", load_control=True)
    assert not applies("command_type", load_control=True)
    assert not applies("zone_command", climate_output=True)
    assert applies("timed_by_zone")
    assert not applies("timed_by_zone", zone_command=True)
    assert not applies("timed_by_zone", load_control=True)
    assert not applies("clip_function", load_control=True)
    assert not TABLE.param("command_type").applies(_values(_image(event=2)))


def test_the_duration_applies_to_a_pulse_or_a_timed_output():
    def applies(**fields):
        return TABLE.param("duration").applies(_values(_image(**fields)))

    assert not applies(event=2)
    assert applies(event=2, output_mode=1)
    assert applies(event=1, timed_by_zone=True)
    assert not applies(output_mode=1)


def test_the_event_mode_needs_more_than_one_event():
    param = TABLE.param("event_mode")
    assert not param.applies(_values(_image(event=2)))
    assert param.applies(_values(_image(event=2, event_3=7)))


def test_the_extra_events_do_not_offer_the_command_event():
    assert 1 in {c.raw for c in TABLE.param("event").choices}
    for slot in ("event_2", "event_3", "event_4"):
        assert 1 not in {c.raw for c in TABLE.param(slot).choices}
    assert max(c.raw for c in TABLE.param("event").choices) == 24


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("event", 25),
        ("event_2", 1),
        ("zone", 200),
        ("follow_output", 77),
        ("duration", 0),
        ("command_type", 12),
        ("load_type", 13),
        ("description", "x" * 17),
    ],
)
def test_values_outside_the_vendor_range_are_refused(key, value):
    with pytest.raises(ValueError):
        write_value(TABLE.param(key), bytearray(21711), 0, value)


def test_round_trip_on_synthetic_images():
    check_roundtrip(TABLES)


def test_round_trip_on_the_real_image():
    check_real_image(TABLES)


def test_output_zone_change_with_full_element_is_kept():
    image = bytearray(21711)
    image[9096] = 18  # output 1: event "zona"
    image[9097] = 5  # zone 5
    values = dict(decode(TABLE, bytes(image))[0])
    values["zone"] = 7
    out = encode(TABLE, bytes(image), {(0, k): v for k, v in values.items()})
    assert out[9097] == 7
