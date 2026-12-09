import pytest
from test_communicator_support import (
    Case,
    assert_applies_does_not_raise,
    assert_case,
    assert_every_param_has_a_case,
    assert_local_image_roundtrip,
    assert_metadata,
    assert_numbers_are_sensitive_and_removal_is_visible,
    assert_raw_bytes_roundtrip,
    assert_reencode_is_identical,
    case,
    case_id,
    cases_for,
    text_bytes,
)

from open_amica_prog.sections.communicator import (
    COMMUNICATOR_SETTINGS,
    PHONE_NUMBERS,
    TABLES,
)
from open_amica_prog.sections.model import decode, encode

# Hand-written layout. Entry 2 of the phone table: 6099 + 2 * 24 = 6147. Its siren notice:
# 18319 + 2 * 4 = 18327. The options start at 6099 + 16 * 24 = 6483. The anti-jammer block
# starts at 18319 + 64 = 18383.
E2 = 6147
N2 = 18327
OPT = 6483
JAM = 18383
SIM_DAY, SIM_MONTH, SIM_YEAR, SIM_HOUR, SIM_MIN = 6506, 6507, 6508, 6509, 6510
TEST_H, TEST_M = 6512, 6513

CASES: dict[str, list[Case]] = {
    "phone_numbers": [
        case(
            2,
            "number",
            "+39333",
            {E2 + n: b for n, b in enumerate(b"+39333")} | {E2 + n: 0xFF for n in range(6, 16)},
        ),
        case(2, "number", "", {E2 + n: 0xFF for n in range(16)}, base={E2 + 3: 0x35}),
        case(2, "voice_events", {1, 3, 8}, {E2 + 16: 0b1000_0101}),
        case(2, "sms_events", {2, 4}, {E2 + 17: 0b1010}),
        case(2, "special_voice_events", {1, 8}, {E2 + 20: 0b1000_0001}),
        case(2, "special_sms_events", {1, 9, 14}, {E2 + 18: 0b1, E2 + 19: 0b10_0001}),
        case(2, "special_sms_events", {2}, {E2 + 18: 0b10, E2 + 19: 0xC0}, base={E2 + 19: 0xFF}),
        case(2, "remote_voice_access", True, {E2 + 19: 0x40}),
        case(2, "remote_voice_access", False, {E2 + 19: 0xBF}, base={E2 + 19: 0xFF}),
        case(2, "remote_sms_access", True, {E2 + 19: 0xBF}, base={E2 + 19: 0x3F}),
        case(2, "clip_output", 5, {E2 + 21: 5}),
        case(2, "clip_actuator", 3, {E2 + 22: 2}),
        case(2, "clip_actuator", 4, {E2 + 23: 2}),
        case(2, "clip_actuator", 64, {E2 + 23: 32}),
        case(2, "clip_actuator", 1, {E2 + 22: 1, E2 + 23: 0}, base={E2 + 23: 7}),
        case(2, "clip_actuator", 6, {E2 + 22: 0, E2 + 23: 3}, base={E2 + 22: 9}),
        case(2, "clip_actuator", 0, {E2 + 22: 0, E2 + 23: 0}, base={E2 + 22: 9, E2 + 23: 4}),
        case(2, "notice_sirens", {1, 4}, {N2: 0b1001}),
        case(2, "notice_duration", 30, {N2 + 2: 30}),
        case(2, "notice_level", 2, {N2 + 3: 0b1000}, base={N2: 1}),
        case(2, "notice_level", 3, {N2 + 3: 0b10_1101}, base={N2 + 3: 0b10_0001}),
        case(2, "notice_tone", 1, {N2 + 3: 0b01}),
        case(2, "notice_flashing", True, {N2 + 3: 0b10}),
        case(2, "guardian_alert", True, {N2 + 3: 0b1_0000}),
    ],
    "communicator_settings": [
        case(0, "calls", 7, {OPT: 7}),
        case(0, "message_repeats", 5, {OPT: 0x57}, base={OPT: 0x07}),
        case(0, "sms_count", 4, {OPT + 1: 4}),
        case(0, "rings", 9, {OPT + 1: 0x94}, base={OPT + 1: 0x04}),
        case(0, "dial_type", 1, {OPT + 2: 1}),
        case(0, "skip_answering_machine", True, {OPT + 2: 2}),
        case(0, "line_check", True, {OPT + 2: 4}),
        case(0, "gsm_use", 1, {OPT + 2: 8}),
        case(0, "credit_check", True, {OPT + 2: 16}),
        case(0, "tone_check", 1, {OPT + 2: 0x20}),
        case(0, "tone_check", 2, {OPT + 2: 0x47}, base={OPT + 2: 0x07}),
        case(0, "tone_check", 0, {OPT + 2: 0x07}, base={OPT + 2: 0x47}),
        case(
            0,
            "multicontrol_number",
            "*123#",
            {OPT + 3 + n: b for n, b in enumerate(b"*123#")}
            | {OPT + 3 + n: 0xFF for n in range(5, 16)},
        ),
        case(0, "credit_threshold", 6, {OPT + 19: 6}),
        case(0, "international_prefix", "39", {OPT + 20: 0x33, OPT + 21: 0x39, OPT + 22: 0xFF}),
        case(
            0,
            "sim_expiry_enabled",
            True,
            {SIM_DAY: 1, SIM_MONTH: 1, SIM_YEAR: 20, SIM_HOUR: 9, SIM_MIN: 0},
            base={n: 0xFF for n in range(SIM_DAY, SIM_MIN + 1)},
        ),
        case(
            0,
            "sim_expiry_enabled",
            False,
            {n: 0xFF for n in range(SIM_DAY, SIM_MIN + 1)},
            base={SIM_DAY: 5, SIM_MONTH: 6, SIM_YEAR: 25, SIM_HOUR: 9},
        ),
        case(0, "sim_expiry_day", 15, {SIM_DAY: 15}),
        case(0, "sim_expiry_month", 11, {SIM_MONTH: 11}),
        case(0, "sim_expiry_year", 27, {SIM_YEAR: 27}),
        case(0, "sim_auto_extension", 6, {OPT + 28: 6}),
        case(
            0, "test_sms_enabled", True, {TEST_H: 0, TEST_M: 0}, base={TEST_H: 0xFF, TEST_M: 0xFF}
        ),
        case(0, "test_sms_enabled", False, {TEST_H: 0xFF, TEST_M: 0xFF}),
        case(0, "test_sms_hour", 7, {TEST_H: 7}),
        case(0, "test_sms_minute", 45, {TEST_M: 45}),
        case(0, "anti_jammer", 2, {OPT + 31: 0xFE}, base={OPT + 31: 0xFC}),
        case(0, "country", 3, {OPT + 32: 3}),
        case(
            0,
            "jammer_number",
            "+3902",
            {JAM + n: b for n, b in enumerate(b"+3902")} | {JAM + n: 0xFF for n in range(5, 16)},
        ),
        case(0, "jammer_interval", 30, {JAM + 16: 30}),
        case(0, "jammer_confirm", 1, {JAM + 17: 1}),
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
        ("phone_numbers", 16, 15),
        ("communicator_settings", 1, 26),
    ]
    assert_metadata(TABLES)


def test_text_field_of_the_prefix_uses_the_ff_fill():
    assert text_bytes(OPT + 20, "39", 3) == {OPT + 20: 0x33, OPT + 21: 0x39, OPT + 22: 0xFF}


def test_telephone_numbers_are_sensitive_and_a_removal_is_visible():
    assert_numbers_are_sensitive_and_removal_is_visible(
        TABLES,
        {
            ("phone_numbers", "number"),
            ("communicator_settings", "multicontrol_number"),
            ("communicator_settings", "jammer_number"),
        },
    )


def test_a_bad_telephone_number_is_refused():
    image = bytes(21711)
    for bad in ("12345678901234567", "12 34", "abc"):
        with pytest.raises(ValueError):
            encode(PHONE_NUMBERS, image, {(0, "number"): bad})


def test_out_of_range_values_are_refused():
    image = b"\x01" * 21711  # no parameter holds the values below, so each one is a change
    for table, key, value in (
        (PHONE_NUMBERS, "clip_actuator", 65),
        (PHONE_NUMBERS, "clip_output", 77),
        (COMMUNICATOR_SETTINGS, "calls", 0),
        (COMMUNICATOR_SETTINGS, "jammer_interval", 4),
        (COMMUNICATOR_SETTINGS, "sim_expiry_day", 32),
        (COMMUNICATOR_SETTINGS, "test_sms_hour", 24),
        (COMMUNICATOR_SETTINGS, "tone_check", 3),
    ):
        with pytest.raises(ValueError):
            encode(table, image, {(0, key): value})


def test_the_two_clip_bytes_decode_like_the_vendor_tool():
    image = bytearray(21711)
    image[E2 + 22] = 3
    assert decode(PHONE_NUMBERS, bytes(image))[2]["clip_actuator"] == 5
    image[E2 + 22] = 0
    image[E2 + 23] = 3
    assert decode(PHONE_NUMBERS, bytes(image))[2]["clip_actuator"] == 6


def test_jammer_threshold_zero_means_off_and_others_follow_the_vendor_order():
    image = bytearray(21711)
    names = []
    for raw in range(4):
        image[OPT + 31] = raw
        value = decode(COMMUNICATOR_SETTINGS, bytes(image))[0]["anti_jammer"]
        names.append(COMMUNICATOR_SETTINGS.param("anti_jammer").choice(value).label_it)
    assert names == ["Disattivato", "Alto", "Medio", "Basso"]


def test_siren_notice_parameters_apply_only_with_a_siren_selected():
    image = bytearray(21711)
    row = decode(PHONE_NUMBERS, bytes(image))[2]
    assert not PHONE_NUMBERS.param("notice_duration").applies(row)
    image[N2] = 1
    image[N2 + 3] = 0b0100
    row = decode(PHONE_NUMBERS, bytes(image))[2]
    assert PHONE_NUMBERS.param("notice_duration").applies(row)
    assert PHONE_NUMBERS.param("notice_tone").applies(row)
    image[N2 + 3] = 0
    row = decode(PHONE_NUMBERS, bytes(image))[2]
    assert not PHONE_NUMBERS.param("notice_tone").applies(row)


def test_sim_and_test_sms_are_off_when_the_bytes_are_ff():
    image = bytes([0xFF]) * 21711
    row = decode(COMMUNICATOR_SETTINGS, image)[0]
    assert row["sim_expiry_enabled"] is False
    assert row["test_sms_enabled"] is False
    assert not COMMUNICATOR_SETTINGS.param("sim_expiry_day").applies(row)
    assert row["sim_expiry_day"] == 255


def test_reencoding_every_decoded_value_is_identical():
    assert_reencode_is_identical(TABLES)


def test_reencoding_random_bytes_is_identical():
    assert_raw_bytes_roundtrip(TABLES)


def test_applies_return_booleans():
    assert_applies_does_not_raise(TABLES)


def test_real_image_roundtrip():
    assert_local_image_roundtrip(TABLES)
