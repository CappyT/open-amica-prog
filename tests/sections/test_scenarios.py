import pytest
from test_zones_support import (
    IMAGE_SIZE,
    assert_cases_cover,
    changed_bytes,
    check_roundtrip,
    check_values_read_back,
    panel_image,
    random_image,
)

from open_amica_prog.image.segments import section
from open_amica_prog.sections.model import decode
from open_amica_prog.sections.scenarios import (
    ACTIONS_TABLE,
    SCENARIOS_TABLE,
    TABLES,
    scenario_actions,
)

S1 = 16553  # scenario 1 (0-based): 16471 + 82
A18 = 16565  # action 2 of scenario 1: element 18, 16553 + 2 + 2 * 5
NAME1 = 17307  # 16471 + 820 + 16

SCENARIO_CASES = [
    ("enabled", True, 0x00, {S1: 0x02}),
    ("enabled", False, 0xFF, {S1: 0xFD}),
    ("require_code", True, 0x00, {S1: 0x01}),
    ("type", 1, 0x00, {S1: 0x10}),
    ("type", 0, 0xFF, {S1: 0x0F}),
    ("icon", 30, 0x00, {S1 + 1: 0x1E}),
]

# (key, value, fill, {offset: expected byte}) for element 18, from the vendor layout.
ACTION_CASES = [
    ("type", 11, 0x00, {A18: 0x0B}),
    ("type", 0, 0xFF, {A18: 0xE0}),
    ("forced", True, 0x00, {A18: 0x40}),
    ("stay", True, 0x00, {A18: 0x80}),
    ("areas", {1, 8}, 0x00, {A18 + 1: 0x81}),
    ("zone", 199, 0x00, {A18 + 1: 0xC7}),
    ("zone", 1, 0xFF, {A18 + 1: 0x01, A18 + 2: 0x00}),
    ("delay", 240, 0x00, {A18 + 1: 0xF0}),
    ("scenario", 10, 0x00, {A18 + 1: 0x0A}),
    ("output", 76, 0x00, {A18 + 1: 0x4C}),
    ("radio_activator", 32, 0x00, {A18 + 2: 0x20}),
    ("radio_button", 2, 0x00, {A18 + 3: 0x02}),
    ("dimmer", 7, 0x00, {A18 + 4: 0x07}),
    ("duration", 240, 0x00, {A18 + 4: 0xF0}),
]


def test_the_cases_cover_every_stored_param():
    assert_cases_cover(SCENARIOS_TABLE, SCENARIO_CASES, extra={"name"})
    assert_cases_cover(ACTIONS_TABLE, ACTION_CASES)


@pytest.mark.parametrize(("key", "value", "fill", "expected"), SCENARIO_CASES)
def test_a_scenario_change_touches_only_its_bytes(key, value, fill, expected):
    assert changed_bytes(SCENARIOS_TABLE, fill, 1, key, value) == expected


@pytest.mark.parametrize(("key", "value", "fill", "expected"), ACTION_CASES)
def test_an_action_change_touches_only_its_bytes(key, value, fill, expected):
    assert changed_bytes(ACTIONS_TABLE, fill, 18, key, value) == expected


def test_the_name_is_16_bytes_padded_with_ff():
    got = changed_bytes(SCENARIOS_TABLE, 0x00, 1, "name", "Night")
    assert got == {NAME1 + n: b for n, b in enumerate(b"Night" + b"\xff" * 11)}


def test_layout_matches_the_section():
    sec = section("scenarios")
    assert (sec.address, sec.length) == (16471, 1080)
    assert 16471 + 10 * 82 + 10 * 16 == 17451  # the digital transmission codes follow


def _image(*scenarios):
    """Build the scenario bytes from the layout: [(flags byte, icon, [action bytes])]."""
    image = bytearray(IMAGE_SIZE)
    for n, (flags, icon, actions) in enumerate(scenarios):
        base = 16471 + 82 * n
        image[base : base + 2] = bytes([flags, icon])
        for a, action in enumerate(actions):
            start = base + 2 + 5 * a
            image[start : start + 5] = bytes(action) + bytes(5 - len(action))
    return bytes(image)


ALL = frozenset(range(1, 9))


def test_a_scenario_reads_as_arm_areas_forced():
    image = _image((0x02, 0, [[0x41, 0xFF]]))
    assert scenario_actions(image, 0) == [
        {
            "type": 1,
            "forced": True,
            "stay": False,
            "areas": ALL,
            "zone": 0xFF,
            "delay": 255,
            "scenario": 255,
            "output": 255,
            "radio_activator": 0,
            "radio_button": 0,
            "dimmer": 0,
            "duration": 0,
        }
    ]
    values = decode(SCENARIOS_TABLE, image)[0]
    assert values["enabled"] is True
    assert values["require_code"] is False
    assert values["type"] == 0


def test_a_scenario_reads_as_disarm_with_code():
    image = _image((0x03, 4, [[0x02, 0xFF]]))
    (action,) = scenario_actions(image, 0)
    assert (action["type"], action["areas"], action["forced"]) == (2, ALL, False)
    values = decode(SCENARIOS_TABLE, image)[0]
    assert (values["require_code"], values["enabled"], values["icon"]) == (True, True, 4)


def test_a_scenario_arms_a_subset_and_skips_empty_slots():
    image = _image((0x02, 0, [[0x00], [0x41, 0b0101_1111], [0x00], [0x02, 0x01]]))
    first, second = scenario_actions(image, 0)
    assert first["areas"] == frozenset({1, 2, 3, 4, 5, 7})
    assert first["forced"] is True
    assert second["areas"] == frozenset({1})
    assert scenario_actions(image, 1) == []


def _applies(action, key):
    return ACTIONS_TABLE.param(key).applies(action)


def test_the_four_argument_bytes_follow_the_action_type():
    image = _image(
        (
            0x02,
            0,
            [
                [0x03, 12],  # command on, output 12
                [0x03, 0, 5, 2, 6],  # command on, radio activator 5 button 2, dimmer 6
                [0x0B, 0, 3, 1, 90],  # timed command on, radio activator 3 button 1, 90 s
                [0x05, 0xC7, 0x00],  # bypass on, zone 199
                [0x09, 30],  # delay 30
                [0x0A, 4],  # scenario 4
            ],
        )
    )
    on, radio, timed, bypass, delay, scenario = scenario_actions(image, 0)
    assert on["output"] == 12
    assert _applies(on, "output") and not _applies(on, "radio_activator")
    assert not _applies(on, "dimmer")
    assert (radio["radio_activator"], radio["radio_button"], radio["dimmer"]) == (5, 2, 6)
    assert _applies(radio, "radio_activator") and _applies(radio, "dimmer")
    assert not _applies(radio, "duration")
    assert (timed["radio_activator"], timed["duration"]) == (3, 90)
    assert _applies(timed, "duration") and not _applies(timed, "dimmer")
    assert bypass["zone"] == 199 and _applies(bypass, "zone")
    assert delay["delay"] == 30 and _applies(delay, "delay")
    assert scenario["scenario"] == 4 and _applies(scenario, "scenario")
    assert not _applies(scenario, "areas")


def test_the_arg_bytes_are_shared_between_params():
    image = _image((0x02, 0, [[0x01, 0x85]]))
    (action,) = scenario_actions(image, 0)
    assert action["areas"] == frozenset({1, 3, 8})
    assert action["output"] == 0x85
    assert action["zone"] == 0x85
    assert action["delay"] == 0x85
    assert not _applies(action, "output")


def test_a_scenario_that_does_not_exist_is_refused():
    with pytest.raises(IndexError):
        scenario_actions(bytes(IMAGE_SIZE), 10)


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
@pytest.mark.parametrize("seed", range(3))
def test_decode_then_encode_is_byte_identical_on_a_random_image(table, seed):
    assert check_roundtrip(table, random_image(seed)) > 20


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
def test_accepted_values_read_back(table):
    image = random_image(9)
    for index in (0, 1, table.count - 1):
        check_values_read_back(table, image, index)


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
def test_roundtrip_on_the_real_image(table):
    check_roundtrip(table, panel_image())


def test_forced_and_stay_apply_only_to_an_arm_action():
    # The vendor screen shows the two flags only for the arm action (column bInserim).
    actions = next(t for t in TABLES if t.key == "scenario_actions")
    for key in ("forced", "stay"):
        applies = actions.param(key).applies
        assert applies({"type": 1})
        assert not applies({"type": 2})
