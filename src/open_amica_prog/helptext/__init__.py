"""Help text for every parameter: one TOML file per table, `<table key>.toml` in this package.

Each file holds one table per parameter key:

    [zone_type]
    it.what = "..."      # Cos'e (required)
    it.practice = "..."  # In pratica
    it.usual = "..."     # Di solito
    it.wrong = "..."     # Se e sbagliato
    en.what = "..."      # the same four parts in English
    unverified = true    # the statement is not confirmed by the manual or the vendor code
    question = "..."     # what to ask the installer when it stays unverified (English)

French, German and Spanish live in `<lang>/<table key>.toml`, the same parts without the prefix:

    [zone_type]
    what = "..."
    practice = "..."

A missing file or entry gives an empty dict for that language: the caller falls back to English.
"""

import tomllib
from dataclasses import dataclass
from importlib import resources

PARTS = ("what", "practice", "usual", "wrong")
TRANSLATED = ("fr", "de", "es")
LANGUAGES = ("it", "en", *TRANSLATED)

ROOT = resources.files(__package__)


@dataclass(frozen=True, slots=True)
class Help:
    text: dict[str, dict[str, str]]
    unverified: bool = False
    question: str | None = None


def _parts(raw: object) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if k in PARTS and isinstance(v, str)}


def _translations(table_key: str) -> dict[str, dict[str, dict[str, str]]]:
    """Parts by language and parameter key. A bad translation file is left to the tests."""
    found: dict[str, dict[str, dict[str, str]]] = {}
    for lang in TRANSLATED:
        path = ROOT / lang / f"{table_key}.toml"
        if path.is_file():
            data = tomllib.loads(path.read_text(encoding="utf-8"))
            found[lang] = {key: _parts(raw) for key, raw in data.items()}
    return found


def load(table_key: str) -> dict[str, Help]:
    """Help entries of one table, by parameter key. A missing file gives an empty dict.
    `Help.text` has the five languages. Italian and English come from `<table key>.toml`, the
    others from `<lang>/<table key>.toml`; a language without an entry has an empty dict."""
    path = ROOT / f"{table_key}.toml"
    if not path.is_file():
        return {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    translations = _translations(table_key)
    entries: dict[str, Help] = {}
    for key, raw in data.items():
        text = {lang: dict(raw.get(lang, {})) for lang in ("it", "en")}
        for lang, parts in text.items():
            unknown = set(parts) - set(PARTS)
            if unknown:
                raise ValueError(f"{table_key}.{key}.{lang}: unknown parts {sorted(unknown)}")
        for lang in TRANSLATED:
            text[lang] = translations.get(lang, {}).get(key, {})
        entries[key] = Help(
            text=text,
            unverified=bool(raw.get("unverified", False)),
            question=raw.get("question"),
        )
    return entries


def installer_questions(tables) -> str:
    """Markdown list of the open questions for the installer (DIRECTION decision 14)."""
    lines = [
        "# Questions for the installer",
        "",
        "The help text of these parameters is not confirmed by the vendor manual or by the vendor",
        "code. Generated from src/open_amica_prog/helptext/*.toml by",
        "`python -m open_amica_prog.helptext > docs/installer-questions.md`. Do not edit by hand.",
    ]
    for table in tables:
        entries = load(table.key)
        open_items = [(p, entries[p.key]) for p in table.params if p.key in entries]
        open_items = [(p, e) for p, e in open_items if e.unverified]
        if not open_items:
            continue
        lines += ["", f"## {table.label_it} ({table.key})", ""]
        lines += [f"- `{p.key}` ({p.label_it}): {e.question}" for p, e in open_items]
    return "\n".join(lines) + "\n"
