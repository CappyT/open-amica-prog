"""Parameter-level difference between two programming images, with danger rules."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from open_amica_prog.image.segments import IMAGE_SIZE
from open_amica_prog.sections import TABLES
from open_amica_prog.sections.model import Param, decode, write_value

RULE_ZONE_SIREN_OFF = "zone_siren_off"
RULE_ZONE_IN_TEST = "zone_in_test"
RULE_ZONE_LEAVES_ALL_AREAS = "zone_leaves_all_areas"
RULE_ZONE_TYPE_CHANGED = "zone_type_changed"
RULE_ZONE_TERMINATION_CHANGED = "zone_termination_changed"
RULE_SIREN_TIME_ZERO = "siren_time_zero"
RULE_SIREN_REMOVED = "siren_removed"
RULE_SIREN_WITHOUT_AREA = "siren_without_area"
RULE_PHONE_NUMBER_REMOVED = "phone_number_removed"
RULE_ACCESS_CODE_CHANGED = "access_code_changed"

DIALABLE = frozenset("0123456789*#PEI+")

Element = Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class DangerRule:
    """A rule fires on a changed parameter listed in `keys`, a set of (table key, param key).

    Give `triggers(old, new)` to judge the two values of that parameter, or
    `element(table key, old, new)` to judge the two decoded elements (dicts of param key to value)
    that hold it. A rule id appears once in `DANGER_RULES`.
    """

    id: str
    keys: frozenset[tuple[str, str]]
    triggers: Callable[[Any, Any], bool] | None = None
    element: Callable[[str, Element, Element], bool] | None = None

    def __post_init__(self) -> None:
        if (self.triggers is None) == (self.element is None):
            raise ValueError(f"{self.id}: give exactly one of triggers and element")


def _emptied(old: Any, new: Any) -> bool:
    return bool(old) and not new


def _number_removed(old: str, new: str) -> bool:
    return any(c in DIALABLE for c in old) and not any(c in DIALABLE for c in new)


_SIREN_AREA_PARAMS = {
    "general_functions": ("siren_areas",),
    "radio_sirens": ("areas",),
    "sirens": ("areas", "areas_2"),
}


def _siren_areas_gone(table: str, old: Element, new: Element) -> bool:
    keys = _SIREN_AREA_PARAMS[table]
    return any(old[k] for k in keys) and not any(new[k] for k in keys)


DANGER_RULES: tuple[DangerRule, ...] = (
    DangerRule(
        RULE_ZONE_SIREN_OFF,
        frozenset({("zones", "siren")}),
        lambda old, new: old is True and new is False,
    ),
    DangerRule(
        RULE_ZONE_IN_TEST,
        frozenset({("zones", "test")}),
        lambda old, new: old is False and new is True,
    ),
    DangerRule(RULE_ZONE_LEAVES_ALL_AREAS, frozenset({("zones", "areas")}), _emptied),
    DangerRule(RULE_ZONE_TYPE_CHANGED, frozenset({("zones", "zone_type")}), lambda o, n: o != n),
    DangerRule(
        RULE_ZONE_TERMINATION_CHANGED,
        frozenset(
            {
                ("zones", "line_termination"),
                ("zones", "radio_tamper"),
                ("zones", "eol_type"),
                ("zones", "eol_custom"),
            }
        ),
        lambda old, new: old != new,
    ),
    DangerRule(
        RULE_SIREN_TIME_ZERO,
        frozenset({("general_functions", "siren_duration")}),
        lambda old, new: new == 0 and old != 0,
    ),
    DangerRule(
        RULE_SIREN_REMOVED,
        frozenset({("sirens", "installed")}),
        lambda old, new: old is True and new is False,
    ),
    DangerRule(
        RULE_SIREN_WITHOUT_AREA,
        frozenset(
            {
                ("general_functions", "siren_areas"),
                ("radio_sirens", "areas"),
                ("sirens", "areas"),
                ("sirens", "areas_2"),
            }
        ),
        element=_siren_areas_gone,
    ),
    DangerRule(
        RULE_PHONE_NUMBER_REMOVED,
        frozenset(
            {
                ("phone_numbers", "number"),
                ("central_numbers", "number"),
                ("remote_query_numbers", "number"),
                ("communicator_settings", "multicontrol_number"),
                ("communicator_settings", "jammer_number"),
            }
        ),
        _number_removed,
    ),
    DangerRule(
        RULE_ACCESS_CODE_CHANGED,
        frozenset({("technician_code", "code"), ("remote_code", "code"), ("master_code", "code")}),
        lambda old, new: old != new,
    ),
)


@dataclass(frozen=True, slots=True)
class Change:
    """One parameter of one element whose decoded value differs. Values are not masked."""

    section: str
    table: str
    index: int
    param: str
    old: Any
    new: Any
    sensitive: bool
    old_applies: bool
    new_applies: bool
    danger: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ByteRange:
    address: int
    length: int


@dataclass(frozen=True, slots=True)
class ImageDiff:
    """`unmodelled`: the bytes where the changes, written by their codecs, do not give `new`."""

    changes: tuple[Change, ...]
    unmodelled: tuple[ByteRange, ...]

    def __bool__(self) -> bool:
        return bool(self.changes or self.unmodelled)


def _applies(param: Param, element: Element) -> bool:
    return True if param.applies is None else bool(param.applies(element))


def _danger(
    rules: Sequence[DangerRule],
    table: str,
    key: str,
    old: Any,
    new: Any,
    old_element: Element,
    new_element: Element,
) -> tuple[str, ...]:
    hits: list[str] = []
    for rule in rules:
        if (table, key) not in rule.keys:
            continue
        if rule.triggers is not None:
            fired = rule.triggers(old, new)
        else:
            fired = rule.element is not None and rule.element(table, old_element, new_element)
        if fired:
            hits.append(rule.id)
    return tuple(hits)


def _rebuild(old: bytes, writes: Sequence[tuple[bool, Param, int, Any]]) -> bytes:
    """`old` with the new value of every change written by its codec.

    Params that share bits read the same bits in different ways. The ones that do not apply to the
    element are written first, so that the ones that apply have the last word on a shared byte.

    A codec that refuses a value leaves its bytes as they were, so they stay different from the
    new image and come out as unmodelled.
    """
    buf = bytearray(old)
    for _, param, index, value in sorted(writes, key=lambda w: w[0]):
        trial = bytearray(buf)
        try:
            write_value(param, trial, index, value)
        except Exception:
            continue
        buf = trial
    return bytes(buf)


def _unmodelled(rebuilt: bytes, new: bytes) -> tuple[ByteRange, ...]:
    if rebuilt == new:
        return ()
    ranges: list[ByteRange] = []
    start: int | None = None
    for i in range(IMAGE_SIZE + 1):
        differs = i < IMAGE_SIZE and rebuilt[i] != new[i]
        if differs and start is None:
            start = i
        elif not differs and start is not None:
            ranges.append(ByteRange(start, i - start))
            start = None
    return tuple(ranges)


def diff(
    old: bytes,
    new: bytes,
    *,
    rules: Sequence[DangerRule] = DANGER_RULES,
) -> ImageDiff:
    """Compare two raw images (`ProgrammingImage.data`) over every table of the registry.

    Applying every change to `old` with the codecs must give `new`. The bytes where it does not
    are returned as `unmodelled`: bits that no codec reads, values that a codec reads in a lossy
    way, and values that a codec refuses to write back.
    """
    for name, data in (("old", old), ("new", new)):
        if len(data) != IMAGE_SIZE:
            raise ValueError(f"{name} image length {len(data)}, expected {IMAGE_SIZE}")
    if old == new:
        return ImageDiff((), ())
    changes: list[Change] = []
    writes: list[tuple[bool, Param, int, Any]] = []
    for table in TABLES:
        old_rows = decode(table, old)
        new_rows = decode(table, new)
        for index, (old_row, new_row) in enumerate(zip(old_rows, new_rows, strict=True)):
            for param in table.params:
                old_value = old_row[param.key]
                new_value = new_row[param.key]
                if old_value == new_value:
                    continue
                new_applies = _applies(param, new_row)
                writes.append((new_applies, param, index, new_value))
                changes.append(
                    Change(
                        section=table.section,
                        table=table.key,
                        index=index,
                        param=param.key,
                        old=old_value,
                        new=new_value,
                        sensitive=param.sensitive,
                        old_applies=_applies(param, old_row),
                        new_applies=new_applies,
                        danger=_danger(
                            rules, table.key, param.key, old_value, new_value, old_row, new_row
                        ),
                    )
                )
    return ImageDiff(tuple(changes), _unmodelled(_rebuild(old, writes), new))
