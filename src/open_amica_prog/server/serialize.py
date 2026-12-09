"""JSON shapes of the API. Sensitive values are masked unless the caller asks for the codes."""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from open_amica_prog.diff import DANGER_RULES, Change, ImageDiff
from open_amica_prog.helptext import Help
from open_amica_prog.helptext import load as load_help
from open_amica_prog.image import IMAGE_SIZE, SECTIONS
from open_amica_prog.protocol import DeviceInfo
from open_amica_prog.sections import TABLES
from open_amica_prog.sections.model import Param, Table, decode
from open_amica_prog.snapshots import Snapshot

from .operations import BusyInfo, Failure, Operation

MASK = "******"


def iso(moment: datetime | None) -> str | None:
    return None if moment is None else moment.astimezone(UTC).isoformat()


def plain(value: Any) -> Any:
    """A decoded value as JSON: a bitset becomes a sorted list."""
    if isinstance(value, frozenset | set):
        return sorted(value)
    return value


def shown(value: Any, sensitive: bool, show_codes: bool) -> Any:
    """Mask a sensitive value that is set. An empty one stays visible: it says "not set"."""
    if sensitive and not show_codes and value:
        return MASK
    return plain(value)


def snapshot_json(snapshot: Snapshot) -> dict[str, object]:
    data = snapshot.to_json()
    del data["format"]
    return data


def device_json(device: DeviceInfo) -> dict[str, object]:
    return {
        "model": device.model,
        "firmware": device.firmware,
        "hardware": device.hardware,
        "web_version": device.web_version,
    }


def failure_json(failure: Failure | None) -> dict[str, str] | None:
    return None if failure is None else {"code": failure.code, "message": failure.message}


def busy_json(busy: BusyInfo | None) -> dict[str, Any] | None:
    if busy is None:
        return None
    return {
        "attempt": busy.attempt,
        "attempts": busy.attempts,
        "next_retry_at": iso(busy.retry_at),
        "next_retry_in": busy.retry_in(),
    }


def change_json(change: Change, show_codes: bool) -> dict[str, Any]:
    return {
        "section": change.section,
        "table": change.table,
        "index": change.index,
        "param": change.param,
        "old": shown(change.old, change.sensitive, show_codes),
        "new": shown(change.new, change.sensitive, show_codes),
        "sensitive": change.sensitive,
        "old_applies": change.old_applies,
        "new_applies": change.new_applies,
        "danger": list(change.danger),
    }


def diff_json(result: ImageDiff, show_codes: bool) -> dict[str, Any]:
    return {
        "identical": not result,
        "changes": [change_json(c, show_codes) for c in result.changes],
        "unmodelled": [{"address": r.address, "length": r.length} for r in result.unmodelled],
    }


def _result_json(op: Operation, show_codes: bool) -> dict[str, Any] | None:
    result = op.result
    if result is None:
        return None
    match op.kind:
        case "read":
            return {
                "snapshot": snapshot_json(result["snapshot"]),
                "duration_s": result["duration_s"],
            }
        case "verify":
            return {
                "snapshot": result["snapshot"],
                "read_at": iso(result["read_at"]),
                **diff_json(result["diff"], show_codes),
            }
        case "test":
            return {"device": device_json(result["device"])}
    raise ValueError(f"unknown operation kind {op.kind!r}")


def operation_json(op: Operation, show_codes: bool) -> dict[str, Any]:
    return {
        "id": op.id,
        "kind": op.kind,
        "state": op.state,
        "started_at": iso(op.started_at),
        "finished_at": iso(op.finished_at),
        "step": op.active_step,
        "steps": [{"id": step, "state": op.step_states[step]} for step in op.steps],
        "blocks": {"done": op.blocks_done, "total": op.blocks_total},
        "busy": busy_json(op.busy),
        "result": _result_json(op, show_codes),
        "error": failure_json(op.failure),
    }


def values_json(data: bytes, show_codes: bool) -> dict[str, Any]:
    """Decoded values of every table. `inactive` lists, for each element, the parameters that
    the panel does not use in that configuration."""
    tables: dict[str, Any] = {}
    for table in TABLES:
        rows = decode(table, data)
        conditional = [p for p in table.params if p.applies is not None]
        sensitive = {p.key for p in table.params if p.sensitive}
        tables[table.key] = {
            "rows": [
                {k: shown(v, k in sensitive, show_codes) for k, v in row.items()} for row in rows
            ],
            "inactive": [[p.key for p in conditional if not p.applies(row)] for row in rows],
        }
    return tables


def _help_json(entry: Help | None) -> dict[str, Any] | None:
    if entry is None:
        return None
    return {**entry.text, "unverified": entry.unverified, "question": entry.question}


def _param_json(param: Param, helps: Mapping[str, Help]) -> dict[str, Any]:
    has_range = param.minimum is not None or param.maximum is not None
    return {
        "key": param.key,
        "label_it": param.label_it,
        "plain_it": param.plain_it,
        "label_en": param.label_en,
        "kind": param.kind.value,
        "choices": [
            {"raw": c.raw, "label_it": c.label_it, "plain_it": c.plain_it, "label_en": c.label_en}
            for c in param.choices
        ],
        "range": {"min": param.minimum, "max": param.maximum} if has_range else None,
        "unit": param.unit,
        "sensitive": param.sensitive,
        "advanced": param.advanced,
        "conditional": param.applies is not None,
        "help": _help_json(helps.get(param.key)),
    }


def _table_json(table: Table) -> dict[str, Any]:
    helps = load_help(table.key)
    return {
        "key": table.key,
        "label_it": table.label_it,
        "plain_it": table.plain_it,
        "label_en": table.label_en,
        "count": table.count,
        "params": [_param_json(p, helps) for p in table.params],
    }


def schema_json() -> dict[str, Any]:
    """Sections in vendor order, each with its tables. Static, so the caller can cache it."""
    return {
        "image_size": IMAGE_SIZE,
        "danger_rules": [rule.id for rule in DANGER_RULES],
        "sections": [
            {
                "key": section.key,
                "label_it": section.label_it,
                "label_en": section.label_en,
                "tables": [_table_json(t) for t in TABLES if t.section == section.key],
            }
            for section in SECTIONS
        ],
    }
