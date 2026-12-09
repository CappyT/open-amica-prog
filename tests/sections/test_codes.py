import pytest
from test_codes_support import (
    check_change,
    check_real_image,
    check_roundtrip,
    padded,
    span,
)

from open_amica_prog.image.segments import section
from open_amica_prog.sections.codes import TABLES
from open_amica_prog.sections.model import Kind, decode, encode

BY_KEY = {t.key: t for t in TABLES}
USERS = BY_KEY["user_codes"]
IMAGE_SIZE = 21711


def _mode(table, bit):
    """Set bit 0 of 7103 (six digit mode) or clear it, in a base image. The options table is the
    case under test for itself, so it keeps the base as it is."""

    def prepare(image: bytes) -> bytes:
        if table == "code_options":
            return image
        buf = bytearray(image)
        buf[7103] = (buf[7103] & ~1) | bit
        return bytes(buf)

    return prepare


def _image(mode_bit):
    buf = bytearray(IMAGE_SIZE)
    buf[7103] = mode_bit
    return bytes(buf)


# Section at 7103, 1993 bytes. Options at 7103, four fixed codes of 6 bytes from 7104, then 48 user
# records of 9 bytes from 7128 (authority, flags, areas, code), 48 descriptions of 16 from 7560,
# 48 output masks of 10 from 8328, 48 radio masks of 4 from 8808, 48 scenario masks of 2 from 9000.
FIXED = [
    ("code_options", "digits", 1, {7103: (0x01, 0x01)}),
    ("technician_code", "code", "123456", span(7104, b"123456")),
    ("master_code", "code", "654321", span(7110, b"654321")),
    ("remote_code", "code", "000111", span(7116, b"000111")),
    ("test_code", "code", "987654", span(7122, b"987654")),
]

# User 2: record at 7128 + 2 * 9 = 7146.
USER = [
    ("authority", 3, {7146: (0xFF, 3)}),
    ("quick_arm", True, {7147: (0x01, 0x01)}),
    ("exclusion", True, {7147: (0x02, 0x02)}),
    ("forced_arm", True, {7147: (0x04, 0x04)}),
    ("double_disarm", True, {7147: (0x08, 0x08)}),
    ("sms_on_arm_disarm", True, {7147: (0x10, 0x10)}),
    ("extraordinary_request", True, {7147: (0x20, 0x20)}),
    ("temporary", True, {7147: (0x40, 0x40)}),
    ("patrol", True, {7147: (0x80, 0x80)}),
    ("areas", frozenset({2, 5}), {7148: (0xFF, 0x12)}),
    ("code", "135790", span(7149, b"135790")),
    ("code", "", span(7149, b"\xff" * 6)),
    ("description", "Utente di prova", padded(7560 + 32, "Utente di prova", 16)),
    (
        "commands",
        frozenset({1, 76}),
        {8348 + n: (0xFF, 0) for n in range(9)} | {8348: (0xFF, 0x01), 8357: (0x0F, 0x08)},
    ),
    (
        "rf_commands",
        frozenset({1, 32}),
        {8816: (0xFF, 0x01), 8817: (0xFF, 0), 8818: (0xFF, 0), 8819: (0xFF, 0x80)},
    ),
    ("scenarios", frozenset({1, 10}), {9004: (0xFF, 0x01), 9005: (0x03, 0x02)}),
]

# User 47, the last one: every block ends where the next one starts.
LAST_USER = [
    ("code", "112233", span(7128 + 9 * 47 + 3, b"112233")),
    ("description", "Ultimo", padded(7560 + 16 * 47, "Ultimo", 16)),
    (
        "commands",
        frozenset({76}),
        {8328 + 470 + 9: (0x0F, 0x08)} | {8328 + 470 + n: (0xFF, 0) for n in range(9)},
    ),
    (
        "rf_commands",
        frozenset({32}),
        {8996 + 3: (0xFF, 0x80)} | {8996 + n: (0xFF, 0) for n in range(3)},
    ),
    ("scenarios", frozenset({10}), {9094: (0xFF, 0), 9095: (0x03, 0x02)}),
]


@pytest.mark.parametrize(("table", "key", "value", "spec"), FIXED, ids=[c[0] for c in FIXED])
def test_a_fixed_code_or_option_touches_only_its_bytes(table, key, value, spec):
    check_change(BY_KEY[table], 0, key, value, spec, prepare=_mode(table, 1))


@pytest.mark.parametrize(
    ("key", "value", "spec"), USER, ids=[f"{c[0]}-{i}" for i, c in enumerate(USER)]
)
def test_a_user_change_touches_only_its_bytes(key, value, spec):
    check_change(USERS, 2, key, value, spec, prepare=_mode("user_codes", 1))


@pytest.mark.parametrize(("key", "value", "spec"), LAST_USER, ids=[c[0] for c in LAST_USER])
def test_the_last_user_stays_inside_the_section(key, value, spec):
    check_change(USERS, 47, key, value, spec, prepare=_mode("user_codes", 1))


def test_every_user_parameter_has_a_case():
    assert {c[0] for c in USER} == {p.key for p in USERS.params}


def test_the_layout_adds_up_to_the_section():
    sec = section("codes")
    assert (sec.address, sec.length, sec.end) == (7103, 1993, 9096)
    assert USERS.count == 48
    assert sec.end == 9000 + 2 * 48


def test_codes_are_sensitive_and_digits():
    for table in TABLES:
        for param in table.params:
            assert param.sensitive is (param.key == "code"), (table.key, param.key)
            assert (param.kind is Kind.DIGITS) is (param.key == "code")


def test_the_danger_rules_have_one_key_each():
    assert {k: BY_KEY[k].section for k in BY_KEY} == dict.fromkeys(BY_KEY, "codes")
    for key in ("technician_code", "master_code", "remote_code"):
        assert BY_KEY[key].count == 1
        assert BY_KEY[key].param("code").sensitive


def test_code_decoding():
    image = bytearray(21711)
    image[7103] = 1
    image[7104:7110] = b"000000"
    image[7110:7116] = b"12345\xff"
    image[7128 : 7128 + 9] = bytes([0, 0, 0]) + b"\xff" * 6
    image[7128 + 9 : 7128 + 18] = bytes([0, 0, 0]) + b"24680a"
    image[7128 + 18 : 7128 + 27] = bytes([0, 0, 0]) + b"246801"
    assert decode(BY_KEY["technician_code"], bytes(image))[0]["code"] == "000000"
    assert decode(BY_KEY["master_code"], bytes(image))[0]["code"] is None
    users = [u["code"] for u in decode(USERS, bytes(image))]
    assert users[:3] == ["", None, "246801"]


def test_an_undecodable_code_is_left_alone_on_write_back():
    image = bytearray(21711)
    image[7103] = 1
    image[7110:7116] = b"12345\xff"
    out = encode(BY_KEY["master_code"], bytes(image), {(0, "code"): None})
    assert out == bytes(image)


@pytest.mark.parametrize(
    "value", ["12345", "1234567", "12a456", "１２３４５６", " 12345", "²²²²²²"]
)
def test_a_code_must_be_six_ascii_digits(value):
    with pytest.raises(ValueError):
        encode(USERS, _image(1), {(0, "code"): value})


def test_only_a_user_code_can_be_empty():
    with pytest.raises(ValueError):
        encode(BY_KEY["technician_code"], _image(1), {(0, "code"): ""})
    assert encode(USERS, _image(1), {(0, "code"): ""})[7131:7137] == b"\xff" * 6


def test_authority_decides_which_parameters_apply():
    def applies(key, authority):
        return USERS.param(key).applies({"authority": authority})

    assert [applies("areas", a) for a in range(4)] == [True, True, True, False]
    assert [applies("exclusion", a) for a in range(4)] == [True, True, True, False]
    assert [applies("extraordinary_request", a) for a in range(4)] == [True, True, True, False]
    for key in ("quick_arm", "forced_arm", "double_disarm", "sms_on_arm_disarm", "patrol"):
        assert [applies(key, a) for a in range(4)] == [True, True, False, False]
    assert USERS.param("temporary").applies is None


def test_round_trip_on_synthetic_images():
    check_roundtrip(TABLES)


def test_round_trip_on_the_real_image():
    check_real_image(TABLES)


def test_user_code_in_four_digit_mode_reads_four_digits():
    image = bytearray(IMAGE_SIZE)
    image[7103] = 0  # bit 0 clear: 4 digits
    image[7128 + 3 : 7128 + 9] = b"123400"  # the vendor tool stores the code + "00"
    assert decode(USERS, bytes(image))[0]["code"] == "1234"


def test_four_digit_mode_stores_the_code_followed_by_two_zeros():
    technician = BY_KEY["technician_code"]
    image = bytearray(_image(0))
    image[7104:7110] = b"987600"
    assert decode(technician, bytes(image))[0]["code"] == "9876"
    out = encode(technician, bytes(image), {(0, "code"): "1111"})
    assert out[7104:7110] == b"111100"
    out = encode(USERS, _image(0), {(3, "code"): "4321"})
    assert out[7128 + 27 + 3 : 7128 + 27 + 9] == b"432100"
    assert decode(USERS, out)[3]["code"] == "4321"


@pytest.mark.parametrize(("mode", "value"), [(0, "123456"), (0, "123"), (1, "1234"), (1, "12345")])
def test_a_code_of_the_other_length_is_refused(mode, value):
    with pytest.raises(ValueError):
        encode(BY_KEY["master_code"], _image(mode), {(0, "code"): value})
    with pytest.raises(ValueError):
        encode(USERS, _image(mode), {(0, "code"): value})


def test_an_unset_user_code_is_empty_in_both_modes():
    for mode in (0, 1):
        image = bytearray(_image(mode))
        image[7131:7137] = b"\xff" * 6
        assert decode(USERS, bytes(image))[0]["code"] == ""
