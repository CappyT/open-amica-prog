import pytest

from open_amica_prog import helptext
from open_amica_prog.sections import TABLES


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
def test_every_parameter_has_help_in_both_languages(table):
    entries = helptext.load(table.key)
    missing = [p.key for p in table.params if p.key not in entries]
    assert not missing, f"{table.key}: no help for {missing}"
    for key, entry in entries.items():
        for lang in helptext.LANGUAGES:
            assert entry.text[lang].get("what"), f"{table.key}.{key}: no {lang}.what"
            assert set(entry.text[lang]) == set(entry.text["it"]), f"{table.key}.{key}: {lang}"


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
def test_no_help_for_an_unknown_parameter(table):
    params = {p.key for p in table.params}
    extra = set(helptext.load(table.key)) - params
    assert not extra, f"{table.key}: help for unknown parameters {sorted(extra)}"


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.key)
def test_an_unverified_entry_has_a_question_for_the_installer(table):
    for key, entry in helptext.load(table.key).items():
        assert not entry.unverified or entry.question, f"{table.key}.{key}"
