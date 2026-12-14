"""Free questions to the match data: rank anything by any measure, under any chain of conditions.

A `Question` only describes what is asked. `evaluate` computes the answer from the matches, nothing is stored.
Works on the team views of one or more leagues (see `prepare`), so every match appears once per team.

Keys are language-independent and part of shared links, so renaming one breaks saved links. Labels are German
and translated when they are shown (see i18n.py). Data of another kind, e.g. of players, needs new columns in the
view plus entries in SUBJECTS, MEASURES and CONDITIONS.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import builder, situations

Column = Callable[[pd.DataFrame], pd.Series]
MAX_CONDITIONS = 8
MIN_MATCHES = [1, 5, 10, 20, 30, 50, 100, 200]


@dataclass(frozen=True)
class Subject:
    """What is ranked. Without columns, every single match stands for itself."""
    label: str
    columns: tuple[str, ...] = ()

    @property
    def has_both_teams(self) -> bool:
        """True if a group holds both rows of a match."""
        return bool(self.columns) and "Team" not in self.columns


SUBJECTS = {
    "club": Subject("Vereine", ("Team",)),
    "club_season": Subject("Vereine je Saison", ("Team", "Season")),
    "league": Subject("Ligen", ("League",)),
    "season": Subject("Saisons", ("Season",)),
    "match": Subject("Einzelne Spiele"),
}


@dataclass(frozen=True)
class Measure:
    """A value per match. With `per`, the sum is divided by the sum of another value instead of the number of matches."""
    label: str
    value: Column
    per: Column | None = None
    percent: bool = False
    signed: bool = False
    shared: bool = False  # the same for both teams of a match
    decimals: bool = False  # not a whole number even in a single match

    @property
    def is_count(self) -> bool:
        """True for things that can be counted in a single match, as opposed to shares and ratios."""
        return not self.percent and self.per is None


def _total_goals(v: pd.DataFrame) -> pd.Series:
    return v["GoalsFor"] + v["GoalsAgainst"]


MATCHES = "matches"
MEASURES = {
    "goals": Measure("Tore", lambda v: v["GoalsFor"]),
    "conceded": Measure("Gegentore", lambda v: v["GoalsAgainst"]),
    "total_goals": Measure("Tore beider Teams", _total_goals, shared=True),
    "goal_difference": Measure("Tordifferenz", lambda v: v["GoalsFor"] - v["GoalsAgainst"], signed=True),
    "late_goals": Measure("Tore nach der Pause", lambda v: v["GoalsFor"] - v["HalfTimeFor"]),
    "late_conceded": Measure("Gegentore nach der Pause", lambda v: v["GoalsAgainst"] - v["HalfTimeAgainst"]),
    "points": Measure("Punkte", lambda v: v["Points"]),
    "points_over_market": Measure("Punkte über Wettmarkt", lambda v: v["Points"] - v["ExpectedPoints"], signed=True, decimals=True),
    "corners": Measure("Ecken", lambda v: v["Corners"]),
    "corners_against": Measure("Ecken des Gegners", lambda v: v["CornersAgainst"]),
    "shots": Measure("Schüsse", lambda v: v["Shots"]),
    "shots_against": Measure("Schüsse des Gegners", lambda v: v["ShotsAgainst"]),
    "on_target": Measure("Schüsse aufs Tor", lambda v: v["ShotsOnTarget"]),
    "on_target_against": Measure("Schüsse des Gegners aufs Tor", lambda v: v["ShotsOnTargetAgainst"]),
    "yellow": Measure("Gelbe Karten", lambda v: v["YellowCards"]),
    "yellow_against": Measure("Gelbe Karten des Gegners", lambda v: v["YellowCardsAgainst"]),
    "red": Measure("Rote Karten", lambda v: v["RedCards"]),
    "red_against": Measure("Rote Karten des Gegners", lambda v: v["RedCardsAgainst"]),
    "wins": Measure("Siege", lambda v: v["Result"] == "W", percent=True),
    "draws": Measure("Remis", lambda v: v["Result"] == "D", percent=True, shared=True),
    "losses": Measure("Niederlagen", lambda v: v["Result"] == "L", percent=True),
    "clean_sheets": Measure("Spiele ohne Gegentor", lambda v: v["GoalsAgainst"] == 0, percent=True),
    "goalless": Measure("Spiele ohne eigenes Tor", lambda v: v["GoalsFor"] == 0, percent=True),
    "conversion": Measure("Tore je Schuss", lambda v: v["GoalsFor"], per=lambda v: v["Shots"], percent=True),
    "accuracy": Measure("Anteil der Schüsse aufs Tor", lambda v: v["ShotsOnTarget"], per=lambda v: v["Shots"], percent=True),
    "shots_per_corner": Measure("Schüsse je Ecke", lambda v: v["Shots"], per=lambda v: v["Corners"]),
    # How often all conditions are met; the value is filled in by evaluate()
    MATCHES: Measure("Spiele, auf die alle Bedingungen zutreffen", lambda v: pd.Series(1.0, index=v.index), percent=True, shared=True),
}


@dataclass(frozen=True)
class Choice:
    """A condition with fixed options, given as key and label. `column` yields the keys, None where unknown."""
    label: str
    column: Column
    options: Mapping[str, str]


def _keys(labels: list[str], keys: list[str]) -> dict[str, str]:
    return dict(zip(labels, keys, strict=True))


def _mapped(column: Column, keys: dict[str, str]) -> Column:
    return lambda v: column(v).map(keys)


_RESULTS = {"w": "Sieg", "d": "Remis|one", "l": "Niederlage"}
_STATES = ["lead", "level", "behind"]
_THIRDS = ["top", "middle", "bottom"]
OPPONENT = "opponent"  # its options are the clubs themselves
CONDITIONS: dict[str, Choice | Measure] = {
    "venue": Choice("Spielort", lambda v: v["IsHome"].map({True: "home", False: "away"}), {"home": "Heim", "away": "Auswärts"}),
    "halftime": Choice("Halbzeitstand", _mapped(builder.half_time_state, _keys(builder.HALF_TIMES, _STATES)),
                       dict(zip(_STATES, builder.HALF_TIMES))),
    "result": Choice("Ergebnis|outcome", lambda v: v["Result"].str.lower(), _RESULTS),
    "previous": Choice("Voriges Spiel", lambda v: v["Previous"], _RESULTS),
    "role": Choice("Rolle laut Wettquoten", _mapped(builder.role, _keys(builder.ROLES, ["favourite", "underdog"])),
                   {"favourite": "Favorit", "underdog": "Außenseiter"}),
    "strength": Choice("Gegner am Saisonende", lambda v: v["OpponentThird"], dict(zip(_THIRDS, situations.THIRDS))),
    OPPONENT: Choice("Gegner", lambda v: v["Opponent"], {}),
    "weekday": Choice("Wochentag", lambda v: v["Date"].dt.day_of_week.astype(str), {str(i): day for i, day in enumerate(builder.WEEKDAYS)}),
    "month": Choice("Monat", lambda v: v["Date"].dt.month.astype(str), {str(i): month for i, month in builder.MONTHS.items()}),
    **{key: measure for key, measure in MEASURES.items() if measure.is_count and key not in ("points", "points_over_market")},
}
OPERATORS = {"ge": "mindestens", "le": "höchstens", "eq": "genau"}
NUMBER_RANGE = (-20, 60)


@dataclass(frozen=True)
class Condition:
    field: str
    operator: str = "eq"  # only for numbers
    value: str | int = 0

    @property
    def is_number(self) -> bool:
        return isinstance(CONDITIONS[self.field], Measure)


@dataclass(frozen=True)
class Question:
    subject: str = "club"
    measure: str = "corners"
    total: bool = False  # sum instead of average per match
    conditions: tuple[Condition, ...] = ()
    leagues: tuple[str, ...] = ()  # empty: all
    first: int | None = None  # start years of the seasons; None: no limit
    last: int | None = None
    ascending: bool = False
    min_matches: int = 10

    @property
    def counts(self) -> bool:
        """True if the answer is a sum, so that few matches are no reason to leave something out."""
        return self.subject == "match" or (self.total and MEASURES[self.measure].per is None)


# Starting points that only fill in the controls
EXAMPLES = {
    "Meiste Ecken": Question(),
    "Auswärts zurück und doch gewonnen": Question(
        measure="wins", conditions=(Condition("venue", value="away"), Condition("halftime", value="behind"))),
    "20 Schüsse, kein Tor": Question(
        measure=MATCHES, total=True, conditions=(Condition("shots", "ge", 20), Condition("goals", "eq", 0))),
    "Sieg trotz Roter Karte": Question(
        measure="wins", conditions=(Condition("red", "ge", 1), Condition("red_against", "eq", 0))),
    "Favoritenschreck nach Niederlagen": Question(
        measure="points", conditions=(Condition("role", value="underdog"), Condition("previous", value="l"))),
    "Ligen mit den meisten Karten": Question(subject="league", measure="yellow"),
    "Ecken-Rekord in einem Spiel": Question(subject="match"),
}


def texts() -> Iterator[str]:
    """All labels that need a translation."""
    yield from (subject.label for subject in SUBJECTS.values())
    yield from (measure.label for measure in MEASURES.values())
    for condition in CONDITIONS.values():
        yield condition.label
        if isinstance(condition, Choice):
            yield from condition.options.values()
    yield from (*OPERATORS.values(), *EXAMPLES)


def measures_for(subject: str) -> list[str]:
    """Measures that make sense for a subject: shares and ratios need more than a single match."""
    return [key for key, measure in MEASURES.items() if subject != "match" or measure.is_count]


def prepare(team_view: pd.DataFrame, tables: pd.DataFrame, league: str) -> pd.DataFrame:
    """Team view of a league with the columns that need more than one match, ready to be combined with other leagues."""
    previous = team_view.groupby(["Team", "Season"])["Result"].shift().str.lower()
    third = situations.opponent_third(team_view, tables).map(_keys(situations.THIRDS, _THIRDS))
    return team_view.assign(League=league, MatchKey=league + team_view["MatchId"].astype(str), Previous=previous, OpponentThird=third)


def _check(view: pd.DataFrame, conditions: tuple[Condition, ...]) -> tuple[pd.Series, pd.Series]:
    """For every row: are all conditions met, and is there data for all of them?"""
    met = pd.Series(True, index=view.index)
    known = met.copy()
    for condition in conditions:
        definition = CONDITIONS[condition.field]
        values = definition.value(view) if isinstance(definition, Measure) else definition.column(view)
        known &= values.notna()
        compare = {"ge": values.ge, "le": values.le, "eq": values.eq}[condition.operator if condition.is_number else "eq"]
        met &= compare(condition.value).fillna(False).astype(bool)
    return met & known, known


@dataclass(frozen=True)
class Answer:
    """`ranking` has the columns Rank, Value, Matches and those of the subject, or of the match. Best first."""
    ranking: pd.DataFrame
    left_out: int  # groups with too few matches
    missing: float  # share of the matches without the data needed


def evaluate(view: pd.DataFrame, question: Question) -> Answer:
    """Compute the answer from the prepared team views of the leagues in question."""
    subject, measure = SUBJECTS[question.subject], MEASURES[question.measure]
    inside = pd.Series(True, index=view.index)
    if question.leagues:
        inside &= view["League"].isin(question.leagues)
    if question.first is not None:
        inside &= view["SeasonStart"] >= question.first
    if question.last is not None:
        inside &= view["SeasonStart"] <= question.last
    view = view[inside]
    met, known = _check(view, question.conditions)
    missing = 1 - known.mean() if len(view) else 0.0

    if question.measure == MATCHES:
        rows = view[known].assign(Value=met[known].astype(float), Per=1.0)
    else:
        rows = view[met]
        rows = rows.assign(Value=measure.value(rows).astype(float), Per=measure.per(rows).astype(float) if measure.per else 1.0)
        complete = rows[["Value", "Per"]].notna().all(axis=1)
        if len(rows):
            missing = 1 - (1 - missing) * complete.mean()
        rows = rows[complete]
    if (subject.has_both_teams and question.counts or not subject.columns) and measure.shared:
        # Otherwise the goals of a match would count twice; a match meets the conditions if either team does
        rows = rows.sort_values("Value", ascending=False, kind="stable").drop_duplicates("MatchKey")

    if not subject.columns:
        ranking, left_out = rows.assign(Matches=1), 0
    else:
        groups = rows.groupby(list(subject.columns), observed=True).agg(
            Sum=("Value", "sum"), Per=("Per", "sum"), Matches=("MatchKey", "nunique")).reset_index()
        if question.counts:
            enough = groups["Sum"] != 0 if question.measure == MATCHES else groups["Matches"] > 0
            left_out = 0
            groups = groups[enough].assign(Value=groups["Sum"])
        else:
            enough = (groups["Matches"] >= question.min_matches) & (groups["Per"] > 0)
            left_out = int((~enough).sum())
            groups = groups[enough].assign(Value=groups["Sum"] / groups["Per"] * (100 if measure.percent else 1))
        ranking = groups.drop(columns=["Sum", "Per"])
    # Among equals, the one with more matches comes first
    ranking = ranking.sort_values(["Value", "Matches"], ascending=[question.ascending, False], kind="stable").reset_index(drop=True)
    ranking.insert(0, "Rank", ranking["Value"].round(9).rank(method="min", ascending=question.ascending).astype(int))
    return Answer(ranking, left_out, missing)


def to_params(question: Question) -> dict[str, str | None]:
    """The question as URL parameters; None for those at their default."""
    default = Question()
    params = {
        "rank": question.subject, "measure": question.measure, "calc": "total" if question.total else "mean",
        "where": "~".join(f"{c.field}.{c.operator}.{c.value}" for c in question.conditions),
        "leagues": "-".join(question.leagues), "from": str(question.first or ""), "to": str(question.last or ""),
        "order": "asc" if question.ascending else "desc", "min": str(question.min_matches),
    }
    defaults = {"rank": default.subject, "measure": default.measure, "calc": "mean", "order": "desc", "min": str(default.min_matches)}
    return {key: value if value and value != defaults.get(key) else None for key, value in params.items()}


def _parse_condition(text: str) -> Condition | None:
    field, _, rest = text.partition(".")
    operator, _, value = rest.partition(".")
    definition = CONDITIONS.get(field)
    if isinstance(definition, Choice):
        return Condition(field, "eq", value) if value in definition.options or (field == OPPONENT and value) else None
    try:
        number = int(value)
    except ValueError:
        return None
    if definition is None or operator not in OPERATORS or not NUMBER_RANGE[0] <= number <= NUMBER_RANGE[1]:
        return None
    return Condition(field, operator, number)


def from_params(params: Mapping[str, str], leagues: Mapping[str, object]) -> Question:
    """The question of a link. Anything that is not valid falls back to its default."""
    def year(key: str) -> int | None:
        text = params.get(key, "")
        return int(text) if text.isascii() and text.isdigit() and len(text) == 4 else None

    default = Question()
    subject = params.get("rank") if params.get("rank") in SUBJECTS else default.subject
    measure = params.get("measure") if params.get("measure") in measures_for(subject) else default.measure
    parsed = [_parse_condition(text) for text in params.get("where", "").split("~")]
    minimum = params.get("min", "")
    return Question(
        subject, measure, params.get("calc") == "total", tuple(c for c in parsed if c)[:MAX_CONDITIONS],
        tuple(code for code in params.get("leagues", "").split("-") if code in leagues), year("from"), year("to"),
        params.get("order") == "asc", int(minimum) if minimum in map(str, MIN_MATCHES) else default.min_matches)
