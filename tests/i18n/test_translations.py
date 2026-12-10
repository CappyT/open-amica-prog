"""The French, German and Spanish files cover every name and every help text, and only those.

These tests fail while a translation file is missing or incomplete. That is intended.
"""

import re
import tomllib
from pathlib import Path

import pytest

from open_amica_prog import helptext
from open_amica_prog.image import SECTIONS
from open_amica_prog.sections import TABLES
from open_amica_prog.sections.labels import LANGUAGES

SRC = Path(__file__).parents[2] / "src" / "open_amica_prog"
LABELS = SRC / "sections" / "labels"
HELP = SRC / "helptext"
PLACEHOLDER = re.compile(r"\{\w*\}")
# Dashes, curly quotes, the ellipsis and arrows: the style rule asks for plain ASCII punctuation.
FORBIDDEN = re.compile("[–—‘’“”…→]")

TABLE_IDS = [t.key for t in TABLES]
BY_KEY = {t.key: t for t in TABLES}


def read_labels(lang: str) -> dict:
    path = LABELS / f"{lang}.toml"
    assert path.is_file(), f"missing {path.relative_to(SRC)}"
    return tomllib.loads(path.read_text(encoding="utf-8"))


def read_help(lang: str, table_key: str) -> dict:
    path = HELP / lang / f"{table_key}.toml"
    assert path.is_file(), f"missing {path.relative_to(SRC)}"
    return tomllib.loads(path.read_text(encoding="utf-8"))


def expected_names() -> dict[str, dict]:
    return {
        "sections": {s.key: None for s in SECTIONS},
        "tables": {t.key: None for t in TABLES},
        "params": {t.key: {p.key: None for p in t.params} for t in TABLES},
        "choices": {
            t.key: {p.key: {str(c.raw): None for c in p.choices} for p in t.params if p.choices}
            for t in TABLES
        },
    }


def flat(data: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            out.update(flat(value, f"{prefix}{key}."))
        else:
            out[f"{prefix}{key}"] = value
    return out


@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_name_exists_and_is_not_empty(lang):
    flat_data = flat(read_labels(lang))
    problems = []
    for path in flat(expected_names()):
        value = flat_data.get(path)
        if not isinstance(value, str) or not value.strip():
            problems.append(path)
    assert not problems, f"{lang}: {len(problems)} names missing or empty, first {problems[:10]}"


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_label_file_has_no_extra_key(lang):
    extra = sorted(set(flat(read_labels(lang))) - set(flat(expected_names())))
    assert not extra, f"{lang}: keys that name nothing: {extra[:10]}"


@pytest.mark.parametrize("lang", LANGUAGES)
def test_names_hold_no_placeholder_and_no_fancy_punctuation(lang):
    bad = [
        path
        for path, value in flat(read_labels(lang)).items()
        if isinstance(value, str) and (PLACEHOLDER.search(value) or FORBIDDEN.search(value))
    ]
    assert not bad, f"{lang}: {bad[:10]}"


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("table_key", TABLE_IDS)
def test_every_help_entry_has_the_parts_of_the_italian_one(lang, table_key):
    italian = helptext.load(table_key)
    translated = read_help(lang, table_key)
    for key, entry in italian.items():
        assert key in translated, f"{lang}/{table_key}: no entry for {key}"
        parts = translated[key]
        wanted = set(entry.text["it"])
        assert set(parts) == wanted, (
            f"{lang}/{table_key}.{key}: {sorted(parts)} != {sorted(wanted)}"
        )
        for part, text in parts.items():
            assert isinstance(text, str) and text.strip(), f"{lang}/{table_key}.{key}.{part}"


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("table_key", TABLE_IDS)
def test_a_help_file_has_no_extra_entry(lang, table_key):
    extra = set(read_help(lang, table_key)) - set(helptext.load(table_key))
    assert not extra, f"{lang}/{table_key}: entries with no Italian one: {sorted(extra)}"


@pytest.mark.parametrize("lang", LANGUAGES)
def test_a_help_directory_has_no_file_of_an_unknown_table(lang):
    directory = HELP / lang
    assert directory.is_dir(), f"missing {directory.relative_to(SRC)}"
    extra = {p.stem for p in directory.glob("*.toml")} - set(TABLE_IDS)
    assert not extra, f"{lang}: files for unknown tables {sorted(extra)}"


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("table_key", TABLE_IDS)
def test_help_keeps_the_placeholders_and_has_no_fancy_punctuation(lang, table_key):
    italian = helptext.load(table_key)
    for key, parts in read_help(lang, table_key).items():
        for part, text in parts.items():
            where = f"{lang}/{table_key}.{key}.{part}"
            assert not FORBIDDEN.search(text), where
            reference = italian[key].text["it"].get(part, "") if key in italian else ""
            assert sorted(PLACEHOLDER.findall(text)) == sorted(PLACEHOLDER.findall(reference)), (
                where
            )
