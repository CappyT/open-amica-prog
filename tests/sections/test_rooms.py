import pytest
from test_communicator_support import (
    Case,
    assert_applies_does_not_raise,
    assert_case,
    assert_every_param_has_a_case,
    assert_local_image_roundtrip,
    assert_metadata,
    assert_raw_bytes_roundtrip,
    assert_reencode_is_identical,
    case,
    case_id,
    cases_for,
    text_bytes,
)

from open_amica_prog.sections.model import decode, encode
from open_amica_prog.sections.rooms import ROOMS_TABLE, TABLES

# Hand-written layout. Section at 17551, 96 bytes per room. Room 3 starts at 17551 + 288 = 17839.
# Offsets inside a room: icon 0, map 1, thermostat 2, climate manager 3, heating output 4,
# cooling output 5, remote command 6, external flag 7, zones 8..49, areas 50..53, commands 54..71,
# radio commands 72..79, description 80..95.
R = 17839

CASES: dict[str, list[Case]] = {
    "rooms": [
        case(3, "programmed", True, {R: 1}),
        case(3, "programmed", True, {R: 1}, base={R: 0xFF}),
        case(3, "programmed", False, {R: 0}, base={R: 5}),
        case(3, "icon", 7, {R: 7}),
        case(3, "description", "Salotto", text_bytes(R + 80, "Salotto", 16)),
        case(3, "map", 2, {R + 1: 2}),
        case(3, "thermostat", 4, {R + 2: 4}),
        case(3, "climate_manager", 3, {R + 3: 3}),
        case(3, "heating_output", 21, {R + 4: 21}),
        case(3, "cooling_output", 22, {R + 5: 22}),
        case(3, "remote_climate_command", 23, {R + 6: 23}),
        case(3, "external_climate", True, {R + 7: 1}),
        case(3, "external_climate", False, {R + 7: 0xFE}, base={R + 7: 0xFF}),
        case(3, "zones", {1, 9, 334}, {R + 8: 1, R + 9: 1, R + 49: 0x20}),
        case(3, "areas", {1, 32}, {R + 50: 1, R + 53: 0x80}),
        case(3, "commands", {1, 76}, {R + 54: 1, R + 63: 8}),
        case(3, "rf_commands", {64}, {R + 79: 0x80}),
    ]
}
BY_KEY = {t.key: t for t in TABLES}


@pytest.mark.parametrize("item", cases_for(CASES), ids=case_id)
def test_a_change_touches_only_the_expected_bytes(item):
    table_key, c = item
    assert_case(BY_KEY[table_key], c)


def test_every_parameter_has_a_byte_test():
    assert_every_param_has_a_case(TABLES, CASES)


def test_table_shapes():
    assert [(t.key, t.count, len(t.params)) for t in TABLES] == [("rooms", 8, 14)]
    assert_metadata(TABLES)


def test_the_icon_byte_also_says_whether_the_room_is_programmed():
    image = bytearray(21711)
    for raw, programmed in ((0x00, False), (0xFF, False), (0x01, True), (0x20, True)):
        image[R] = raw
        row = decode(ROOMS_TABLE, bytes(image))[3]
        assert row["programmed"] is programmed and row["icon"] == raw
        assert ROOMS_TABLE.param("zones").applies(row) is programmed


def test_a_programmed_room_keeps_its_icon_when_set_again():
    image = bytearray(21711)
    image[R] = 9
    assert encode(ROOMS_TABLE, bytes(image), {(3, "programmed"): True}) == bytes(image)


def test_other_rooms_are_not_touched():
    image = encode(ROOMS_TABLE, bytes(21711), {(3, "zones"): {1}, (4, "areas"): {2}})
    assert image[R + 8] == 1 and image[R + 96 + 50] == 2
    assert sum(1 for b in image if b) == 2


def test_out_of_range_values_are_refused():
    image = b"\x01" * 21711
    for key, value in (("thermostat", 256), ("icon", -1), ("zones", {337}), ("areas", {33})):
        with pytest.raises(ValueError):
            encode(ROOMS_TABLE, image, {(0, key): value})
    with pytest.raises(ValueError):
        encode(ROOMS_TABLE, image, {(0, "description"): "x" * 17})


def test_reencoding_every_decoded_value_is_identical():
    assert_reencode_is_identical(TABLES)


def test_reencoding_random_bytes_is_identical():
    assert_raw_bytes_roundtrip(TABLES)


def test_applies_return_booleans():
    assert_applies_does_not_raise(TABLES)


def test_real_image_roundtrip():
    assert_local_image_roundtrip(TABLES)


def test_room_programmed_with_full_element_is_kept():
    """A form submit sends every decoded value of the element, with some edited."""
    image = bytes(21711)  # room 1 not programmed: icon byte 0
    values = dict(decode(ROOMS_TABLE, image)[0], programmed=True)
    out = encode(ROOMS_TABLE, image, {(0, k): v for k, v in values.items()})
    assert out[17551] not in (0x00, 0xFF)
