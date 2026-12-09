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
from open_amica_prog.sections.time_programs import TABLES, TIME_PROGRAMS

# Hand-written layout. Section at 15039. Program slots of 53 bytes from 15039 + 8 = 15047, the
# slot of program 3 starts at 15047 + 3 * 53 = 15206. Window 1 starts 1 byte into the slot, window 2
# 25 bytes later. Holiday dates are 4 bytes each from 15047 + 16 * 53 = 15895, program descriptions
# from 15895 + 64 = 15959, holiday descriptions from 15959 + 256 = 16215.
T = 15039
P3 = 15206
W1 = P3 + 1
W2 = P3 + 26
DESC3 = 15959 + 3 * 16
H5 = 15895 + 5 * 4
HDESC5 = 16215 + 5 * 16

# Per window: (key suffix, value, {offset inside the window: new byte}, base inside the window).
WINDOW_CASES = [
    ("start_enabled", True, {0: 0, 1: 0}, {0: 0xFF, 1: 0xFF}),
    ("start_enabled", False, {0: 0xFF, 1: 0xFF}, {}),
    ("start_hour", 7, {0: 7}, {}),
    ("start_minute", 30, {1: 30}, {}),
    ("end_enabled", True, {2: 0, 3: 0}, {2: 0xFF, 3: 0xFF}),
    ("end_hour", 22, {2: 22}, {}),
    ("end_minute", 59, {3: 59}, {}),
    ("activity", 1, {4: 1}, {}),
    ("activity", 6, {4: 6}, {}),
    ("areas", {1, 3}, {5: 0b101}, {}),
    ("forced", True, {6: 1}, {}),
    ("notice_beep", True, {6: 2}, {}),
    ("send_sms", True, {6: 4}, {}),
    ("notice_minutes", 20, {7: 20}, {}),
    ("overtime_hours", 2, {8: 2}, {}),
    ("command", 12, {5: 12}, {}),
    ("command", 12, {5: 12, 6: 0, 7: 0}, {6: 3, 7: 2}),
    ("command", 76, {5: 76}, {}),
    ("command", 77, {6: 1, 7: 1}, {}),
    ("command", 80, {6: 2, 7: 2}, {}),
    ("command", 140, {6: 32, 7: 2}, {}),
    ("scenario", 7, {5: 7}, {}),
    ("codes", {1, 9, 48}, {5: 1, 6: 1, 10: 0x80}, {}),
    ("keys", {2, 48}, {5: 2, 10: 0x80}, {}),
    ("remotes", {1, 32}, {5: 1, 8: 0x80}, {}),
    ("start_zone", 199, {21: 199}, {}),
    ("end_zone", 100, {23: 100}, {}),
]


def _window_cases(origin: int, number: int) -> list[Case]:
    return [
        case(
            3,
            f"window_{number}_{suffix}",
            value,
            {origin + off: byte for off, byte in expected.items()},
            {origin + off: byte for off, byte in base.items()},
        )
        for suffix, value, expected, base in WINDOW_CASES
    ]


CASES: dict[str, list[Case]] = {
    "time_settings": [
        case(0, "summer_time", True, {T: 1}),
        case(0, "winter_time", True, {T + 4: 1}),
        case(0, "summer_time", False, {T: 0}, base={T: 1}),
    ],
    "time_programs": [
        case(3, "description", "Giorno", text_bytes(DESC3, "Giorno", 16)),
        case(3, "enabled", True, {P3: 0x80}),
        case(3, "enabled", False, {P3: 0x07}, base={P3: 0x87}),
        case(3, "weekdays", {1, 7}, {P3: 0x41}),
        case(3, "weekdays", {2, 3}, {P3: 0x86}, base={P3: 0x80}),
        case(3, "holidays", {1, 16}, {P3 + 51: 0x01, P3 + 52: 0x80}),
        *_window_cases(W1, 1),
        *_window_cases(W2, 2),
    ],
    "holidays": [
        case(5, "description", "Natale", text_bytes(HDESC5, "Natale", 16)),
        case(5, "start_enabled", True, {H5: 1, H5 + 1: 1}, base={H5: 0xFF, H5 + 1: 0xFF}),
        case(5, "start_enabled", False, {H5: 0xFF, H5 + 1: 0xFF}),
        case(5, "start_day", 25, {H5: 25}),
        case(5, "start_month", 12, {H5 + 1: 12}),
        case(5, "end_enabled", True, {H5 + 2: 1, H5 + 3: 1}, base={H5 + 2: 0xFF, H5 + 3: 0xFF}),
        case(5, "end_day", 26, {H5 + 2: 26}),
        case(5, "end_month", 12, {H5 + 3: 12}),
    ],
}
BY_KEY = {t.key: t for t in TABLES}


@pytest.mark.parametrize("item", cases_for(CASES), ids=case_id)
def test_a_change_touches_only_the_expected_bytes(item):
    table_key, c = item
    assert_case(BY_KEY[table_key], c)


def test_every_parameter_has_a_byte_test():
    assert_every_param_has_a_case(TABLES, CASES)


def test_table_shapes():
    assert [(t.key, t.count, len(t.params)) for t in TABLES] == [
        ("time_settings", 1, 2),
        ("time_programs", 8, 44),
        ("holidays", 16, 7),
    ]
    assert_metadata(TABLES)


def test_the_activity_decides_which_parameters_use_the_shared_bytes():
    image = bytearray(21711)
    image[W1 + 4] = 1
    applies = {p.key: p.applies for p in TIME_PROGRAMS.params if p.applies}
    row = decode(TIME_PROGRAMS, bytes(image))[3]
    assert applies["window_1_areas"](row) and not applies["window_1_scenario"](row)
    assert not applies["window_1_command"](row) and not applies["window_1_codes"](row)
    for activity, key in (
        (2, "command"),
        (3, "codes"),
        (4, "keys"),
        (5, "remotes"),
        (6, "scenario"),
    ):
        image[W1 + 4] = activity
        row = decode(TIME_PROGRAMS, bytes(image))[3]
        on = [
            k
            for k in ("areas", "command", "codes", "keys", "remotes", "scenario")
            if applies[f"window_1_{k}"](row)
        ]
        assert on == [key]


def test_the_same_bytes_read_as_areas_codes_keys_and_remotes():
    image = bytearray(21711)
    image[W1 + 5 : W1 + 11] = bytes([0x03, 0, 0, 0, 0, 0x80])
    row = decode(TIME_PROGRAMS, bytes(image))[3]
    assert row["window_1_areas"] == {1, 2}
    assert row["window_1_codes"] == row["window_1_keys"] == {1, 2, 48}
    assert row["window_1_remotes"] == {1, 2}
    assert row["window_1_scenario"] == 3


def test_a_radio_command_is_decoded_from_the_actuator_and_the_output_number():
    image = bytearray(21711)
    image[W2 + 6], image[W2 + 7] = 2, 2
    assert decode(TIME_PROGRAMS, bytes(image))[3]["window_2_command"] == 80
    image[W2 + 6], image[W2 + 7] = 2, 7
    assert decode(TIME_PROGRAMS, bytes(image))[3]["window_2_command"] == 79
    image[W2 + 5] = 5
    assert decode(TIME_PROGRAMS, bytes(image))[3]["window_2_command"] == 5
    assert decode(TIME_PROGRAMS, bytes(21711))[3]["window_2_command"] == 0


def test_out_of_range_values_are_refused():
    image = b"\x01" * 21711  # no parameter holds the values below, so each one is a change
    for key, value in (
        ("window_1_command", 0),
        ("window_1_command", 141),
        ("window_1_scenario", 11),
        ("window_1_start_hour", 24),
        ("window_1_end_minute", 60),
        ("window_1_overtime_hours", 4),
        ("window_1_notice_minutes", 31),
        ("window_1_activity", 7),
    ):
        with pytest.raises(ValueError):
            encode(TIME_PROGRAMS, image, {(0, key): value})


def test_time_windows_are_off_when_the_bytes_are_ff():
    row = decode(TIME_PROGRAMS, bytes([0xFF]) * 21711)[0]
    assert row["window_1_start_enabled"] is False and row["window_2_end_enabled"] is False
    assert not TIME_PROGRAMS.param("window_1_start_hour").applies(row)


def test_reencoding_every_decoded_value_is_identical():
    assert_reencode_is_identical(TABLES)


def test_reencoding_random_bytes_is_identical():
    assert_raw_bytes_roundtrip(TABLES)


def test_applies_return_booleans():
    assert_applies_does_not_raise(TABLES)


def test_real_image_roundtrip():
    assert_local_image_roundtrip(TABLES)


def test_time_window_enabled_with_full_element_is_kept():
    """A form submit sends every decoded value of the element, with some edited."""
    image = bytearray(21711)
    window = 15047 + 1  # program 1, window 1: start hour, start minute
    image[window : window + 4] = b"\xff\xff\xff\xff"
    values = dict(decode(TIME_PROGRAMS, bytes(image))[0], window_1_start_enabled=True)
    out = encode(TIME_PROGRAMS, bytes(image), {(0, k): v for k, v in values.items()})
    assert out[window] != 0xFF
