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

from open_amica_prog.sections.model import Kind, decode, encode
from open_amica_prog.sections.radio import TABLES

IMAGE_SIZE = 21711
BY_KEY = {t.key: t for t in TABLES}

# Hand-written layout, radio module at 12407:
#   receivers 4 x 2 (12407) | sensors 64 x 2 (12415) | remotes 32 x 8 (12543) |
#   actuators 32 x 6 (12799) | sensor codes 64 x 4 (12991) | remote codes 32 x 4 (13247) |
#   actuator codes 32 x 4 (13375) | actuator output labels 64 x 16 (13503) |
#   remote labels 32 x 16 (14527).
# Receiver family byte: 5 (tamper 10692 + 5, bus fault 10700 + 5, installed 394 + 5).
# radio_wt at 21005: one marker byte, then 5 bytes per entry from 21006: 64 sensors, 32 remotes,
# 32 actuators (first at 21006 + 5 * 96), 4 sirens (first at 21006 + 5 * 128), then 5 repeater
# codes of 4 bytes at 21666 and 5 repeater records of 5 bytes at 21686.
# Radio sirens: slots of 4 bytes from 18403, codes of 4 bytes from 18419.
# Actuator flags: modbus_ex 19098, 2 bytes each. Actuator outputs: modbus_aux_ex 19446, 5 bytes.

R2 = 12411  # receiver 2
S5, S5_CODE, W5 = 12425, 13011, 21031  # sensor 5: record, code, radio_wt
M3, M3_CODE, M3_LABEL = 12567, 13259, 14575  # remote 3
A4, A4_CODE, A4_EX, A4_WT = 12823, 13391, 19106, 21506  # actuator 4
W4_BYTE3 = 21509
A4_AUX = 19486  # output 1 voltage; output 2 at 19491
A4_LABEL = 13631  # output 1 label; output 2 at 13647
SIR1, SIR1_CODE, SIR1_WT = 18407, 18423, 21651  # radio siren 1
REP3_CODE, REP3 = 21678, 21701  # repeater 3

SENSOR_CASES = [
    case(
        5,
        "serial_code",
        "D0123456",
        dict(zip(range(S5_CODE, S5_CODE + 4), b"\xd0\x12\x34\x56", strict=True)),
    ),
    case(5, "serial_code", "", {S5_CODE + n: 0xFF for n in range(4)}, base={S5_CODE: 0xD0}),
    case(5, "receiver", 4, {S5 + 1: 4}),
    case(5, "supervision", True, {S5 + 1: 16}),
    case(5, "microwave_disabled", True, {S5 + 1: 32}),
    case(5, "microwave_disabled_when_disarmed", True, {S5 + 1: 64}),
    case(5, "inertial_disabled", True, {S5 + 1: 128}),
    case(5, "supervision_hours", 12, {S5: 12}),
    case(5, "missed_pings", 7, {S5: 7}),
    case(5, "ping_interval", 30, {W5: 30}),
    case(5, "repeater", True, {W5 + 4: 128}),
    case(5, "repeater_number", 3, {W5 + 2: 3}),
    case(5, "aux_zone", 40, {W5 + 1: 40}),
    case(5, "main_input", True, {W5 + 3: 4}),
    case(5, "aux_input", True, {W5 + 3: 2}),
    case(5, "velar_aux_input", True, {W5 + 4: 1}),
    case(5, "aux_pulses", 9, {W5 + 3: 0x90}),
    case(5, "led_always", True, {W5 + 3: 1}),
    case(5, "led_mode", 2, {W5 + 4: 4}),
    case(5, "led_mode", 1, {W5 + 4: 0x42}, base={W5 + 4: 0x44}),
    case(5, "shock_sensitivity", 3, {W5 + 3: 12}),
    case(5, "shock_pulses", 8, {W5 + 4: 7}),
    case(5, "shock_pulses", 1, {W5 + 4: 0x80}, base={W5 + 4: 0x82}),
    case(5, "ir_high", True, {W5 + 3: 1}),
    case(5, "tauro_ir_high", True, {W5 + 3: 2}),
    case(5, "ir_upper_high", True, {W5 + 3: 3}),
    case(5, "ir_upper_high", False, {W5 + 3: 0x0C}, base={W5 + 3: 0x0F}),
    case(5, "ir_lower_high", True, {W5 + 3: 12}),
    case(5, "ir_lower_high", False, {W5 + 3: 0x03}, base={W5 + 3: 0x0F}),
    case(5, "microwave_range", 9, {W5 + 3: 0x90}),
    case(5, "alarm_mode", 1, {W5 + 4: 1}),
    case(5, "sleep_time", 3, {W5 + 4: 48}),
    case(5, "tauro_sleep_time", 3, {W5 + 3: 12}),
    case(5, "buzzer", True, {W5 + 4: 8}),
    case(5, "mask", True, {W5 + 4: 64}),
]


def _remote_cases() -> list[Case]:
    cases = [
        case(
            3,
            "serial_code",
            "C0A1B2C3",
            dict(zip(range(M3_CODE, M3_CODE + 4), b"\xc0\xa1\xb2\xc3", strict=True)),
        ),
        case(3, "serial_code", "", {M3_CODE + n: 0xFF for n in range(4)}, base={M3_CODE: 0xC0}),
        case(3, "description", "Ingresso", text_bytes(M3_LABEL, "Ingresso", 16)),
        case(3, "sms_on_arm_disarm", True, {M3: 4}),
        case(3, "temporary", True, {M3: 8}),
    ]
    for n in range(1, 5):
        b = M3 + 2 * (n - 1)
        cases += [
            case(3, f"button_{n}_function", 8, {b: 0x80}),
            case(3, f"button_{n}_siren_signal", True, {b: 1}),
            case(3, f"button_{n}_robbery_siren", True, {b: 1}),
            case(3, f"button_{n}_forced_arm", True, {b: 2}),
            case(3, f"button_{n}_areas", {4}, {b + 1: 8}),
            case(3, f"button_{n}_command", 76, {b + 1: 76}),
            case(3, f"button_{n}_actuator_output", 64, {b + 1: 64}),
            case(3, f"button_{n}_scenario", 10, {b + 1: 10}),
        ]
    return cases


def _output_cases() -> list[Case]:
    cases: list[Case] = []
    for n, (rec, aux, label) in enumerate(
        [(A4, A4_AUX, A4_LABEL), (A4 + 3, A4_AUX + 5, A4_LABEL + 16)], start=1
    ):
        pre = f"out{n}_"
        cases += [
            case(4, pre + "command_type", 6, {rec + 1: 6}),
            case(4, pre + "load_type", 12, {rec + 1: 12}),
            case(4, pre + "pulse", True, {rec: 1}),
            case(4, pre + "clip", True, {rec: 2}),
            case(4, pre + "climate", True, {rec: 4}),
            case(4, pre + "event_mode", 1, {rec: 128}),
            case(4, pre + "duration", 240, {rec + 2: 240}),
            case(4, pre + "dimmable", True, {A4_EX + 1: (32 if n == 1 else 128)}, base={A4: 8}),
            case(4, pre + "remote_load_activation", True, {A4_EX + 1: (32 if n == 1 else 128)}),
            case(4, pre + "timed_by_zone", True, {A4_EX + 1: (1 if n == 1 else 2)}),
            case(4, pre + "voltage", 230, {aux: 230}),
            case(4, pre + "areas", {1, 8}, {aux + 1: 129}),
            case(4, pre + "description", "Luce sala", text_bytes(label, "Luce sala", 16)),
        ]
    return cases


ACTUATOR_CASES = [
    case(
        4,
        "serial_code",
        "5512ABCD",
        dict(zip(range(A4_CODE, A4_CODE + 4), b"\x55\x12\xab\xcd", strict=True)),
    ),
    case(4, "receiver", 3, {A4: 48}),
    case(4, "two_outputs", True, {A4: 8}),
    case(4, "ping_interval", 50, {A4_WT: 50}),
    case(4, "repeater_number", 4, {A4_WT + 2: 4}),
    case(4, "function", 2, {A4_EX: 32}),
    case(4, "function", 1, {A4_EX: 16}),
    case(4, "temperature_offset", 5, {A4_EX: 5}),
    case(4, "temperature_offset", -3, {A4_EX: 10}),
    case(4, "temperature_offset", -7, {A4_EX: 14}),
    case(4, "shutter_module", True, {A4_EX: 128}),
    case(4, "low_power", True, {A4_EX + 1: 0xA0}),
    case(4, "low_power", False, {A4_EX + 1: 0}, base={A4_EX + 1: 0xA0}),
    case(4, "dc", True, {A4_EX + 1: 0x50}),
    case(4, "dc", False, {A4_EX + 1: 0}, base={A4_EX + 1: 0x50}),
    case(4, "aux_keys", 1, {A4_EX + 1: 32}),
    case(4, "aux_zone_1", True, {A4_EX + 1: 4}),
    case(4, "pulse_zone_2", True, {A4_EX + 1: 8}),
    case(4, "aux_zone_2", True, {A4_EX + 1: 8}),
    # A one output actuator keeps the dimmable flag in its output record too.
    case(4, "out1_dimmable", True, {A4_EX + 1: 32, A4: 1}),
    case(4, "out2_dimmable", True, {A4_EX + 1: 128, A4 + 3: 1}),
    case(4, "out1_dimmable", False, {A4_EX + 1: 0, A4: 0}, base={A4_EX + 1: 32, A4: 1}),
]

CASES: dict[str, list[Case]] = {
    "radio_receivers": [
        case(2, "installed", True, {399: 4}),
        case(2, "tamper_report", True, {10697: 4}),
        case(2, "bus_fault_report", True, {10705: 4}),
        case(2, "blinding", 1, {R2: 1}),
        case(2, "channel", 3, {R2: 6}),
        case(2, "node", 9, {R2: 144}),
        case(2, "areas", {1, 2}, {R2 + 1: 3}),
    ],
    "radio_sensors": SENSOR_CASES,
    "radio_remotes": _remote_cases(),
    "radio_actuators": ACTUATOR_CASES + _output_cases(),
    "radio_sirens": [
        case(
            1,
            "serial_code",
            "B1070123",
            dict(zip(range(SIR1_CODE, SIR1_CODE + 4), b"\xb1\x07\x01\x23", strict=True)),
        ),
        case(1, "receiver", 3, {SIR1: 48}),
        case(1, "tone", 7, {SIR1: 7}),
        case(1, "tamper_report", True, {SIR1 + 1: 1}),
        case(1, "alarm_when_stay_armed", True, {SIR1 + 1: 2}),
        case(1, "armed_state_signal", 3, {SIR1 + 1: 12}),
        case(1, "supervision", True, {SIR1 + 1: 16}),
        case(1, "volume", 2, {SIR1 + 1: 64}),
        case(1, "volume_wt", 3, {SIR1_WT + 3: 3}),
        case(1, "supervision_hours", 15, {SIR1 + 2: 15}),
        case(1, "missed_pings", 9, {SIR1 + 2: 9}),
        case(1, "ping_interval", 99, {SIR1_WT: 99}),
        case(1, "repeater", True, {SIR1_WT + 3: 128}),
        case(1, "repeater_number", 5, {SIR1_WT + 2: 5}),
        case(1, "areas", {1, 2, 3}, {SIR1 + 3: 7}),
    ],
    "radio_repeaters": [
        case(
            3,
            "serial_code",
            "A1B2C3D4",
            dict(zip(range(REP3_CODE, REP3_CODE + 4), b"\xa1\xb2\xc3\xd4", strict=True)),
        ),
        case(3, "receiver", 4, {REP3: 4}),
        case(3, "supervision", True, {REP3: 64}),
        case(3, "tamper_report", True, {REP3: 128}),
    ],
}


@pytest.mark.parametrize("item", cases_for(CASES), ids=case_id)
def test_a_change_touches_only_the_expected_bytes(item):
    table_key, c = item
    assert_case(BY_KEY[table_key], c)


def test_every_parameter_has_a_byte_test():
    cases = {k: list(v) for k, v in CASES.items()}
    cases["radio_actuators"] += [
        case(4, f"out{n}_load_control", False, {}) for n in (1, 2)
    ]  # read only: tested below
    assert_every_param_has_a_case(TABLES, cases)


def test_table_shapes():
    assert [(t.key, t.count, len(t.params)) for t in TABLES] == [
        ("radio_receivers", 4, 7),
        ("radio_sensors", 64, 31),
        ("radio_remotes", 32, 36),
        ("radio_actuators", 32, 43),
        ("radio_sirens", 2, 16),
        ("radio_repeaters", 5, 4),
    ]
    assert_metadata(TABLES)


def test_only_the_remote_code_is_sensitive():
    assert [(t.key, p.key) for t in TABLES for p in t.params if p.sensitive] == [
        ("radio_remotes", "serial_code")
    ]
    assert BY_KEY["radio_remotes"].param("serial_code").kind is Kind.DIGITS


def _image(**bytes_at: int) -> bytes:
    image = bytearray(IMAGE_SIZE)
    for address, value in bytes_at.items():
        image[int(address[1:])] = value
    return bytes(image)


def _with(image: bytes, data: dict[int, bytes]) -> bytes:
    buf = bytearray(image)
    for address, raw in data.items():
        buf[address : address + len(raw)] = raw
    return bytes(buf)


@pytest.mark.parametrize(
    ("code", "model"),
    [
        ("D0000001", 0),
        ("D1000001", 1),
        ("D2000001", 3),
        ("D9000001", 0),
        ("E0000001", 4),
        ("E1000001", 5),
        ("E2000001", 2),
        ("E7000001", 2),
        ("C0000001", 254),
        ("FE000001", 255),
    ],
)
def test_the_sensor_model_follows_from_the_code(code, model):
    image = _with(bytes(IMAGE_SIZE), {S5_CODE: bytes.fromhex(code)})
    assert decode(BY_KEY["radio_sensors"], image)[5]["model"] == model


def test_an_empty_sensor_slot_has_no_model():
    table = BY_KEY["radio_sensors"]
    for first in (0x00, 0xFF):
        image = _with(bytes(IMAGE_SIZE), {S5_CODE: bytes([first, 1, 2, 3])})
        assert decode(table, image)[5]["model"] == 255


def test_the_model_cannot_be_written():
    with pytest.raises(ValueError):
        encode(BY_KEY["radio_sensors"], bytes(IMAGE_SIZE), {(0, "model"): 1})


def _applying(table, row) -> set[str]:
    return {p.key for p in table.params if p.applies is not None and p.applies(row)}


def test_the_sensor_model_chooses_the_meaning_of_the_radio_wt_bytes():
    table = BY_KEY["radio_sensors"]
    expected = {
        "D0": {"main_input", "aux_input", "aux_pulses", "led_always", "aux_zone"},
        "D1": {
            "aux_input",
            "aux_pulses",
            "led_always",
            "aux_zone",
            "shock_sensitivity",
            "shock_pulses",
        },
        "D2": {"led_always", "tauro_ir_high", "tauro_sleep_time"},
        "E0": {
            "ir_upper_high",
            "ir_lower_high",
            "microwave_range",
            "alarm_mode",
            "sleep_time",
            "led_mode",
            "mask",
            "buzzer",
        },
        "E1": {
            "ir_upper_high",
            "ir_lower_high",
            "microwave_range",
            "alarm_mode",
            "sleep_time",
            "led_mode",
            "mask",
        },
        "E2": {
            "velar_aux_input",
            "aux_pulses",
            "ir_high",
            "led_mode",
            "sleep_time",
            "mask",
            "aux_zone",
        },
    }
    common = {"missed_pings", "ping_interval", "repeater"}
    for prefix, keys in expected.items():
        image = _with(bytes(IMAGE_SIZE), {S5_CODE: bytes.fromhex(prefix + "000001")})
        assert _applying(table, decode(table, image)[5]) == keys | common, prefix
    unknown = _with(bytes(IMAGE_SIZE), {S5_CODE: bytes.fromhex("C0000001")})
    assert _applying(table, decode(table, unknown)[5]) == {"supervision_hours"}


def test_the_repeater_number_applies_when_the_repeater_is_used():
    table = BY_KEY["radio_sensors"]
    image = _with(bytes(IMAGE_SIZE), {S5_CODE: bytes.fromhex("D0000001")})
    assert "repeater_number" not in _applying(table, decode(table, image)[5])
    image = encode(table, image, {(5, "repeater"): True})
    assert "repeater_number" in _applying(table, decode(table, image)[5])


def test_the_shock_pulses_are_stored_minus_one():
    table = BY_KEY["radio_sensors"]
    image = _with(bytes(IMAGE_SIZE), {W5 + 4: b"\x82"})
    assert decode(table, image)[5]["shock_pulses"] == 3
    assert decode(table, image)[5]["repeater"] is True


def test_the_remote_function_chooses_the_meaning_of_the_second_byte():
    table = BY_KEY["radio_remotes"]
    expected = {
        1: {"button_1_siren_signal", "button_1_forced_arm", "button_1_areas"},
        2: {"button_1_siren_signal", "button_1_areas"},
        4: {"button_1_areas"},
        5: {"button_1_command"},
        6: {"button_1_actuator_output"},
        7: {"button_1_scenario"},
        8: {"button_1_robbery_siren", "button_1_areas"},
        0: set(),
    }
    for function, keys in expected.items():
        image = _with(bytes(IMAGE_SIZE), {M3: bytes([function << 4, 5])})
        row = decode(table, image)[3]
        assert {k for k in _applying(table, row) if k.startswith("button_1_")} == keys
        assert row["button_1_command"] == row["button_1_scenario"] == 5


def test_the_siren_flag_and_the_robbery_flag_share_a_bit():
    table = BY_KEY["radio_remotes"]
    image = encode(table, bytes(IMAGE_SIZE), {(3, "button_2_robbery_siren"): True})
    assert decode(table, image)[3]["button_2_siren_signal"] is True


@pytest.mark.parametrize(
    ("raw", "offset"), [(0, 0), (7, 7), (8, -1), (14, -7), (15, 0), (3, 3), (12, -5)]
)
def test_the_temperature_offset_is_a_sign_and_magnitude_nibble(raw, offset):
    table = BY_KEY["radio_actuators"]
    image = _with(bytes(IMAGE_SIZE), {A4_EX: bytes([0x20 | raw])})
    assert decode(table, image)[4]["temperature_offset"] == offset
    assert decode(table, image)[4]["function"] == 2


def test_a_temperature_offset_out_of_range_is_refused():
    table = BY_KEY["radio_actuators"]
    for bad in (-8, 8):
        with pytest.raises(ValueError):
            encode(table, bytes(IMAGE_SIZE), {(4, "temperature_offset"): bad})


@pytest.mark.parametrize(
    ("code", "first", "model"),
    [
        ("00000000", 0x00, 0),  # no code and no receiver: radio, one output
        ("00000000", 0x10, 0),  # receiver 1, one output
        ("00000000", 0x18, 1),  # receiver 1, two outputs
        ("51000001", 0x00, 14),
        ("52000001", 0x00, 13),
        ("53000001", 0x00, 13),
        ("54000001", 0x00, 20),
        ("55000001", 0x00, 3),
        ("56000001", 0x00, 8),
        ("57000001", 0x00, 5),
        ("58000001", 0x00, 10),
        ("59000001", 0x00, 11),
        ("61000001", 0x00, 15),
        ("65000001", 0x00, 2),
        ("69000001", 0x00, 12),
        ("70000001", 0x00, 16),
        ("71000001", 0x00, 17),
        ("72000001", 0x00, 18),
        ("73000001", 0x00, 19),
        ("76000001", 0x00, 9),
        ("50000001", 0x00, 3),  # a code without a known model keeps the default model
        ("A0000001", 0x10, 21),
        ("A1000001", 0x10, 22),
        ("A1000001", 0x00, 3),  # an A code with no receiver is not a radio model
    ],
)
def test_the_actuator_model_follows_from_the_code_and_the_receiver(code, first, model):
    raw = bytes.fromhex(code) if code != "00000000" else b"\xff\xff\xff\xff"
    image = _with(bytes(IMAGE_SIZE), {A4_CODE: raw, A4: bytes([first])})
    assert decode(BY_KEY["radio_actuators"], image)[4]["model"] == model


def test_the_dimmable_flag_of_a_two_output_actuator_leaves_the_output_record_alone():
    table = BY_KEY["radio_actuators"]
    image = _with(bytes(IMAGE_SIZE), {A4: b"\x08"})
    after = encode(table, image, {(4, "out1_dimmable"): True})
    assert after[A4] == 8 and after[A4_EX + 1] == 32


def test_the_load_type_and_the_command_type_read_the_same_byte():
    table = BY_KEY["radio_actuators"]
    image = _with(bytes(IMAGE_SIZE), {A4 + 1: b"\x09"})
    row = decode(table, image)[4]
    assert row["out1_command_type"] == row["out1_load_type"] == 9
    assert table.param("out1_command_type").applies(row)
    assert not table.param("out1_load_type").applies(row)
    row = decode(table, _with(image, {W4_BYTE3: b"\x01"}))[4]
    assert table.param("out1_load_type").applies(row)
    assert not table.param("out1_command_type").applies(row)


def test_the_bit_five_of_the_actuator_flags_has_one_meaning_for_each_model():
    table = BY_KEY["radio_actuators"]
    image = _with(bytes(IMAGE_SIZE), {A4_EX + 1: b"\x20", A4_CODE: bytes.fromhex("52000001")})
    row = decode(table, image)[4]
    assert row["out1_remote_load_activation"] and row["out1_dimmable"] and row["low_power"]
    assert row["aux_keys"] == 1
    assert _applying(table, row) >= {"out1_remote_load_activation"}
    assert "out1_dimmable" not in _applying(table, row)


@pytest.mark.parametrize(
    ("code", "model"),
    [
        ("B1000001", 0),
        ("B0000001", 1),
        ("B5000001", 2),
        ("FE000001", 255),
        ("A0000001", 254),
        ("E0000001", 254),
        ("F1000001", 254),
    ],
)
def test_the_radio_siren_model_follows_from_the_code(code, model):
    image = _with(bytes(IMAGE_SIZE), {SIR1_CODE: bytes.fromhex(code)})
    assert decode(BY_KEY["radio_sirens"], image)[1]["model"] == model


def test_the_radio_siren_byte_two_is_a_time_or_a_ping_count_by_model():
    table = BY_KEY["radio_sirens"]
    for code, keys in (("B1000001", {"missed_pings"}), ("B5000001", {"supervision_hours"})):
        image = _with(bytes(IMAGE_SIZE), {SIR1_CODE: bytes.fromhex(code), SIR1 + 2: b"\x09"})
        row = decode(table, image)[1]
        assert keys <= _applying(table, row)
        assert row["supervision_hours"] == row["missed_pings"] == 9
        other = {"missed_pings", "supervision_hours"} - keys
        assert not other & _applying(table, row)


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


def test_applies_returns_booleans():
    assert_applies_return_booleans(TABLES)


def test_low_power_is_read_from_bit_five_and_written_to_bits_five_and_seven():
    table = BY_KEY["radio_actuators"]
    image = _with(bytes(IMAGE_SIZE), {A4_CODE: bytes.fromhex("58000001"), A4_EX: b"\x10"})
    after = encode(table, image, {(4, "low_power"): True})
    assert after[A4_EX + 1] == 0xA0
    assert decode(table, after)[4]["low_power"] is True
    assert decode(table, _with(image, {A4_EX + 1: b"\x20"}))[4]["low_power"] is True
    assert decode(table, _with(image, {A4_EX + 1: b"\x80"}))[4]["low_power"] is False


def test_dimmable_does_not_apply_to_a_shutter_function():
    table = BY_KEY["radio_actuators"]
    image = _with(
        bytes(IMAGE_SIZE),
        {A4_CODE: bytes.fromhex("58000001"), A4_EX: b"\x10", A4_EX + 1: b"\xa0"},
    )
    row = decode(table, image)[4]
    assert row["low_power"]
    assert not {"out1_dimmable", "out2_dimmable"} & _applying(table, row)
    assert "low_power" in _applying(table, row)


@pytest.mark.parametrize(
    ("code", "dimmable"),
    [("58000001", True), ("59000001", True), ("69000001", True), ("54000001", True)]
    + [("55000001", False), ("52000001", False), ("70000001", False), ("65000001", False)],
)
def test_dimmable_applies_only_to_the_dimmer_and_din_models(code, dimmable):
    table = BY_KEY["radio_actuators"]
    image = _with(bytes(IMAGE_SIZE), {A4_CODE: bytes.fromhex(code), A4: b"\x08"})
    row = decode(table, image)[4]
    assert ({"out1_dimmable", "out2_dimmable"} <= _applying(table, row)) is dimmable


def test_dc_is_one_actuator_flag_written_to_bits_four_and_six():
    table = BY_KEY["radio_actuators"]
    image = _with(bytes(IMAGE_SIZE), {A4_CODE: bytes.fromhex("58000001"), A4: b"\x08"})
    after = encode(table, image, {(4, "dc"): True})
    assert after[A4_EX + 1] == 0x50
    assert decode(table, after)[4]["dc"] is True
    assert "dc" in _applying(table, decode(table, image)[4])
    assert "out1_dc" not in {p.key for p in table.params}
    plain = _with(bytes(IMAGE_SIZE), {A4_CODE: bytes.fromhex("55000001")})
    assert "dc" not in _applying(table, decode(table, plain)[4])


@pytest.mark.parametrize("n", [1, 2])
def test_the_load_control_flag_is_read_only(n):
    table = BY_KEY["radio_actuators"]
    key = f"out{n}_load_control"
    image = _with(bytes(IMAGE_SIZE), {W4_BYTE3: bytes([1 << (n - 1)])})
    assert decode(table, image)[4][key] is True
    assert encode(table, image, {(4, key): True}) == image
    with pytest.raises(ValueError):
        encode(table, image, {(4, key): False})
    with pytest.raises(ValueError):
        encode(table, bytes(IMAGE_SIZE), {(4, key): True})


def test_the_function_applies_only_to_the_dimmer_din_and_load_models():
    table = BY_KEY["radio_actuators"]
    applying = {}
    for code in ("58000001", "59000001", "69000001", "54000001", "52000001", "61000001"):
        image = _with(bytes(IMAGE_SIZE), {A4_CODE: bytes.fromhex(code)})
        applying[code] = "function" in _applying(table, decode(table, image)[4])
    assert all(applying.values())
    for code in ("55000001", "70000001", "71000001", "72000001", "56000001", "65000001"):
        image = _with(bytes(IMAGE_SIZE), {A4_CODE: bytes.fromhex(code)})
        assert "function" not in _applying(table, decode(table, image)[4]), code


def test_a_function_derived_from_the_model_cannot_be_written():
    table = BY_KEY["radio_actuators"]
    for bad in (3, 4, 5):
        with pytest.raises(ValueError):
            encode(table, bytes(IMAGE_SIZE), {(4, "function"): bad})
    image = _with(bytes(IMAGE_SIZE), {A4_CODE: bytes.fromhex("70000001"), A4_EX: b"\x30"})
    assert decode(table, image)[4]["function"] == 3


def test_the_pro_siren_repeater_flag_is_bit_seven_of_byte_three():
    table = BY_KEY["radio_sirens"]
    image = _with(bytes(IMAGE_SIZE), {SIR1_CODE: bytes.fromhex("B1000001")})
    after = encode(table, image, {(1, "repeater"): True})
    assert after[SIR1_WT + 3] == 128
    row = decode(table, after)[1]
    assert row["repeater"] is True and "repeater" in _applying(table, row)
    plain = _with(bytes(IMAGE_SIZE), {SIR1_CODE: bytes.fromhex("B5000001")})
    assert "repeater" not in _applying(table, decode(table, plain)[1])


@pytest.mark.parametrize("code", ["E0000001", "F1000001"])
def test_a_radio_siren_code_outside_b_and_fe_is_unknown(code):
    image = _with(bytes(IMAGE_SIZE), {SIR1_CODE: bytes.fromhex(code)})
    assert decode(BY_KEY["radio_sirens"], image)[1]["model"] == 254


def test_armed_state_mode_one_is_the_central_lamp_of_the_siren():
    from open_amica_prog.sections.radio import ARMED_STATES

    assert "della centrale" not in ARMED_STATES[1].plain_it
    assert "centrale" in ARMED_STATES[1].label_it
