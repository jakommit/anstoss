"""Every text of the dashboard needs a translation into every language."""

import ast
import datetime
import re
from pathlib import Path

import pytest

from anstoss import builder, clubs, dna, i18n, labels, leagues, questions, records, situations, standings, titles

ROOT = Path(__file__).parent.parent
CONSTANTS = ("CLUB_TABS", "LEAGUE_TABS", "FULL_TABLE", "EXAMPLES", "VIEWS")
VALUE_CONSTANTS = ("SUBJECT_SENTENCES", "MEDALS")  # dictionaries in app.py whose values are translated  # names in app.py that are translated when shown


def strings(node):
    return {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


def texts_in_code():
    """Literal arguments of tr() and tr_all(), and the constants of app.py."""
    found = set()
    for path in (ROOT / "app.py", *(ROOT / "src" / "anstoss").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("tr", "tr_all"):
                for arg in node.args:
                    if isinstance(arg, ast.IfExp):  # only the texts, not what the condition compares
                        found |= strings(arg.body) | strings(arg.orelse)
                    elif isinstance(arg, ast.Constant):
                        found.add(arg.value)
            elif path.name == "app.py" and isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in CONSTANTS:
                found |= {key.value for key in node.value.keys} if isinstance(node.value, ast.Dict) else strings(node.value)
            elif path.name == "app.py" and isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in VALUE_CONSTANTS:
                found |= {value.value for value in node.value.values}
    return found


def texts_in_data():
    """Labels that double as identifiers and are translated when they are shown."""
    yield from (builder.ALL, *builder.METRICS, *builder.VENUES, *builder.HALF_TIMES, *builder.ROLES, *builder.WEEKDAYS)
    yield from builder.MONTHS.values()
    for name, grouping in builder.GROUPINGS.items():
        yield from (name, grouping.phrase)
    yield from questions.texts()
    yield from titles.texts()
    for trait in dna.TRAITS:
        yield from (trait.label, trait.note, *trait.first, *trait.last)
    yield from (*records.STREAKS, *standings.VARIANTS)
    yield from (*situations.AFTER.values(), situations.AFTER_HEAVY, *situations.THIRDS, *situations.AT_HALF_TIME.values())
    for name, (_, _, note) in standings.TRENDS.items():
        yield from (name, note)
    for name, note, unit, _ in standings.COMPARISON:
        yield from (name, note, unit)
    for league in leagues.LEAGUES.values():
        yield from (league.country, league.relegation_note, *league.season_notes.values())
    yield from ("Zu Hause", "Auswärts", "Gesamt", "Heimspiel", "Auswärtsspiel", "Verein", "Liga", "Grafik", "Tabelle", "Beides")


ALL_TEXTS = (texts_in_code() | set(texts_in_data())) - {""}


@pytest.fixture
def english():
    i18n.activate("en")
    yield
    i18n.activate(i18n.SOURCE)


@pytest.mark.parametrize("code", i18n.CATALOGUES)
def test_catalogues_are_complete(code):
    assert sorted(ALL_TEXTS - set(i18n.CATALOGUES[code])) == []
    assert sorted(set(i18n.CATALOGUES[code]) - ALL_TEXTS) == []  # no leftovers


@pytest.mark.parametrize("code", i18n.CATALOGUES)
def test_translations_keep_the_placeholders(code):
    for text, translation in i18n.CATALOGUES[code].items():
        assert translation and set(re.findall(r"{\w+}", text)) == set(re.findall(r"{\w+}", translation)), text


@pytest.mark.parametrize("code", i18n.LANGUAGES)
def test_options_of_one_widget_stay_distinct(code):
    """Streamlit tells options apart by the text shown."""
    for options in (builder.METRICS, builder.GROUPINGS, standings.VARIANTS, standings.TRENDS,
                    [name for name, *_ in standings.COMPARISON], builder.HALF_TIMES, builder.ROLES,
                    [subject.label for subject in questions.SUBJECTS.values()], [measure.label for measure in questions.MEASURES.values()],
                    [condition.label for condition in questions.CONDITIONS.values()], questions.OPERATORS.values()):
        shown = [i18n.translate(option, code) for option in options]
        assert len(set(shown)) == len(shown)


def test_tabs_can_be_recognised_in_every_language():
    """A label must not stand for different tabs in different languages, or links would open the wrong one."""
    for node in ast.parse((ROOT / "app.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("CLUB_TABS", "LEAGUE_TABS"):
            meaning = {}
            for tab in ast.literal_eval(node.value):
                for code in i18n.LANGUAGES:
                    assert meaning.setdefault(i18n.translate(tab, code), tab) == tab


def test_hints_are_never_shown():
    assert i18n.tr("Gegner|tab") == "Gegner"


def test_formats():
    date = datetime.date(2026, 3, 5)
    assert (i18n.number(1234.5, 1), i18n.day(date), i18n.place(3)) == ("1.234,5", "05.03.2026", "3.")


def test_english_formats(english):
    date = datetime.date(2026, 3, 5)
    assert (i18n.number(1234.5, 1), i18n.day(date)) == ("1,234.5", "5 Mar 2026")
    assert [i18n.place(n) for n in (1, 2, 3, 4, 11, 12, 21)] == ["1st", "2nd", "3rd", "4th", "11th", "12th", "21st"]


@pytest.mark.parametrize("code, expected", [
    ("es", ("1.234,5", "05/03/2026", "1.º", "3.º")), ("fr", ("1\u202f234,5", "05/03/2026", "1re", "3e")),
    ("it", ("1.234,5", "05/03/2026", "1º", "3º")), ("pt", ("1.234,5", "05/03/2026", "1.º", "3.º"))])
def test_romance_formats(code, expected):
    i18n.activate(code)
    try:
        assert (i18n.number(1234.5, 1), i18n.day(datetime.date(2026, 3, 5)), i18n.place(1), i18n.place(3)) == expected
    finally:
        i18n.activate(i18n.SOURCE)


@pytest.mark.parametrize("code", i18n.LANGUAGES)
def test_club_names_are_unique(code):
    names = [clubs.name_in(team, code) for team in clubs.CLUBS]
    assert len(names) == len(set(names))


def test_club_names_fit_the_languages_and_clubs():
    assert set(clubs.NAMES) <= set(clubs.CLUBS)
    assert {code for names in clubs.NAMES.values() for code in names} == set(i18n.LANGUAGES) - {i18n.SOURCE}
    assert [clubs.name_in("Bayern Munich", code) for code in ("de", "it")] == ["FC Bayern München", "Bayern Monaco"]
    assert clubs.name_in("Arsenal", "es") == "Arsenal"  # English name as the fallback


def test_english_club_names(english):
    assert labels.team_name("Bayern Munich") == "Bayern Munich" and labels.team_name("Mainz") == "1. FSV Mainz 05"


def test_builder_heading(english):
    query = builder.Query("Siegquote", "Saison", venue="Auswärts", role="Außenseiter")
    assert builder.describe(query) == "Win rate as underdogs, away, by season"
