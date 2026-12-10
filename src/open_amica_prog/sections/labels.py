"""Plain names of sections, tables, parameters and choices in French, German and Spanish.

One TOML file per language in the `labels/` directory of this package, `<lang>.toml`:

    [sections]
    zones = "..."                # one per section key
    [tables]
    zones = "..."                # one per table key
    [params.zones]
    zone_type = "..."            # one per parameter key, by table
    [choices.zones.zone_type]
    0 = "..."                    # one per Choice.raw

Italian and English names live in the Python definitions. A name that is missing stays missing:
the caller falls back to English.
"""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from importlib import resources

LANGUAGES = ("fr", "de", "es")

ROOT = resources.files(__package__) / "labels"


def _names(raw: object) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {str(k): v for k, v in raw.items() if isinstance(v, str)}


def _nested(raw: object) -> dict[str, dict[str, str]]:
    if not isinstance(raw, dict):
        return {}
    return {str(k): _names(v) for k, v in raw.items()}


@dataclass(frozen=True, slots=True)
class Labels:
    sections: Mapping[str, str] = field(default_factory=dict)
    tables: Mapping[str, str] = field(default_factory=dict)
    params: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    choices: Mapping[str, Mapping[str, Mapping[int, str]]] = field(default_factory=dict)

    def section(self, key: str) -> str | None:
        return self.sections.get(key) or None

    def table(self, key: str) -> str | None:
        return self.tables.get(key) or None

    def param(self, table: str, key: str) -> str | None:
        return self.params.get(table, {}).get(key) or None

    def choice(self, table: str, param: str, raw: int) -> str | None:
        return self.choices.get(table, {}).get(param, {}).get(raw) or None


def parse(text: str) -> Labels:
    """Labels of one file. Malformed entries are dropped: the tests report them, the app does not
    crash."""
    data = tomllib.loads(text)
    choices: dict[str, dict[str, dict[int, str]]] = {}
    raw_choices = data.get("choices")
    for table, params in raw_choices.items() if isinstance(raw_choices, dict) else ():
        if not isinstance(params, dict):
            continue
        for param, by_raw in params.items():
            if not isinstance(by_raw, dict):
                continue
            numbered = {int(k): v for k, v in by_raw.items() if k.isdigit() and isinstance(v, str)}
            choices.setdefault(str(table), {})[str(param)] = numbered
    return Labels(
        sections=_names(data.get("sections")),
        tables=_names(data.get("tables")),
        params=_nested(data.get("params")),
        choices=choices,
    )


@cache
def load(lang: str) -> Labels:
    """Labels of one language, read once. A missing file gives empty labels."""
    path = ROOT / f"{lang}.toml"
    if not path.is_file():
        return Labels()
    return parse(path.read_text(encoding="utf-8"))
