import pytest
from test_codes_support import (
    check_change,
    check_real_image,
    check_roundtrip,
    padded,
)

from open_amica_prog.image.segments import section
from open_amica_prog.sections.general import TABLES
from open_amica_prog.sections.model import decode, encode, write_value

TABLE = TABLES[0]

# Section at 7044, 59 bytes: siren relay (3), options (6), maintenance message (50).
CASES = [
    ("siren_duration", 5, {7044: (0xFF, 5)}),
    ("siren_on_stay_arm", True, {7045: (0x01, 0x01)}),
    ("siren_on_arm_disarm", True, {7045: (0x02, 0x02)}),
    ("siren_areas", frozenset({1, 3, 8}), {7046: (0xFF, 0x85)}),
    ("code_attempts", 7, {7047: (0xFF, 7)}),
    ("keypad_lock_minutes", 30, {7048: (0xFF, 30)}),
    ("battery_central", 55, {7049: (0xFF, 55)}),
    ("battery_system", 66, {7050: (0xFF, 66)}),
    ("tamper_contact", 1, {7051: (0x01, 0x01)}),
    ("language", 3, {7051: (0x0E, 0x06)}),
    ("language", 7, {7051: (0x0E, 0x0E)}),
    ("maintenance_months", 12, {7052: (0xFF, 12)}),
    ("maintenance_message", "Chiamare l'assistenza", padded(7053, "Chiamare l'assistenza", 50)),
    ("keypad_message", "Casa Test", padded(18435, "Casa Test", 48)),
]


@pytest.mark.parametrize(("key", "value", "spec"), CASES, ids=[c[0] for c in CASES])
def test_a_change_touches_only_its_bytes(key, value, spec):
    check_change(TABLE, 0, key, value, spec)


def test_every_parameter_has_a_case():
    assert {c[0] for c in CASES} == {p.key for p in TABLE.params}


def test_byte_7051_holds_the_tamper_contact_and_the_language_apart():
    base = bytes([0] * 21711)
    both = encode(TABLE, base, {(0, "tamper_contact"): 1, (0, "language"): 4})
    assert both[7051] == 0b1001
    only_language = encode(TABLE, both, {(0, "language"): 0})
    assert only_language[7051] == 0b0001
    assert decode(TABLE, only_language)[0]["tamper_contact"] == 1


def test_the_section_is_covered_by_the_table():
    sec = section("general_functions")
    assert (sec.address, sec.length) == (7044, 59)
    assert sec.end == 7053 + 50


def test_keypad_lock_time_applies_only_with_a_limit_on_the_attempts():
    param = TABLE.param("keypad_lock_minutes")
    assert param.applies({"code_attempts": 0}) is False
    assert param.applies({"code_attempts": 3}) is True


def test_siren_duration_is_the_key_of_the_siren_time_warning():
    param = TABLE.param("siren_duration")
    assert (TABLE.key, param.unit, param.minimum, param.maximum) == (
        "general_functions",
        "min",
        1,
        9,
    )


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("siren_duration", 0),
        ("siren_duration", 10),
        ("language", 5),
        ("tamper_contact", 2),
        ("code_attempts", 100),
        ("keypad_lock_minutes", 241),
        ("maintenance_message", "x" * 51),
        ("keypad_message", "x" * 49),
    ],
)
def test_values_outside_the_vendor_range_are_refused(key, value):
    with pytest.raises(ValueError):
        write_value(TABLE.param(key), bytearray(21711), 0, value)


def test_round_trip_on_synthetic_images():
    check_roundtrip(TABLES)


def test_round_trip_on_the_real_image():
    check_real_image(TABLES)
