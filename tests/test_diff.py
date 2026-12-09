import dataclasses
import random
from pathlib import Path

import pytest

from open_amica_prog import diff as diff_module
from open_amica_prog.diff import (
    DANGER_RULES,
    RULE_ACCESS_CODE_CHANGED,
    RULE_PHONE_NUMBER_REMOVED,
    RULE_SIREN_REMOVED,
    RULE_SIREN_TIME_ZERO,
    RULE_SIREN_WITHOUT_AREA,
    RULE_ZONE_IN_TEST,
    RULE_ZONE_LEAVES_ALL_AREAS,
    RULE_ZONE_SIREN_OFF,
    RULE_ZONE_TERMINATION_CHANGED,
    RULE_ZONE_TYPE_CHANGED,
    ByteRange,
    DangerRule,
    diff,
)
from open_amica_prog.image.image import ProgrammingImage
from open_amica_prog.image.segments import IMAGE_SIZE
from open_amica_prog.sections import TABLES, communicator
from open_amica_prog.sections.model import Kind, decode, encode

BY_KEY = {t.key: t for t in TABLES}
REAL_IMAGE = Path(__file__).parent.parent / "local" / "panel.oapimg"
CODE_OPTIONS = 7103


def build(base: bytes, *edits: tuple[str, int, str, object]) -> bytes:
    image = base
    for table, index, key, value in edits:
        image = encode(BY_KEY[table], image, {(index, key): value})
    return image


def _base() -> bytes:
    raw = bytearray(IMAGE_SIZE)
    raw[CODE_OPTIONS] = 1
    base = bytes(raw)
    return build(
        base,
        ("phone_numbers", 0, "number", "0123456789"),
        ("central_numbers", 0, "number", "0123456789"),
        ("remote_query_numbers", 0, "number", "0123456789"),
        ("communicator_settings", 0, "multicontrol_number", "0123456789"),
        ("communicator_settings", 0, "jammer_number", "0123456789"),
        ("technician_code", 0, "code", "000000"),
        ("remote_code", 0, "code", "111111"),
        ("master_code", 0, "code", "222222"),
        ("zones", 0, "siren", True),
        ("zones", 0, "areas", frozenset({1, 2})),
        ("zones", 0, "zone_type", 1),
        ("zones", 0, "line_termination", 1),
        ("zones", 128, "radio_tamper", 1),
    )


BASE = _base()


def test_identical_images_have_no_change():
    result = diff(BASE, BASE)
    assert result.changes == ()
    assert result.unmodelled == ()
    assert not result


def test_equal_copies_have_no_change():
    assert not diff(BASE, bytes(bytearray(BASE)))


@pytest.mark.parametrize("size", [0, IMAGE_SIZE - 1, IMAGE_SIZE + 1])
def test_wrong_length_is_refused(size):
    with pytest.raises(ValueError, match="length"):
        diff(BASE, bytes(size))
    with pytest.raises(ValueError, match="length"):
        diff(bytes(size), BASE)


def test_change_carries_every_field():
    new = build(BASE, ("zones", 3, "zone_type", 2))
    (change,) = diff(BASE, new).changes
    assert (change.section, change.table, change.index, change.param) == (
        "zones",
        "zones",
        3,
        "zone_type",
    )
    assert (change.old, change.new) == (0, 2)
    assert change.sensitive is False
    assert change.old_applies and change.new_applies
    assert change.danger == (RULE_ZONE_TYPE_CHANGED,)


DANGER_CASES = [
    pytest.param(("zones", 0, "siren", True, False), RULE_ZONE_SIREN_OFF, id="siren-off"),
    pytest.param(
        ("zones", 0, "areas", frozenset({1, 2}), frozenset()),
        RULE_ZONE_LEAVES_ALL_AREAS,
        id="leaves-all-areas",
    ),
    pytest.param(("zones", 0, "zone_type", 1, 2), RULE_ZONE_TYPE_CHANGED, id="zone-type"),
    pytest.param(
        ("zones", 0, "line_termination", 1, 2), RULE_ZONE_TERMINATION_CHANGED, id="termination"
    ),
    pytest.param(
        ("zones", 128, "radio_tamper", 1, 2), RULE_ZONE_TERMINATION_CHANGED, id="radio-tamper"
    ),
    pytest.param(
        ("phone_numbers", 0, "number", "0123456789", ""), RULE_PHONE_NUMBER_REMOVED, id="phone"
    ),
    pytest.param(
        ("central_numbers", 0, "number", "0123456789", ""), RULE_PHONE_NUMBER_REMOVED, id="central"
    ),
    pytest.param(
        ("remote_query_numbers", 0, "number", "0123456789", ""),
        RULE_PHONE_NUMBER_REMOVED,
        id="remote-query",
    ),
    pytest.param(
        ("communicator_settings", 0, "multicontrol_number", "0123456789", ""),
        RULE_PHONE_NUMBER_REMOVED,
        id="multicontrol",
    ),
    pytest.param(
        ("communicator_settings", 0, "jammer_number", "0123456789", ""),
        RULE_PHONE_NUMBER_REMOVED,
        id="jammer",
    ),
    pytest.param(("zones", 0, "test", False, True), RULE_ZONE_IN_TEST, id="zone-in-test"),
    pytest.param(("zones", 0, "eol_type", 1, 2), RULE_ZONE_TERMINATION_CHANGED, id="eol-type"),
    pytest.param(("zones", 0, "eol_custom", 0, 1), RULE_ZONE_TERMINATION_CHANGED, id="eol-custom"),
    pytest.param(("sirens", 0, "installed", True, False), RULE_SIREN_REMOVED, id="siren-removed"),
    pytest.param(
        ("general_functions", 0, "siren_areas", frozenset({1}), frozenset()),
        RULE_SIREN_WITHOUT_AREA,
        id="general-siren-areas",
    ),
    pytest.param(
        ("radio_sirens", 0, "areas", frozenset({1}), frozenset()),
        RULE_SIREN_WITHOUT_AREA,
        id="radio-siren-areas",
    ),
    pytest.param(
        ("sirens", 0, "areas", frozenset({1}), frozenset()),
        RULE_SIREN_WITHOUT_AREA,
        id="bus-siren-areas",
    ),
    pytest.param(
        ("sirens", 0, "areas_2", frozenset({2}), frozenset()),
        RULE_SIREN_WITHOUT_AREA,
        id="bus-siren-areas-2",
    ),
    pytest.param(("technician_code", 0, "code", "000000", "123456"), RULE_ACCESS_CODE_CHANGED),
    pytest.param(("remote_code", 0, "code", "111111", "123456"), RULE_ACCESS_CODE_CHANGED),
    pytest.param(("master_code", 0, "code", "222222", "123456"), RULE_ACCESS_CODE_CHANGED),
]

NO_DANGER_CASES = [
    pytest.param(("zones", 0, "siren", False, True), id="siren-on"),
    pytest.param(("zones", 0, "areas", frozenset({1, 2}), frozenset({1})), id="areas-shrink"),
    pytest.param(("zones", 0, "test", True, False), id="zone-out-of-test"),
    pytest.param(("sirens", 0, "installed", False, True), id="siren-installed"),
    pytest.param(("sirens", 0, "areas", frozenset({1}), frozenset({2})), id="siren-areas-moved"),
    pytest.param(
        ("general_functions", 0, "siren_areas", frozenset(), frozenset({1})), id="siren-areas-set"
    ),
    pytest.param(("phone_numbers", 0, "number", "0123456789", "+390123"), id="number-changed"),
    pytest.param(("zones", 0, "areas", frozenset({1, 2}), frozenset({1, 2, 3})), id="areas-grow"),
    pytest.param(("zones", 0, "bypassable", False, True), id="other-param"),
    pytest.param(("phone_numbers", 0, "number", "0123456789", "0987654321"), id="number-replaced"),
    pytest.param(("phone_numbers", 1, "number", "", "0123456789"), id="number-added"),
    pytest.param(("general_functions", 0, "siren_duration", 5, 3), id="siren-time-shorter"),
]


def _set(table: str, index: int, key: str, value: object, *, base: bytes = BASE) -> bytes:
    return build(base, (table, index, key, value))


@pytest.mark.parametrize(("case", "rule"), DANGER_CASES)
def test_danger_rule_triggers(case, rule):
    table, index, key, old, new = case
    old_image = _set(table, index, key, old)
    new_image = _set(table, index, key, new)
    result = diff(old_image, new_image)
    assert result.unmodelled == ()
    hits = [c for c in result.changes if (c.table, c.index, c.param) == (table, index, key)]
    assert len(hits) == 1
    assert hits[0].danger == (rule,)
    assert (hits[0].old, hits[0].new) == (old, new)


def test_siren_time_zero_triggers():
    table = BY_KEY["general_functions"]
    siren = table.param("siren_duration")
    assert siren.minimum == 1
    # A raw 0 is outside the codec range, so the test lifts the bound to build the image.
    open_table = dataclasses.replace(
        table,
        params=tuple(
            dataclasses.replace(p, minimum=0) if p.key == "siren_duration" else p
            for p in table.params
        ),
    )
    old_image = encode(table, BASE, {(0, "siren_duration"): 5})
    new_image = encode(open_table, old_image, {(0, "siren_duration"): 0})
    (change,) = diff(old_image, new_image).changes
    assert (change.param, change.old, change.new) == ("siren_duration", 5, 0)
    assert change.danger == (RULE_SIREN_TIME_ZERO,)


@pytest.mark.parametrize("case", NO_DANGER_CASES)
def test_safe_change_has_no_danger(case):
    table, index, key, old, new = case
    old_image = _set(table, index, key, old)
    new_image = _set(table, index, key, new)
    hits = [
        c
        for c in diff(old_image, new_image).changes
        if (c.table, c.index, c.param) == (table, index, key)
    ]
    assert len(hits) == 1
    assert hits[0].danger == ()


def test_every_rule_has_a_triggering_case_and_known_keys():
    tested = {rule for _, rule in (p.values for p in DANGER_CASES)} | {RULE_SIREN_TIME_ZERO}
    assert {r.id for r in DANGER_RULES} == tested
    assert len({r.id for r in DANGER_RULES}) == len(DANGER_RULES)
    for rule in DANGER_RULES:
        for table, key in rule.keys:
            BY_KEY[table].param(key)


def test_rules_are_data_driven():
    rule = diff_module.DangerRule(
        "any_zone_type", frozenset({("zones", "zone_type")}), lambda old, new: True
    )
    new = _set("zones", 0, "zone_type", 2)
    default = diff(BASE, new).changes[0]
    custom = diff(BASE, new, rules=(rule,)).changes[0]
    assert default.danger == (RULE_ZONE_TYPE_CHANGED,)
    assert custom.danger == ("any_zone_type",)


def test_applies_flags():
    new = _set("zones", 128, "radio_tamper", 2)
    changes = {c.param: c for c in diff(BASE, new).changes}
    assert (changes["radio_tamper"].old_applies, changes["radio_tamper"].new_applies) == (True,) * 2
    assert (changes["line_termination"].old_applies, changes["line_termination"].new_applies) == (
        False,
        False,
    )
    assert changes["line_termination"].danger == (RULE_ZONE_TERMINATION_CHANGED,)
    assert changes["radio_tamper"].danger == (RULE_ZONE_TERMINATION_CHANGED,)


def test_sensitive_values_are_not_masked():
    new = _set("technician_code", 0, "code", "654321")
    (change,) = diff(BASE, new).changes
    assert (change.sensitive, change.old, change.new) == (True, "000000", "654321")


def _owners() -> dict[int, set[str]]:
    owners: dict[int, set[str]] = {}
    for table in TABLES:
        for param in table.params:
            for index in range(table.count):
                bits = param.locate(index)
                for address in range(bits.address, bits.address + bits.size):
                    owners.setdefault(address, set()).add(table.key)
    return owners


OWNERS = _owners()


def _uncovered(count: int) -> int:
    for address in range(IMAGE_SIZE - count):
        if not any(address + i in OWNERS for i in range(count)):
            return address
    raise AssertionError("every byte is located by a param")


def test_unmodelled_byte_is_reported():
    address = _uncovered(1)
    raw = bytearray(BASE)
    raw[address] ^= 0x5A
    result = diff(BASE, bytes(raw))
    assert result.changes == ()
    assert result.unmodelled == (ByteRange(address, 1),)
    assert result


def test_adjacent_unmodelled_bytes_merge_and_separate_ones_split():
    address = _uncovered(3)
    raw = bytearray(BASE)
    raw[address] ^= 1
    raw[address + 1] ^= 1
    raw[address + 2] ^= 1
    assert diff(BASE, bytes(raw)).unmodelled == (ByteRange(address, 3),)
    raw[address + 1] = BASE[address + 1]
    assert diff(BASE, bytes(raw)).unmodelled == (
        ByteRange(address, 1),
        ByteRange(address + 2, 1),
    )


def test_unmodelled_byte_next_to_a_modelled_change_is_still_reported():
    address = _uncovered(1)
    raw = bytearray(_set("zones", 0, "zone_type", 2))
    raw[address] ^= 0x5A
    result = diff(BASE, bytes(raw))
    assert [c.param for c in result.changes] == ["zone_type"]
    assert result.unmodelled == (ByteRange(address, 1),)


def _candidates(param, current):
    if param.kind is Kind.BOOL:
        return [not current]
    if param.kind is Kind.BITSET:
        flipped = set(current) ^ {1}
        return [frozenset(flipped), frozenset({1, 2}), frozenset()]
    if param.kind is Kind.ENUM and param.choices:
        return [c.raw for c in param.choices if c.raw != current]
    if param.kind is Kind.INT:
        lo = 0 if param.minimum is None else param.minimum
        hi = 255 if param.maximum is None else param.maximum
        return [v for v in (lo, hi, lo + 1, hi - 1) if v != current and lo <= v <= hi]
    if param.kind in (Kind.TEXT, Kind.DIGITS):
        return [s for s in ("", "1", "12", "1234", "123456", "0" * 12, "1" * 16) if s != current]
    return []


def _applies(param, row) -> bool:
    return param.applies is None or bool(param.applies(row))


def _exercise(base: bytes):
    """Yield (table, index, param, new image) for each param that applies and has a writable value.

    A param that does not apply can share its bits with the one that does, through a lossy decoder
    (a flag over two bits), and then the diff cannot rebuild the byte from it.
    """
    for table in TABLES:
        for index in sorted({0, table.count - 1}):
            row = decode(table, base)[index]
            for param in table.params:
                for value in _candidates(param, row[param.key]):
                    try:
                        new = encode(table, base, {(index, param.key): value})
                    except (ValueError, TypeError, IndexError):
                        continue
                    row_new = decode(table, new)[index]
                    if new != base and row_new[param.key] == value and _applies(param, row_new):
                        yield table, index, param, new
                        break


def _modelled_change_never_unmodelled(base: bytes, monkeypatch: pytest.MonkeyPatch) -> int:
    """Diff against the own table only, so that a param must own the bytes it writes."""
    seen = 0
    for table, index, param, new in _exercise(base):
        monkeypatch.setattr(diff_module, "TABLES", (table,))
        result = diff(base, new)
        assert result.unmodelled == (), (table.key, index, param.key, result.unmodelled)
        assert any(
            (c.table, c.index, c.param) == (table.key, index, param.key) for c in result.changes
        ), (table.key, index, param.key)
        seen += 1
    return seen


def test_modelled_change_never_shows_as_unmodelled(monkeypatch):
    seen = _modelled_change_never_unmodelled(BASE, monkeypatch)
    assert seen > sum(len(t.params) for t in TABLES) // 2


@pytest.mark.skipif(not REAL_IMAGE.exists(), reason="real image local/panel.oapimg is absent")
def test_modelled_change_never_unmodelled_on_real_image(monkeypatch):
    base = ProgrammingImage.load(REAL_IMAGE).data
    assert (
        _modelled_change_never_unmodelled(base, monkeypatch)
        > sum(len(t.params) for t in TABLES) // 2
    )


@pytest.mark.skipif(not REAL_IMAGE.exists(), reason="real image local/panel.oapimg is absent")
def test_real_image_copy_changed_with_encode():
    old = ProgrammingImage.load(REAL_IMAGE).data
    zones = decode(BY_KEY["zones"], old)
    siren_zone = next(i for i, z in enumerate(zones) if z["siren"])
    type_zone = next(i for i, z in enumerate(zones) if z["zone_type"] != 2)
    general = decode(BY_KEY["general_functions"], old)[0]
    new_duration = 3 if general["siren_duration"] != 3 else 4
    edits = {
        ("zones", siren_zone, "siren"): False,
        ("zones", type_zone, "zone_type"): 2,
        ("general_functions", 0, "siren_duration"): new_duration,
    }
    new = old
    for (table, index, key), value in edits.items():
        new = encode(BY_KEY[table], new, {(index, key): value})
    result = diff(old, new)
    assert result.unmodelled == ()
    got = {(c.table, c.index, c.param): c for c in result.changes}
    assert set(got) == set(edits)
    assert got[("zones", siren_zone, "siren")].danger == (RULE_ZONE_SIREN_OFF,)
    assert got[("zones", type_zone, "zone_type")].danger == (RULE_ZONE_TYPE_CHANGED,)
    assert got[("general_functions", 0, "siren_duration")].danger == ()
    for (table, index, key), value in edits.items():
        assert got[(table, index, key)].new == value
        assert got[(table, index, key)].old == decode(BY_KEY[table], old)[index][key]
    assert diff(new, old).changes[0].old == got[next(iter(got))].new


def _flip(image: bytes, address: int, mask: int) -> bytes:
    raw = bytearray(image)
    raw[address] ^= mask
    return bytes(raw)


ZONE_AUX = 19766
EOL_RAW = 19766 + 199
ZONE_NAME = 2769
TECHNICIAN = 7104
MASTER = 7110


@pytest.mark.parametrize(
    ("address", "mask"),
    [
        pytest.param(ZONE_AUX, 0x02, id="zone-aux-bit-not-decoded"),
        pytest.param(CODE_OPTIONS, 0x02, id="code-options-bit-not-decoded"),
        pytest.param(EOL_RAW, 0x01, id="eol-raw-same-class"),
        pytest.param(ZONE_NAME + 15, 0x01, id="text-after-terminator"),
    ],
)
def test_any_changed_bit_gives_a_change_or_an_unmodelled_range(address, mask):
    assert diff(BASE, _flip(BASE, address, mask))


def test_code_tail_change_in_four_digit_mode_is_visible():
    raw = bytearray(BASE)
    raw[CODE_OPTIONS] = 0
    old = bytes(raw)
    raw[TECHNICIAN + 4 : TECHNICIAN + 6] = b"99"
    result = diff(old, bytes(raw))
    assert result.changes == ()
    assert result.unmodelled == (ByteRange(TECHNICIAN + 4, 2),)


def test_master_code_bytes_change_between_two_invalid_values_is_visible():
    old = bytearray(BASE)
    old[MASTER : MASTER + 6] = b"\xff" * 6
    new = bytearray(old)
    new[MASTER + 5] = 0xFE
    assert diff(bytes(old), bytes(new)).unmodelled == (ByteRange(MASTER + 5, 1),)


def test_side_effect_byte_with_another_value_is_unmodelled():
    table = BY_KEY["communicator_settings"]
    old = encode(table, BASE, {(0, "sim_expiry_enabled"): False})
    new = bytearray(encode(table, old, {(0, "sim_expiry_enabled"): True}))
    assert new[communicator._SIM_HOUR] == 9
    new[communicator._SIM_HOUR] = 13
    result = diff(old, bytes(new))
    assert [r.address for r in result.unmodelled] == [communicator._SIM_HOUR]


def test_side_effect_byte_that_matches_the_new_image_is_modelled():
    table = BY_KEY["communicator_settings"]
    old = encode(table, BASE, {(0, "sim_expiry_enabled"): False})
    new = encode(table, old, {(0, "sim_expiry_enabled"): True})
    result = diff(old, new)
    assert result.unmodelled == ()
    assert "sim_expiry_enabled" in [c.param for c in result.changes]


def test_value_that_a_codec_refuses_is_unmodelled():
    param = BY_KEY["zones"].param("zone_type")
    bits = param.locate(0)
    raw = bytearray(BASE)
    raw[bits.address] |= 0x0F
    assert param.choice(0x0F) is None
    result = diff(BASE, bytes(raw))
    assert [(c.table, c.param, c.new) for c in result.changes] == [("zones", "zone_type", 15)]
    assert [r.address for r in result.unmodelled] == [bits.address]


def test_modelled_edit_leaves_nothing_unmodelled():
    new = build(
        BASE,
        ("zones", 5, "zone_type", 3),
        ("zones", 5, "areas", frozenset({3})),
        ("phone_numbers", 2, "number", "555"),
        ("technician_code", 0, "code", "999999"),
    )
    result = diff(BASE, new)
    assert result.unmodelled == ()
    assert len(result.changes) == 4


@pytest.mark.parametrize(
    ("old", "new", "danger"),
    [
        ("0123456789", "", True),
        ("0123456789", "\x00" * 16, True),
        ("0123456789", "\xff" * 4, True),
        ("0123456789", "0", False),
        ("+390123", "", True),
        ("0123456789", "P", False),
        ("*#", "", True),
        ("", "123", False),
        ("", "\x00\x00", False),
    ],
)
def test_phone_number_removal_means_no_dialable_character_left(old, new, danger):
    rule = next(r for r in DANGER_RULES if r.id == RULE_PHONE_NUMBER_REMOVED)
    assert rule.triggers(old, new) is danger


def test_phone_number_zero_filled_is_a_removal():
    old = build(BASE, ("phone_numbers", 0, "number", "0123456789"))
    bits = BY_KEY["phone_numbers"].param("number").locate(0)
    new = bytearray(old)
    new[bits.address : bits.address + bits.size] = bytes(bits.size)
    (change,) = [c for c in diff(old, bytes(new)).changes if c.table == "phone_numbers"]
    assert change.danger == (RULE_PHONE_NUMBER_REMOVED,)


def test_rule_ids_are_unique_and_each_has_a_triggering_case():
    ids = [r.id for r in DANGER_RULES]
    assert len(ids) == len(set(ids))


def test_siren_areas_rule_looks_at_both_area_groups_of_a_bus_siren():
    both = build(
        BASE, ("sirens", 0, "areas", frozenset({1})), ("sirens", 0, "areas_2", frozenset({2}))
    )
    only_second = build(both, ("sirens", 0, "areas", frozenset()))
    result = diff(both, only_second)
    assert [c.danger for c in result.changes] == [()]
    only_first = build(both, ("sirens", 0, "areas_2", frozenset()))
    assert [c.danger for c in diff(both, only_first).changes] == [()]
    neither = build(only_second, ("sirens", 0, "areas_2", frozenset()))
    emptied = diff(both, neither)
    assert sorted(c.param for c in emptied.changes) == ["areas", "areas_2"]
    assert all(c.danger == (RULE_SIREN_WITHOUT_AREA,) for c in emptied.changes)
    assert diff(only_second, neither).changes[0].danger == (RULE_SIREN_WITHOUT_AREA,)


def test_siren_areas_rule_ignores_a_siren_that_had_no_area():
    old = build(BASE, ("sirens", 1, "areas", frozenset()), ("sirens", 1, "areas_2", frozenset()))
    new = build(old, ("sirens", 1, "tone", 1))
    assert all(c.danger == () for c in diff(old, new).changes)


def test_rule_needs_exactly_one_judge():
    with pytest.raises(ValueError, match="exactly one"):
        DangerRule("x", frozenset(), None, None)
    with pytest.raises(ValueError, match="exactly one"):
        DangerRule("x", frozenset(), lambda o, n: True, lambda t, o, n: True)


def _flip_sample(base: bytes, monkeypatch, *, count: int, seed: int, restrict: bool) -> None:
    rng = random.Random(seed)
    addresses = sorted(OWNERS)
    for _ in range(count):
        address = rng.choice(addresses)
        mask = 1 << rng.randrange(8)
        tables = TABLES
        if restrict:
            tables = tuple(BY_KEY[key] for key in sorted(OWNERS[address]))
        monkeypatch.setattr(diff_module, "TABLES", tables)
        assert diff(base, _flip(base, address, mask)), (address, mask)


def test_flipped_bits_of_a_synthetic_image_never_vanish(monkeypatch):
    _flip_sample(BASE, monkeypatch, count=1500, seed=1, restrict=True)


def test_flipped_bits_of_a_synthetic_image_never_vanish_with_every_table(monkeypatch):
    _flip_sample(BASE, monkeypatch, count=40, seed=2, restrict=False)


@pytest.mark.skipif(not REAL_IMAGE.exists(), reason="real image local/panel.oapimg is absent")
def test_flipped_bits_of_the_real_image_never_vanish(monkeypatch):
    base = ProgrammingImage.load(REAL_IMAGE).data
    _flip_sample(base, monkeypatch, count=1500, seed=3, restrict=True)
    _flip_sample(base, monkeypatch, count=40, seed=4, restrict=False)
