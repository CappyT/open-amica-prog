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
"""

import tomllib
from dataclasses import dataclass
from importlib import resources

PARTS = ("what", "practice", "usual", "wrong")
LANGUAGES = ("it", "en")


@dataclass(frozen=True, slots=True)
class Help:
    text: dict[str, dict[str, str]]
    unverified: bool = False
    question: str | None = None


def load(table_key: str) -> dict[str, Help]:
    """Help entries of one table, by parameter key. A missing file gives an empty dict."""
    path = resources.files(__package__) / f"{table_key}.toml"
    if not path.is_file():
        return {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    entries: dict[str, Help] = {}
    for key, raw in data.items():
        text = {lang: dict(raw.get(lang, {})) for lang in LANGUAGES}
        for lang, parts in text.items():
            unknown = set(parts) - set(PARTS)
            if unknown:
                raise ValueError(f"{table_key}.{key}.{lang}: unknown parts {sorted(unknown)}")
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
