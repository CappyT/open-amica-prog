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

from open_amica_prog.sections.digital_transmission import (
    DIGITAL_TRANSMISSION_SETTINGS,
    TABLES,
)
from open_amica_prog.sections.model import decode, encode

# Hand-written layout. Section at 6804. Central numbers from 6804 + 6 = 6810, query numbers from
# 6810 + 64 = 6874, alarm report from 6804 + 130 = 6934, restore report 55 bytes later at 6989.
# The IP block starts at 18691.
D = 6804
CENTRAL = 6810
QUERY = 6874
RA = 6934
RR = 6989
IP = 18691


def _report_cases(base: int, areas_value: int) -> list[Case]:
    flags = [
        ("arm_total", 52, 0x01),
        ("low_battery", 52, 0x02),
        ("mains_loss", 52, 0x04),
        ("robbery", 52, 0x08),
        ("duress", 52, 0x10),
        ("line_loss", 52, 0x20),
        ("general_fault", 52, 0x40),
        ("gsm_fault", 52, 0x80),
        ("tamper_keypads", 53, 0x01),
        ("tamper_input_expanders", 53, 0x02),
        ("tamper_output_expanders", 53, 0x04),
        ("tamper_power_supplies", 53, 0x08),
        ("tamper_receivers", 53, 0x10),
        ("tamper_sirens", 53, 0x20),
        ("tamper_inserters", 53, 0x40),
        ("tamper_panel", 53, 0x80),
    ]
    return [
        case(0, "zones", {1, 9, 199}, {base: 0x01, base + 1: 0x01, base + 24: 0x40}),
        case(0, "zones", {2}, {base: 0x02, base + 24: 0x00}, base={base: 1, base + 24: 0x40}),
        case(0, "zone_tampers", {2, 200}, {base + 25: 0x02, base + 49: 0x80}),
        case(0, "areas", {1, 8}, {base + 50: areas_value}),
        *[case(0, key, True, {base + off: byte}) for key, off, byte in flags],
        case(0, "robbery", False, {base + 52: 0xF7}, base={base + 52: 0xFF}),
    ]


def _ip_text_cases(offset: int, key: str, size: int) -> list[Case]:
    return [
        case(0, key, "srv.test", text_bytes(offset, "srv.test", size)),
        case(0, key, "", text_bytes(offset, "", size), base={offset: 0x41}),
    ]


CASES: dict[str, list[Case]] = {
    "digital_transmission_settings": [
        case(0, "peripheral_code", "00AB12", {D + 1: 0xAB, D + 2: 0x12}),
        case(0, "peripheral_code", "FFFFFF", {D: 0xFF, D + 1: 0xFF, D + 2: 0xFF}),
        case(0, "data_format", 4, {D + 3: 0x40}),
        case(0, "data_format", 3, {D + 3: 0x35}, base={D + 3: 0x05}),
        case(0, "call_attempts", 8, {D + 3: 0x48}, base={D + 3: 0x40}),
        case(0, "gsm_link_type", 1, {D + 4: 0x01}, base={D + 3: 0x10}),
        case(0, "always_via_gsm", True, {D + 4: 0x02}, base={D + 3: 0x10}),
        case(0, "ip_via_web_module", True, {D + 4: 0x01}, base={D + 3: 0x30}),
        case(0, "ip_via_gprs", True, {D + 4: 0x02}, base={D + 3: 0x30}),
        case(0, "ip_timestamp", True, {D + 4: 0x04}, base={D + 3: 0x40}),
        case(0, "sia_ip_format", 1, {D + 4: 0x08}, base={D + 3: 0x40}),
        case(0, "periodic_test_hours", 24, {D + 5: 24}, base={D + 3: 0x10}),
        case(0, "periodic_test_steps", 12, {D + 5: 12}, base={D + 3: 0x30}),
    ],
    "central_numbers": [
        case(
            2,
            "number",
            "0212345678",
            {
                **{CENTRAL + 32 + n: b for n, b in enumerate(b"0212345678")},
                **{CENTRAL + 32 + n: 0xFF for n in range(10, 16)},
            },
        ),
        case(
            2, "number", "", {CENTRAL + 32 + n: 0xFF for n in range(16)}, base={CENTRAL + 32: 0x30}
        ),
    ],
    "remote_query_numbers": [
        case(
            1,
            "number",
            "+39347",
            {
                **{QUERY + 16 + n: b for n, b in enumerate(b"+39347")},
                **{QUERY + 16 + n: 0xFF for n in range(6, 16)},
            },
        ),
    ],
    "report_alarm_events": [
        *_report_cases(RA, 0x81),
        case(0, "periodic_test", True, {RA + 54: 0x01}),
    ],
    "report_restore_events": _report_cases(RR, 0x81),
    "ip_transmission": [
        *_ip_text_cases(IP + 2, "center_1_address", 78),
        case(0, "center_1_port", 5000, {IP: 0x88, IP + 1: 0x13}),
        *_ip_text_cases(IP + 82, "center_2_address", 78),
        case(0, "center_2_port", 65535, {IP + 80: 0xFF, IP + 81: 0xFF}),
        *_ip_text_cases(IP + 160, "gprs_apn", 78),
        *_ip_text_cases(IP + 240, "cloud_address", 78),
        case(0, "cloud_port", 2970, {IP + 238: 0x9A, IP + 239: 0x0B}),
        case(0, "cloud_connection", 2, {IP + 318: 0x02}),
        case(0, "cloud_connection", 3, {IP + 318: 0xF3}, base={IP + 318: 0xF0}),
        case(0, "cloud_user_password", "u1", text_bytes(IP + 319, "u1", 16)),
        case(0, "cloud_technician_password", "t2", text_bytes(IP + 335, "t2", 16)),
        case(0, "cloud_voice_delay", 15, {IP + 351: 15}),
        case(0, "cloud_disconnect_on_lte_voice", True, {IP + 352: 1}),
        case(0, "cloud_disconnect_timeout", 5, {IP + 353: 5}),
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
        ("digital_transmission_settings", 1, 11),
        ("central_numbers", 4, 1),
        ("remote_query_numbers", 3, 1),
        ("report_alarm_events", 1, 20),
        ("report_restore_events", 1, 19),
        ("ip_transmission", 1, 13),
    ]
    assert_metadata(TABLES)


def test_telephone_numbers_are_sensitive_and_a_removal_is_visible():
    assert_numbers_are_sensitive_and_removal_is_visible(
        TABLES, {("central_numbers", "number"), ("remote_query_numbers", "number")}
    )


def test_passwords_and_the_peripheral_code_are_sensitive():
    ip = BY_KEY["ip_transmission"]
    assert ip.param("cloud_user_password").sensitive
    assert ip.param("cloud_technician_password").sensitive
    assert DIGITAL_TRANSMISSION_SETTINGS.param("peripheral_code").sensitive


def test_the_shared_option_byte_depends_on_the_data_format():
    image = bytearray(21711)
    image[D + 4] = 0b0000_0011
    image[D + 3] = 0x10
    row = decode(DIGITAL_TRANSMISSION_SETTINGS, bytes(image))[0]
    p = DIGITAL_TRANSMISSION_SETTINGS.param
    assert row["gsm_link_type"] == 1 and row["always_via_gsm"] is True
    assert p("gsm_link_type").applies(row) and p("always_via_gsm").applies(row)
    assert not p("ip_via_web_module").applies(row) and not p("ip_via_gprs").applies(row)
    image[D + 3] = 0x30
    row = decode(DIGITAL_TRANSMISSION_SETTINGS, bytes(image))[0]
    assert p("ip_via_web_module").applies(row) and p("ip_via_gprs").applies(row)
    assert not p("gsm_link_type").applies(row) and not p("ip_timestamp").applies(row)
    image[D + 3] = 0x40
    row = decode(DIGITAL_TRANSMISSION_SETTINGS, bytes(image))[0]
    assert p("ip_timestamp").applies(row) and p("sia_ip_format").applies(row)


def test_the_periodic_test_byte_is_in_hours_or_in_steps_of_five_minutes():
    image = bytearray(21711)
    image[D + 5] = 6
    p = DIGITAL_TRANSMISSION_SETTINGS.param
    image[D + 3] = 0x10
    row = decode(DIGITAL_TRANSMISSION_SETTINGS, bytes(image))[0]
    assert p("periodic_test_hours").applies(row) and not p("periodic_test_steps").applies(row)
    image[D + 3] = 0x40
    row = decode(DIGITAL_TRANSMISSION_SETTINGS, bytes(image))[0]
    assert p("periodic_test_steps").applies(row) and not p("periodic_test_hours").applies(row)
    assert row["periodic_test_hours"] == row["periodic_test_steps"] == 6


def test_the_peripheral_code_is_refused_unless_it_is_six_hex_digits():
    image = bytes(21711)
    for bad in ("", "12345", "1234567", "12G456"):
        with pytest.raises(ValueError):
            encode(DIGITAL_TRANSMISSION_SETTINGS, image, {(0, "peripheral_code"): bad})


def test_reencoding_every_decoded_value_is_identical():
    assert_reencode_is_identical(TABLES)


def test_reencoding_random_bytes_is_identical():
    assert_raw_bytes_roundtrip(TABLES)


def test_applies_return_booleans():
    assert_applies_does_not_raise(TABLES)


def test_real_image_roundtrip():
    assert_local_image_roundtrip(TABLES)
