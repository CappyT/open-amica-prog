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
)

from open_amica_prog.sections.bus_devices import TABLES
from open_amica_prog.sections.model import decode, encode

# Hand-written layout. The tamper bitmask starts at 10692, the bus fault bitmask at 10700 and the
# installed bitmask at 394. Family bytes: 1..2 input expanders, 3 output expanders, 4 power
# supplies, 6 sirens. Sirens: 10781, 2 bytes each. Power supplies: 10789, 2 bytes each. Input
# expander areas: 10853, output expander areas: 10867. Siren extras: 19090, 2 bytes each.
# Load outputs: 19162..19169, then 19170 manual only, 19171 power, 19172 shed delay, 19173 restore
# delay, 19174 alert, 19175 total power bits, 19176 auto restore bits.
S2 = 10785  # siren 2 record
X2 = 19094  # siren 2 extras
P3 = 10795  # power supply 3 record

CASES: dict[str, list[Case]] = {
    "sirens": [
        case(2, "installed", True, {400: 4}),
        case(2, "tamper_report", True, {10698: 4}),
        case(2, "bus_fault_report", True, {10706: 4}),
        case(2, "arm_signal", 3, {S2: 3}),
        case(2, "alarm_when_stay_armed", True, {S2: 4}),
        case(2, "tone", 5, {S2: 40}),
        case(2, "armed_state_signal", 2, {S2: 128}),
        case(2, "areas", {1, 8}, {S2 + 1: 0x81}),
        case(2, "tone_2", 6, {X2: 192}),
        case(2, "areas_2", {2}, {X2 + 1: 2}),
        case(2, "approach_regulation", 7, {X2: 7}),
        case(2, "alarm_memory_signal", True, {X2: 8}),
        case(2, "standby_signal", True, {X2: 16}),
        case(2, "tone", 0, {S2: 0x07}, base={S2: 0x3F}),
    ],
    "power_supplies": [
        case(3, "installed", True, {398: 8}),
        case(3, "tamper_report", True, {10696: 8}),
        case(3, "bus_fault_report", True, {10704: 8}),
        case(3, "arm_signal", True, {P3: 1}),
        case(3, "alarm_when_stay_armed", True, {P3: 2}),
        case(3, "areas", {3, 4}, {P3 + 1: 12}),
    ],
    "input_expanders": [
        case(9, "installed", True, {396: 2}),
        case(3, "installed", True, {395: 8}),
        case(9, "tamper_report", True, {10694: 2}),
        case(9, "bus_fault_report", True, {10702: 2}),
        case(9, "areas", {5}, {10862: 16}),
    ],
    "output_expanders": [
        case(2, "installed", True, {397: 4}),
        case(2, "tamper_report", True, {10695: 4}),
        case(2, "bus_fault_report", True, {10703: 4}),
        case(2, "areas", {1}, {10869: 1}),
    ],
    "load_control": [
        case(0, "power_limit", 150, {19171: 150}),
        case(0, "shed_delay", 45, {19172: 45}),
        case(0, "restore_delay", 30, {19173: 30}),
        case(0, "local_alert", True, {19174: 128}),
        case(0, "local_alert_duration", 20, {19174: 20}),
        case(0, "local_alert_duration", 20, {19174: 148}, base={19174: 128}),
    ],
    "load_priorities": [
        case(5, "load", 101, {19167: 101}),
        case(0, "load", 176, {19162: 176}),
        case(5, "manual_only", True, {19170: 32}),
        case(5, "count_in_total", True, {19175: 32}),
        case(5, "auto_restore", True, {19176: 32}),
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
        ("sirens", 4, 13),
        ("power_supplies", 4, 6),
        ("input_expanders", 14, 4),
        ("output_expanders", 4, 4),
        ("load_control", 1, 5),
        ("load_priorities", 8, 4),
    ]
    assert_metadata(TABLES)


@pytest.mark.parametrize("value", [65, 100, 177, 255])
def test_a_load_number_outside_the_valid_ranges_is_refused(value):
    with pytest.raises(ValueError):
        encode(BY_KEY["load_priorities"], bytes(21711), {(0, "load"): value})


@pytest.mark.parametrize("value", [0, 1, 64, 101, 176])
def test_a_load_number_in_the_valid_ranges_is_written_as_it_is(value):
    after = encode(BY_KEY["load_priorities"], bytes([9]) * 21711, {(2, "load"): value})
    assert after[19164] == value


def test_armed_state_mode_one_is_the_central_lamp_of_the_siren():
    from open_amica_prog.sections.bus_devices import ARMED_STATE_MODES

    assert "della centrale" not in ARMED_STATE_MODES[1].plain_it
    assert "centrale" in ARMED_STATE_MODES[1].label_it


def test_the_sirens_have_no_alarm_time():
    """The siren time of the danger rule lives in the general functions, not in a bus siren."""
    keys = {p.key for t in TABLES for p in t.params}
    assert not {k for k in keys if "duration" in k and "alert" not in k}


def test_reencode_of_the_decoded_values_is_identical():
    for seed in range(8):
        image = synthetic_image(TABLES, seed)
        for table in TABLES:
            values = decode(table, image)
            changes = {(i, k): v for i, row in enumerate(values) for k, v in row.items()}
            assert encode(table, image, changes) == image, (table.key, seed)


def test_raw_bytes_roundtrip():
    assert_raw_bytes_roundtrip(TABLES)


def test_the_real_image_roundtrips():
    assert_local_image_roundtrip(TABLES)


def test_applies_does_not_raise():
    assert_applies_return_booleans(TABLES)


@pytest.mark.parametrize("name", ["sirens", "input_expanders", "output_expanders"])
def test_installed_help_agrees_with_a_feminine_module(name):
    import tomllib
    from pathlib import Path

    path = Path(__file__).parents[2] / "src/open_amica_prog/helptext" / f"{name}.toml"
    text = tomllib.loads(path.read_text())["installed"]["it"]["what"]
    assert "è programmata" in text
