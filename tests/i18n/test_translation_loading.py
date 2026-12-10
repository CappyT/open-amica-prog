"""The loaders and the schema with small temporary translation files."""

import pytest

from open_amica_prog import helptext
from open_amica_prog.sections import labels
from open_amica_prog.server.serialize import schema_json

LABELS_FR = """
[sections]
zones = "Capteurs"
[tables]
zones = "Zones de la centrale"
[params.zones]
zone_type = "Type de zone"
[choices.zones.zone_type]
0 = "Instantanee"
x = "dropped: not a number"
"""

HELP_FR = """
[zone_type]
what = "Le comportement de la zone."
practice = "En pratique."
bogus = "dropped: not a part"

[unknown_param]
what = "Left to the tests."
"""


@pytest.fixture
def translations(tmp_path, monkeypatch):
    (tmp_path / "labels").mkdir()
    (tmp_path / "labels" / "fr.toml").write_text(LABELS_FR, encoding="utf-8")
    (tmp_path / "help" / "fr").mkdir(parents=True)
    (tmp_path / "help" / "fr" / "zones.toml").write_text(HELP_FR, encoding="utf-8")
    monkeypatch.setattr(labels, "ROOT", tmp_path / "labels")
    # The Italian and English files stay in the package: only the translated ones move.
    real = helptext.ROOT
    monkeypatch.setattr(helptext, "ROOT", _Overlay(real, tmp_path / "help"))
    labels.load.cache_clear()
    yield tmp_path
    labels.load.cache_clear()


class _Overlay:
    """The package directory, with the `<lang>` subdirectories taken from another one."""

    def __init__(self, base, other):
        self.base, self.other = base, other

    def __truediv__(self, name):
        return self.other / name if name in helptext.TRANSLATED else self.base / name


def test_labels_load_reads_a_file_once_and_gives_empty_labels_for_a_missing_one(translations):
    fr = labels.load("fr")
    assert fr is labels.load("fr")
    assert fr.section("zones") == "Capteurs"
    assert fr.table("zones") == "Zones de la centrale"
    assert fr.param("zones", "zone_type") == "Type de zone"
    assert fr.choice("zones", "zone_type", 0) == "Instantanee"
    assert fr.choices["zones"]["zone_type"] == {0: "Instantanee"}
    assert fr.param("zones", "nothing") is None
    de = labels.load("de")
    assert de == labels.Labels()
    assert de.section("zones") is None


def test_help_load_merges_the_translated_files(translations):
    entry = helptext.load("zones")["zone_type"]
    assert set(entry.text) == set(helptext.LANGUAGES) == {"it", "en", "fr", "de", "es"}
    assert entry.text["fr"] == {"what": "Le comportement de la zone.", "practice": "En pratique."}
    assert entry.text["de"] == entry.text["es"] == {}
    assert entry.text["it"]["what"]
    assert "unknown_param" not in helptext.load("zones")
    # an entry that the translated file does not have
    assert helptext.load("zones")["name"].text["fr"] == {}


def test_schema_carries_the_names_and_falls_back_to_english_for_help(translations):
    body = schema_json()
    section = next(s for s in body["sections"] if s["key"] == "zones")
    assert section["names"] == {"fr": "Capteurs"}
    table = next(t for t in section["tables"] if t["key"] == "zones")
    assert table["names"] == {"fr": "Zones de la centrale"}
    zone_type = next(p for p in table["params"] if p["key"] == "zone_type")
    assert zone_type["names"] == {"fr": "Type de zone"}
    assert zone_type["choices"][0]["names"] == {"fr": "Instantanee"}
    assert zone_type["choices"][1]["names"] == {}
    # the existing fields stay
    assert zone_type["label_it"] and zone_type["label_en"] and zone_type["plain_it"]
    assert zone_type["choices"][0]["label_en"] == "Instant"
    help_ = zone_type["help"]
    assert help_["fr"]["what"] == "Le comportement de la zone."
    assert help_["de"] == help_["es"] == help_["en"]
    assert help_["it"]["what"] != help_["en"]["what"]
    name = next(p for p in table["params"] if p["key"] == "name")
    assert name["names"] == {}
    assert name["help"]["fr"] == name["help"]["en"]


def test_every_parameter_of_the_schema_has_names_and_help_in_five_languages():
    """True with any set of translation files, complete or not."""
    labels.load.cache_clear()
    for section in schema_json()["sections"]:
        assert isinstance(section["names"], dict)
        for table in section["tables"]:
            for param in table["params"]:
                assert isinstance(param["names"], dict)
                if param["help"]:
                    assert set(param["help"]) >= set(helptext.LANGUAGES)
                    assert all(param["help"][lang] for lang in helptext.LANGUAGES)
