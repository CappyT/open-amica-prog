import pytest
from test_communicator_support import (
    Case,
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
from open_amica_prog.sections.sms import SMS_EVENT_MESSAGES, SMS_SYSTEM_MESSAGE, TABLES

# Layout: 8 messages of 30 bytes from 6516, then the 48 byte system message at 6516 + 240 = 6756.
EVENT3 = 6516 + 3 * 30
SYSTEM = 6756

CASES: dict[str, list[Case]] = {
    "sms_event_messages": [
        case(3, "text", "Allarme furto", text_bytes(EVENT3, "Allarme furto", 30)),
        case(3, "text", "x" * 30, text_bytes(EVENT3, "x" * 30, 30)),
        case(3, "text", "", {EVENT3 + n: 0xFF for n in range(30)}, base={EVENT3: 0x41}),
    ],
    "sms_system_message": [
        case(0, "text", "Casa test", text_bytes(SYSTEM, "Casa test", 48)),
        case(0, "text", "y" * 48, text_bytes(SYSTEM, "y" * 48, 48)),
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
        ("sms_event_messages", 8, 1),
        ("sms_system_message", 1, 1),
    ]
    assert_metadata(TABLES)


def test_a_message_that_is_too_long_is_refused():
    image = bytes(21711)
    with pytest.raises(ValueError):
        encode(SMS_EVENT_MESSAGES, image, {(0, "text"): "x" * 31})
    with pytest.raises(ValueError):
        encode(SMS_SYSTEM_MESSAGE, image, {(0, "text"): "x" * 49})


def test_the_text_ends_at_a_zero_or_ff_byte():
    image = bytearray(21711)
    image[EVENT3 : EVENT3 + 4] = b"ab\x00c"
    assert decode(SMS_EVENT_MESSAGES, bytes(image))[3]["text"] == "ab"
    image[EVENT3 : EVENT3 + 4] = b"ab\xffc"
    assert decode(SMS_EVENT_MESSAGES, bytes(image))[3]["text"] == "ab"


def test_reencoding_every_decoded_value_is_identical():
    assert_reencode_is_identical(TABLES)


def test_real_image_roundtrip():
    assert_local_image_roundtrip(TABLES)


def test_reencoding_random_bytes_is_identical():
    assert_raw_bytes_roundtrip(TABLES)
