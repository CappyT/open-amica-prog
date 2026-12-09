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
)

from open_amica_prog.sections.bus_modules import BUS_SENSORS, INSERTERS, KEYPADS_TABLE, TABLES
from open_amica_prog.sections.model import decode, encode

# Hand-written layout. Section at 10692. Sensor options at 19190 (4 bytes each), serial codes at
# 19190 + 128 = 19318 (4 bytes each). Sensor 5 is at 19210 and 19338.
# Keypads start at 10692 + 105 = 10797, 8 bytes each: keypad 2 is at 10813.
# Inserter LEDs start at 10692 + 16 = 10708, 8 bytes per inserter: inserter 6 is at 10756.
S5 = 19210
SERIAL5 = 19338
K2 = 10813
LED6 = 10756
TAMPER, NO_BUS, INSTALLED = 10692, 10700, 394

CASES: dict[str, list[Case]] = {
    "bus_sensors": [
        case(
            5,
            "serial_code",
            "42AB1001",
            {SERIAL5: 0x42, SERIAL5 + 1: 0xAB, SERIAL5 + 2: 0x10, SERIAL5 + 3: 0x01},
        ),
        case(5, "serial_code", "", {SERIAL5 + n: 0xFF for n in range(4)}, base={SERIAL5: 0x45}),
        case(5, "pir_upper_sensitivity", 3, {S5: 3}),
        case(5, "pir_lower_sensitivity", 2, {S5: 8}),
        case(5, "microwave_range", 9, {S5: 0x90}),
        case(5, "microwave_range", 2, {S5: 0x23}, base={S5: 0x03}),
        case(5, "alarm_logic", 5, {S5 + 1: 5}),
        case(5, "inertial_disabled", True, {S5 + 1: 8}),
        case(5, "microwave_disabled_when_disarmed", True, {S5 + 1: 16}),
        case(5, "buzzer", 1, {S5 + 1: 32}),
        case(5, "buzzer", 3, {S5 + 1: 96}),
        case(5, "buzzer", 0, {S5 + 1: 0x80}, base={S5 + 1: 0xE0}),
        case(5, "microwave_disabled", True, {S5 + 1: 128}),
        case(5, "led_armed", 8, {S5 + 2: 8}),
        case(5, "led_armed", 15, {S5 + 2: 15}),
        case(5, "led_disarmed", 8, {S5 + 2: 0x8F}, base={S5 + 2: 0x0F}),
        case(5, "led_disarmed", 15, {S5 + 2: 0xF0}),
        case(5, "bus_fault_report", True, {S5 + 3: 1}),
        case(5, "aux_zone", True, {S5 + 3: 2}),
    ],
    "keypads": [
        case(2, "installed", True, {INSTALLED: 4}),
        case(2, "installed", False, {INSTALLED: 0xFB}, base={INSTALLED: 0xFF}),
        case(2, "tamper_report", True, {TAMPER: 4}),
        case(2, "bus_fault_report", True, {NO_BUS: 4}),
        case(2, "scenarios", {1, 10}, {K2: 1, K2 + 1: 2}),
        case(2, "areas", {8}, {K2 + 2: 128}),
        case(2, "audio", True, {K2 + 6: 1}),
        case(2, "chime", True, {K2 + 6: 2}),
        case(2, "entry_delay_beep", True, {K2 + 6: 4}),
        case(2, "exit_delay_beep", True, {K2 + 6: 8}),
        case(2, "delayed_zone_notice", True, {K2 + 6: 16}),
        case(2, "voice_mailbox", True, {K2 + 6: 32}),
        case(2, "alarm_beep", True, {K2 + 6: 64}),
        case(2, "quick_forced_arming", True, {K2 + 6: 128}),
        case(2, "quick_disarm_by_code", True, {K2 + 7: 1}),
        case(2, "smartweb_zones", True, {K2 + 7: 128}),
    ],
    "inserters": [
        case(6, "installed", True, {INSTALLED + 7: 64}),
        case(6, "tamper_report", True, {TAMPER + 7: 64}),
        case(6, "bus_fault_report", True, {NO_BUS + 7: 64}),
        case(6, "areas", {1, 8}, {10692 + 80 + 6: 0x81}),
        case(6, "audio", True, {10692 + 88: 64}),
        case(6, "led_green_function", 1, {LED6: 1}),
        case(6, "led_green_areas", {1, 2}, {LED6 + 1: 3}),
        case(6, "led_green_output", 40, {LED6 + 1: 40}),
        case(6, "led_red_function", 2, {LED6 + 2: 2}),
        case(6, "led_red_areas", {3}, {LED6 + 3: 4}),
        case(6, "led_red_output", 76, {LED6 + 3: 76}),
        case(6, "led_yellow_function", 3, {LED6 + 4: 3}),
        case(6, "led_yellow_areas", {8}, {LED6 + 5: 0x80}),
        case(6, "led_yellow_output", 1, {LED6 + 5: 1}),
        case(6, "led_orange_function", 4, {LED6 + 6: 4}),
        case(6, "led_orange_areas", {1}, {LED6 + 7: 1}),
        case(6, "led_orange_output", 5, {LED6 + 7: 5}),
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
        ("bus_sensors", 32, 14),
        ("keypads", 7, 15),
        ("inserters", 8, 17),
    ]
    assert_metadata(TABLES)


def _model(serial: bytes) -> int:
    image = bytearray(21711)
    image[SERIAL5 : SERIAL5 + 4] = serial
    return decode(BUS_SENSORS, bytes(image))[5]["model"]


def test_the_sensor_model_follows_from_the_serial_code():
    assert _model(bytes.fromhex("42000001")) == 4
    assert _model(bytes.fromhex("45000001")) == 0
    assert _model(bytes.fromhex("46000001")) == 3
    assert _model(bytes.fromhex("48000001")) == 2
    assert _model(bytes.fromhex("41000001")) == 1
    assert _model(bytes.fromhex("12345678")) == 1
    assert _model(bytes.fromhex("ffffffff")) == 1
    assert _model(bytes.fromhex("00424242")) == 1


def test_the_sensor_model_cannot_be_written():
    with pytest.raises(ValueError):
        encode(BUS_SENSORS, bytes(21711), {(5, "model"): 2})


def test_the_serial_code_is_blank_when_the_first_byte_is_unset():
    image = bytearray(21711)
    assert decode(BUS_SENSORS, bytes(image))[5]["serial_code"] == ""
    image[SERIAL5 : SERIAL5 + 4] = bytes.fromhex("0a0b0c0d")
    assert decode(BUS_SENSORS, bytes(image))[5]["serial_code"] == "0A0B0C0D"
    for bad in ("1234567", "123456789", "1234567G"):
        with pytest.raises(ValueError):
            encode(BUS_SENSORS, bytes(image), {(5, "serial_code"): bad})


def test_sensor_parameters_apply_by_model():
    applies = {p.key: p.applies for p in BUS_SENSORS.params if p.applies}
    for serial, expected in (
        ("41000001", {"pir_lower_sensitivity", "microwave_range", "inertial_disabled", "buzzer"}),
        ("48000001", {"pir_lower_sensitivity", "inertial_disabled"}),
        ("42000001", set()),
    ):
        image = bytearray(21711)
        image[SERIAL5 : SERIAL5 + 4] = bytes.fromhex(serial)
        row = decode(BUS_SENSORS, bytes(image))[5]
        on = {k for k, f in applies.items() if f(row)}
        assert expected <= on, serial
        if serial == "42000001":
            assert not on & {
                "pir_lower_sensitivity",
                "microwave_range",
                "buzzer",
                "microwave_disabled",
            }


def test_the_led_byte_is_an_area_mask_or_an_output_number():
    image = bytearray(21711)
    image[LED6 : LED6 + 2] = bytes([1, 0b101])
    row = decode(INSERTERS, bytes(image))[6]
    assert row["led_green_areas"] == {1, 3} and row["led_green_output"] == 5
    assert INSERTERS.param("led_green_areas").applies(row)
    assert not INSERTERS.param("led_green_output").applies(row)
    image[LED6] = 2
    row = decode(INSERTERS, bytes(image))[6]
    assert INSERTERS.param("led_green_output").applies(row)
    assert not INSERTERS.param("led_green_areas").applies(row)


def test_a_module_flag_uses_the_bit_of_its_index():
    image = encode(KEYPADS_TABLE, bytes(21711), {(0, "installed"): True, (6, "installed"): True})
    assert image[INSTALLED] == 0b0100_0001
    assert [r["installed"] for r in decode(KEYPADS_TABLE, image)] == [True] + [False] * 5 + [True]


def test_out_of_range_values_are_refused():
    image = b"\x01" * 21711
    for table, key, value in (
        (BUS_SENSORS, "buzzer", 2),
        (BUS_SENSORS, "led_armed", 4),
        (BUS_SENSORS, "alarm_logic", 6),
        (INSERTERS, "led_green_output", 77),
        (INSERTERS, "led_green_output", 0),
        (KEYPADS_TABLE, "scenarios", {11}),
    ):
        with pytest.raises(ValueError):
            encode(table, image, {(0, key): value})


def test_reencoding_every_decoded_value_is_identical():
    assert_reencode_is_identical(TABLES)


def test_reencoding_random_bytes_is_identical():
    assert_raw_bytes_roundtrip(TABLES)


def test_applies_return_booleans():
    assert_applies_does_not_raise(TABLES)


def test_real_image_roundtrip():
    assert_local_image_roundtrip(TABLES)
