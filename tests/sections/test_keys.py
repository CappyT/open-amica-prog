import pytest
from test_bus_extra_support import assert_applies_return_booleans, synthetic_image
from test_communicator_support import (
    Case,
    assert_case,
    assert_every_param_has_a_case,
    assert_local_image_roundtrip,
    assert_metadata,
    assert_raw_bytes_roundtrip,
    case,
    case_id,
    cases_for,
    text_bytes,
)

from open_amica_prog.sections.keys import TABLES
from open_amica_prog.sections.model import Kind, decode, encode

# Hand-written layout. Key codes: 8 bytes at 10 + 8 * key. Inserter entries: 16 bytes per key from
# 10871, 2 bytes per inserter. Labels: 16 bytes per key from 11639. Key 5: code at 50, entries at
# 10871 + 80 = 10951, label at 11639 + 80 = 11719.
CODE5 = 50
E5 = 10951
LABEL5 = 11719
KEY = TABLES[0]


def _inserter_cases() -> list[Case]:
    cases: list[Case] = []
    for n in range(1, 9):
        e = E5 + 2 * (n - 1)
        cases += [
            case(5, f"inserter_{n}_type", 1, {e: 32}),
            case(5, f"inserter_{n}_partial", True, {e: 1}),
            case(5, f"inserter_{n}_forced_arm", True, {e: 2}),
            case(5, f"inserter_{n}_duress", True, {e: 4}),
            case(5, f"inserter_{n}_patrol", True, {e: 8}),
            case(5, f"inserter_{n}_areas", {2, 6}, {e + 1: 0x22}),
            case(5, f"inserter_{n}_command", 76, {e + 1: 76}),
            case(5, f"inserter_{n}_scenario", 10, {e + 1: 10}),
        ]
    return cases


CASES: dict[str, list[Case]] = {
    "keys": [
        case(
            5,
            "code",
            "0123456789ABCDEF",
            {CODE5 + n: v for n, v in enumerate(bytes.fromhex("0123456789ABCDEF"))},
        ),
        case(5, "code", "", {CODE5 + n: 0xFF for n in range(8)}, base={CODE5: 0x01}),
        case(5, "description", "Chiave prova", text_bytes(LABEL5, "Chiave prova", 16)),
        case(5, "sms_on_arm_disarm", True, {E5: 16}),
        case(5, "temporary", True, {E5 + 2: 16}),
        case(5, "inserter_3_type", 4, {E5 + 4: 0x80}),
        case(5, "inserter_3_type", 3, {E5 + 4: 0x6F}, base={E5 + 4: 0x0F}),
        *_inserter_cases(),
    ]
}


@pytest.mark.parametrize("item", cases_for(CASES), ids=case_id)
def test_a_change_touches_only_the_expected_bytes(item):
    table_key, c = item
    assert_case(KEY, c)


def test_every_parameter_has_a_byte_test():
    assert_every_param_has_a_case(TABLES, CASES)


def test_table_shape():
    assert [(t.key, t.count, len(t.params)) for t in TABLES] == [("keys", 48, 68)]
    assert_metadata(TABLES)


def test_the_code_is_sensitive_and_a_digits_parameter():
    code = KEY.param("code")
    assert code.sensitive and code.kind is Kind.DIGITS
    assert [p.key for p in KEY.params if p.sensitive] == ["code"]


def test_a_first_byte_of_ff_means_no_key():
    image = bytearray(21711)
    image[CODE5 : CODE5 + 8] = bytes.fromhex("FF11223344556677")
    assert decode(KEY, bytes(image))[5]["code"] == ""
    image[CODE5] = 0x00
    assert decode(KEY, bytes(image))[5]["code"] == "0011223344556677"


@pytest.mark.parametrize(
    "bad", ["FF11223344556677", "0123", "0123456789ABCDEG", "0123456789ABCDEF0"]
)
def test_a_bad_code_is_refused(bad):
    with pytest.raises(ValueError):
        encode(KEY, bytes(21711), {(5, "code"): bad})


def test_the_second_byte_of_an_entry_is_areas_command_or_scenario_by_type():
    image = bytearray(21711)
    image[E5 : E5 + 2] = bytes([3 << 5, 40])
    row = decode(KEY, bytes(image))[5]
    assert row["inserter_1_command"] == 40
    assert row["inserter_1_scenario"] == 40
    assert row["inserter_1_areas"] == frozenset({4, 6})
    assert [
        row["inserter_1_areas"] and KEY.param("inserter_1_areas").applies(row),
        KEY.param("inserter_1_command").applies(row),
        KEY.param("inserter_1_scenario").applies(row),
    ] == [False, True, False]
    row["inserter_1_type"] = 4
    assert KEY.param("inserter_1_scenario").applies(row)
    row["inserter_1_type"] = 2
    assert KEY.param("inserter_1_areas").applies(row)
    assert not KEY.param("inserter_1_duress").applies(row)


def test_the_flags_of_the_first_two_entries_are_key_flags():
    image = encode(KEY, bytes(21711), {(5, "sms_on_arm_disarm"): True, (5, "temporary"): True})
    assert image[E5] == 16 and image[E5 + 2] == 16
    assert all(image[E5 + n] == 0 for n in (1, 3, 4, 5))


def test_reencode_of_the_decoded_values_is_identical():
    for seed in range(8):
        image = synthetic_image(TABLES, seed)
        values = decode(KEY, image)
        changes = {(i, k): v for i, row in enumerate(values) for k, v in row.items()}
        assert encode(KEY, image, changes) == image, seed


def test_raw_bytes_roundtrip():
    assert_raw_bytes_roundtrip(TABLES)


def test_the_real_image_roundtrips():
    assert_local_image_roundtrip(TABLES)


def test_applies_does_not_raise():
    assert_applies_return_booleans(TABLES)
