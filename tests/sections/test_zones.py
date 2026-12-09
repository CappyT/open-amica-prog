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

from open_amica_prog.image.segments import EXTRA_SEGMENTS, section
from open_amica_prog.sections import zones
from open_amica_prog.sections.model import Kind, decode, encode
from open_amica_prog.sections.zones import SRC_BUS, SRC_BUS_AUX, SRC_RADIO, ZONES_TABLE

TABLE = ZONES_TABLE
Z2 = 424  # zone 2 (0-based): 402 + 2 * 11
NAME2 = 2801  # 2769 + 2 * 16
AUX2 = 19768  # 19766 + 2
EOL2 = 19967  # 19766 + 199 + 2

# (key, value, fill byte of the image, {offset: expected byte}), written from the vendor layout.
CASES = [
    ("zone_type", 13, 0x00, {Z2 + 4: 0x0D}),
    ("zone_type", 0, 0xFF, {Z2 + 4: 0xF0}),
    ("delay_set", 3, 0x00, {Z2 + 4: 0x30}),
    ("delay_set", 1, 0xFF, {Z2 + 4: 0x1F}),
    ("scenario", 10, 0x00, {Z2 + 4: 0x90}),
    ("scenario", 1, 0xFF, {Z2 + 4: 0x0F}),
    ("areas", {1, 8}, 0x00, {Z2 + 10: 0x81}),
    ("areas", set(), 0xFF, {Z2 + 10: 0x00}),
    ("siren", True, 0x00, {Z2 + 5: 0x08}),
    ("siren", False, 0xFF, {Z2 + 5: 0xF7}),
    ("bypassable", True, 0x00, {Z2 + 5: 0x04}),
    ("line_termination", 5, 0x00, {Z2 + 7: 0x50}),
    ("line_termination", 0, 0xFF, {Z2 + 7: 0x0F}),
    ("radio_tamper", 2, 0x00, {Z2 + 7: 0x20}),
    ("software_zone", 64, 0x00, {Z2 + 8: 0x40}),
    ("software_zone", 0, 0xFF, {Z2 + 8: 0x00, Z2 + 9: 0x00}),
    ("count_pulses", True, 0x00, {Z2 + 5: 0x02}),
    ("blinding", True, 0x00, {Z2 + 5: 0x02}),
    ("blinding", False, 0xFF, {Z2 + 5: 0xFD}),
    ("pulse_count", 30, 0x00, {Z2 + 2: 0x1E}),
    ("inertial", True, 0x00, {Z2 + 6: 0x40}),
    ("inertial_level", 10, 0x00, {Z2 + 2: 0x0A}),
    ("open_duration", 30, 0x00, {Z2 + 3: 0x1E}),
    ("common_areas", True, 0x00, {Z2 + 5: 0x01}),
    ("sms_on_arm", True, 0x00, {Z2 + 5: 0x01}),
    ("auto_exclusion", 15, 0x00, {Z2 + 7: 0x0F}),
    ("forced_arming", True, 0x00, {Z2 + 5: 0x20}),
    ("permanent_forced_arming", True, 0x00, {Z2 + 5: 0x40}),
    ("beep", True, 0x00, {Z2 + 5: 0x10}),
    ("test", True, 0x00, {Z2 + 5: 0x80}),
    ("test_tamper", True, 0x00, {Z2 + 6: 0x01}),
    ("archive_prealarm", True, 0x00, {Z2 + 6: 0x02}),
    ("archive_restore", True, 0x00, {Z2 + 6: 0x04}),
    ("archive_prealarm_restore", True, 0x00, {Z2 + 6: 0x08}),
    ("chime_audio", True, 0x00, {Z2 + 6: 0x10}),
    ("test_blinding", True, 0x00, {Z2 + 6: 0x20}),
    ("timed_output_disarmed", True, 0x00, {Z2 + 6: 0x80}),
    ("voice_event", 8, 0x00, {Z2 + 0: 0x08}),
    ("sms_event", 8, 0x00, {Z2 + 1: 0x08}),
    ("timed_output_armed", True, 0x00, {AUX2: 0x01}),
    ("timed_output_armed", False, 0xFF, {AUX2: 0xFE}),
    ("eol_type", 2, 0x00, {AUX2: 0x40}),
    ("eol_type", 0, 0xFF, {AUX2: 0x1F}),
    ("eol_custom", 7, 0x00, {EOL2: 0x3C}),
    ("eol_custom", 15, 0x00, {EOL2: 0xFF}),
]


def test_the_cases_cover_every_stored_param():
    assert_cases_cover(TABLE, CASES, extra={"name", "input_source"})


@pytest.mark.parametrize(("key", "value", "fill", "expected"), CASES)
def test_a_change_touches_only_its_bytes(key, value, fill, expected):
    got = changed_bytes(TABLE, fill, 2, key, value)
    assert got == expected


def test_the_name_is_16_bytes_padded_with_ff():
    got = changed_bytes(TABLE, 0x00, 2, "name", "Door")
    assert got == {NAME2 + n: b for n, b in enumerate(b"Door" + b"\xff" * 12)}


def test_layout_matches_the_section_and_the_extra_segments():
    sec = section("zones")
    assert (sec.address, sec.length) == (402, 5679)
    assert 402 + 199 * 11 == 2591  # AND groups
    assert 2769 + 199 * 16 == 5953  # area labels
    assert sec.end == 5953 + 8 * 16
    extras = {s.key: s for s in EXTRA_SEGMENTS}
    assert (extras["zone_aux"].address, extras["zone_aux"].length) == (19766, 398)
    assert (extras["sensor_bus"].address, extras["sensor_bus"].length) == (19190, 256)
    assert zones.SENSOR_BUS_CODE_ADDR == 19190 + 32 * 4


def _zone(**changes):
    """A zeroed image with a few changes on zone 2 (a board zone)."""
    return encode(TABLE, bytes(IMAGE_SIZE), {(2, k): v for k, v in changes.items()})


def _applies(image, index, key):
    values = decode(TABLE, image)[index]
    return TABLE.param(key).applies(values)


def test_byte_2_is_the_pulse_count_or_the_inertial_level():
    plain = _zone(line_termination=1)
    pulses = _zone(line_termination=1, count_pulses=True, pulse_count=4)
    inertial = _zone(line_termination=1, inertial=True, inertial_level=7)
    both = _zone(line_termination=1, inertial=True, count_pulses=True, pulse_count=4)
    on_tbil = _zone(line_termination=5, count_pulses=True, pulse_count=4)

    def which(image):
        return {
            k for k in ("pulse_count", "inertial_level", "open_duration") if _applies(image, 2, k)
        }

    assert which(plain) == {"open_duration"}
    assert which(pulses) == {"pulse_count"}
    assert which(inertial) == {"inertial_level"}
    assert which(both) == {"pulse_count"}
    assert which(on_tbil) == {"open_duration"}
    assert decode(TABLE, pulses)[2]["pulse_count"] == 4
    assert decode(TABLE, inertial)[2]["inertial_level"] == 7
    assert pulses[Z2 + 2] == 4
    assert inertial[Z2 + 2] == 7


def _put(index, offset, value, base=None):
    image = bytearray(base or bytes(IMAGE_SIZE))
    image[402 + 11 * index + offset] = value
    return image


def test_byte_5_bit_1_is_pulse_counting_or_blinding_by_input():
    flags = 0x02
    board = bytes(_put(2, 5, flags))
    radio = bytes(_put(130, 5, flags))
    values = decode(TABLE, board)[2]
    assert values["input_source"] == zones.SRC_BOARD
    assert TABLE.param("count_pulses").applies(values)
    assert not TABLE.param("blinding").applies(values)
    values = decode(TABLE, radio)[130]
    assert values["input_source"] == SRC_RADIO
    assert TABLE.param("blinding").applies(values)
    assert not TABLE.param("count_pulses").applies(values)
    assert values["blinding"] is True


def test_a_programmed_bus_sensor_turns_its_zone_into_a_blinding_zone():
    image = bytearray(IMAGE_SIZE)
    image[402 + 11 * 89 + 5] = 0x02
    assert decode(TABLE, bytes(image))[89]["input_source"] == zones.SRC_EXPANSION
    image[19190 + 128 + 4 * 1] = 0x42  # code of bus sensor 2
    values = decode(TABLE, bytes(image))[89]
    assert values["input_source"] == SRC_BUS
    assert TABLE.param("blinding").applies(values)
    assert not TABLE.param("count_pulses").applies(values)
    assert not TABLE.param("pulse_count").applies(values)


@pytest.mark.parametrize("code", [0x45, 0x46])
def test_a_bus_sensor_with_an_aux_flag_takes_its_aux_zone(code):
    image = bytearray(IMAGE_SIZE)
    image[19190 + 128 + 4 * 1] = code  # Timoteo 2T (45) or Tauro 2T (46)
    assert decode(TABLE, bytes(image))[33]["input_source"] == zones.SRC_EXPANSION
    image[19190 + 4 * 1 + 3] = 0x02
    values = decode(TABLE, bytes(image))[33]
    assert values["input_source"] == SRC_BUS_AUX
    assert not TABLE.param("blinding").applies(values)
    assert not TABLE.param("count_pulses").applies(values)


@pytest.mark.parametrize("code", [0x40, 0x48, 0x42])
def test_a_stale_aux_bit_on_a_sensor_without_aux_input_gives_no_aux_zone(code):
    image = bytearray(IMAGE_SIZE)
    image[19190 + 128 + 4 * 1] = code  # Praesidio 3T (40), Scudo 2T (48), VideoTauroIR (42)
    image[19190 + 4 * 1 + 3] = 0x03  # bus fault handling and the stale aux bit
    source = decode(TABLE, bytes(image))[33]["input_source"]
    assert source == zones.SRC_EXPANSION


def test_praesidio_sensor_with_stale_aux_bit_has_no_aux_zone():
    image = bytearray(IMAGE_SIZE)
    image[19318:19322] = bytes.fromhex("40123456")  # sensor 1 code "40..": Praesidio 3T
    image[19190 + 3] = 0x03  # bus fault handling + stale ZonaAux bit
    source = decode(zones.ZONES_TABLE, bytes(image))[32]["input_source"]
    assert source != zones.SRC_BUS_AUX


def test_zone_type_change_with_full_element_keeps_the_new_delay_set():
    image = bytearray(IMAGE_SIZE)
    image[402 + 4] = (4 << 4) | 13  # zone 1: scenario type, scenario 5 (stored as 5 - 1)
    values = dict(decode(TABLE, bytes(image))[0])
    values.update(zone_type=1, delay_set=2)  # what a form submit sends
    out = encode(TABLE, bytes(image), {(0, k): v for k, v in values.items()})
    assert out[402 + 4] == 0x21  # type 1 | (delay set 2 << 4)


def test_an_erased_bus_sensor_code_counts_as_not_programmed():
    image = bytearray(IMAGE_SIZE)
    image[19190 + 128 : 19190 + 256] = b"\xff" * 128
    assert decode(TABLE, bytes(image))[88]["input_source"] == zones.SRC_EXPANSION


def test_input_source_is_derived_and_read_only():
    image = bytes(IMAGE_SIZE)
    assert encode(TABLE, image, {(2, "input_source"): zones.SRC_BOARD}) == image
    with pytest.raises(ValueError):
        encode(TABLE, image, {(2, "input_source"): SRC_RADIO})


def test_byte_5_bit_0_is_common_areas_or_sms_on_arm_by_zone_type():
    plain = decode(TABLE, bytes(_put(2, 4, 0x00)))[2]
    key = decode(TABLE, bytes(_put(2, 4, 0x0A)))[2]
    pulse_key = decode(TABLE, bytes(_put(2, 4, 0x0B)))[2]
    assert TABLE.param("common_areas").applies(plain)
    assert not TABLE.param("sms_on_arm").applies(plain)
    for values in (key, pulse_key):
        assert TABLE.param("sms_on_arm").applies(values)
        assert not TABLE.param("common_areas").applies(values)
    assert decode(TABLE, bytes(_put(2, 5, 0x01)))[2]["common_areas"] is True
    assert decode(TABLE, bytes(_put(2, 5, 0x01)))[2]["sms_on_arm"] is True


def test_the_type_nibble_is_a_delay_set_or_a_scenario_plus_one():
    delayed = decode(TABLE, bytes(_put(2, 4, 0x31)))[2]
    assert delayed["delay_set"] == 3
    assert TABLE.param("delay_set").applies(delayed)
    assert not TABLE.param("scenario").applies(delayed)
    scenario = decode(TABLE, bytes(_put(2, 4, 0x9D)))[2]
    assert scenario["scenario"] == 10
    assert TABLE.param("scenario").applies(scenario)
    assert not TABLE.param("delay_set").applies(scenario)
    with pytest.raises(ValueError):
        encode(TABLE, bytes(IMAGE_SIZE), {(2, "scenario"): 0})
    with pytest.raises(ValueError):
        encode(TABLE, bytes(IMAGE_SIZE), {(2, "scenario"): 11})


def test_the_line_nibble_is_a_termination_or_a_radio_tamper_choice():
    radio = decode(TABLE, bytes(_put(130, 7, 0x20)))[130]
    assert radio["radio_tamper"] == 2
    assert TABLE.param("radio_tamper").applies(radio)
    assert not TABLE.param("line_termination").applies(radio)
    board = decode(TABLE, bytes(_put(2, 7, 0x20)))[2]
    assert TABLE.param("line_termination").applies(board)
    assert not TABLE.param("radio_tamper").applies(board)


def test_eol_resistor_keeps_a_stored_value_of_the_same_class():
    image = bytearray(IMAGE_SIZE)
    image[EOL2] = 5  # between 2k2 (4) and 3k3: class 0
    assert decode(TABLE, bytes(image))[2]["eol_custom"] == 0
    assert encode(TABLE, bytes(image), {(2, "eol_custom"): 0}) == bytes(image)
    out = encode(TABLE, bytes(image), {(2, "eol_custom"): 1})
    assert out[EOL2] == 10
    image[EOL2] = 200
    assert decode(TABLE, bytes(image))[2]["eol_custom"] == 13
    image[EOL2] = 0
    assert decode(TABLE, bytes(image))[2]["eol_custom"] == 0


def test_eol_params_apply_to_balanced_inputs_only():
    image = bytes(_put(2, 7, 0x40))  # double balanced
    values = decode(TABLE, image)[2]
    assert TABLE.param("eol_type").applies(values)
    assert not TABLE.param("eol_custom").applies(values)
    values = decode(TABLE, encode(TABLE, image, {(2, "eol_type"): 2}))[2]
    assert TABLE.param("eol_custom").applies(values)
    assert not TABLE.param("eol_type").applies(decode(TABLE, bytes(_put(2, 7, 0x10)))[2])


@pytest.mark.parametrize("seed", range(3))
def test_decode_then_encode_is_byte_identical_on_a_random_image(seed):
    image = random_image(seed)
    assert check_roundtrip(TABLE, image) > 1000


@pytest.mark.parametrize("seed", range(2))
def test_accepted_values_read_back_on_a_random_image(seed):
    image = random_image(10 + seed)
    for index in (0, 2, 33, 89, 130, 198):
        check_values_read_back(TABLE, image, index, skip={"input_source"})


def test_every_param_has_its_three_labels_and_unique_key():
    keys = [p.key for p in TABLE.params]
    assert len(keys) == len(set(keys))
    for p in TABLE.params:
        assert p.label_it and p.plain_it and p.label_en
        for c in p.choices:
            assert c.label_it and c.plain_it and c.label_en
        if p.kind is Kind.ENUM:
            assert p.choices


def test_common_params_and_the_advanced_groups():
    common = [p.key for p in TABLE.params if p.advanced is None]
    assert common == ["name", "zone_type", "delay_set", "scenario", "areas", "siren", "bypassable"]
    groups = {p.advanced for p in TABLE.params} - {None}
    assert groups == {"Sensore", "Regole di allarme", "Avvisi", "Archivio e prova"}


def test_roundtrip_on_the_real_image():
    image = panel_image()
    check_roundtrip(TABLE, image)
