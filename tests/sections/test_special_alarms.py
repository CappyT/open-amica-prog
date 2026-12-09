import pytest
from test_codes_support import check_change, check_real_image, check_roundtrip

from open_amica_prog.image.segments import section
from open_amica_prog.sections.model import decode
from open_amica_prog.sections.special_alarms import ALARMS, TABLES

TABLE = TABLES[0]

# Element i: flags at 6081 + 2 * i, delay at 6082 + 2 * i. The section ends at 6099.
FLAGS = {0: 6081, 3: 6087, 8: 6097}


@pytest.mark.parametrize("index", FLAGS)
@pytest.mark.parametrize(
    ("key", "mask"), [("voice_call", 0x01), ("sms", 0x02), ("local_signal", 0x04)]
)
def test_each_flag_is_one_bit_of_the_first_byte(index, key, mask):
    check_change(TABLE, index, key, True, {FLAGS[index]: (mask, mask)})
    check_change(TABLE, index, key, False, {FLAGS[index]: (mask, 0)})


@pytest.mark.parametrize("index", FLAGS)
def test_delay_is_the_second_byte(index):
    check_change(TABLE, index, "delay", 0x2A, {FLAGS[index] + 1: (0xFF, 0x2A)})


def test_the_table_fits_the_section():
    sec = section("special_alarms")
    assert (TABLE.count, len(TABLE.params)) == (9, 4)
    assert FLAGS[8] + 2 == sec.end
    assert sec.address == 6081


def test_alarm_identities_follow_the_element_order():
    assert [a.key for a in ALARMS] == [
        "tamper",
        "low_battery",
        "mains_loss",
        "robbery",
        "duress",
        "phone_line_loss",
        "general_fault",
        "mains_return",
        "gsm_fault",
    ]
    assert len(ALARMS) == TABLE.count


def test_vendor_columns_per_alarm():
    by_key = {a.key: a for a in ALARMS}
    assert [k for k, a in by_key.items() if a.signal == "siren"] == ["tamper"]
    assert [k for k, a in by_key.items() if a.signal == "beep"] == [
        "low_battery",
        "mains_loss",
        "phone_line_loss",
        "gsm_fault",
    ]
    assert [k for k, a in by_key.items() if not a.has_sms] == ["gsm_fault"]
    assert [k for k, a in by_key.items() if a.delay_max is None] == [
        "tamper",
        "low_battery",
        "general_fault",
    ]
    assert {k: a.delay_unit for k, a in by_key.items() if a.delay_unit == "min"} == {
        "mains_loss": "min",
        "gsm_fault": "min",
    }


def test_decode_of_a_known_layout():
    image = bytearray(21711)
    image[6081 + 2 * 2 : 6081 + 2 * 2 + 2] = bytes([0b101, 30])
    values = decode(TABLE, bytes(image))[2]
    assert values == {"voice_call": True, "sms": False, "local_signal": True, "delay": 30}


def test_round_trip_on_synthetic_images():
    check_roundtrip(TABLES)


def test_round_trip_on_the_real_image():
    check_real_image(TABLES)
