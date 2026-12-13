"""What makes a club special: traits compared with the league, surprises and similar seasons.

All functions work on the team view (see features.to_team_view). Titles and notes are
German and translated when they are shown (see i18n.py).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

MIN_MATCHES = 100  # clubs with fewer matches are no yardstick, their values are too random
MIN_SITUATIONS = 20  # matches a single value has to be based on
MIN_PLAYED = 5  # matches before a season can be compared with others
MIN_SAME_POINTS = 20  # teams needed for a projection


@dataclass(frozen=True)
class Trait:
    label: str
    note: str
    first: tuple[str, str]  # titles for a club at the very top of the ranking and for one further down
    last: tuple[str, str]  # the same for the bottom
    numerator: Callable[[pd.DataFrame], pd.Series]
    denominator: Callable[[pd.DataFrame], pd.Series] | None = None  # default: one per match
    digits: int = 2
    signed: bool = False
    percent: bool = False
    ascending: bool = False  # True: the lowest value is ranked first


def _when(condition: pd.Series, values: pd.Series) -> pd.Series:
    return values.where(condition)


TRAITS = [
    Trait("Offensive", "Tore pro Spiel", ("Tormaschine", "Starke Offensive"), ("Tore sind Mangelware", "Schwache Offensive"), lambda v: v["GoalsFor"]),
    Trait("Defensive", "Gegentore pro Spiel", ("Abwehrbollwerk", "Starke Defensive"), ("Hinten offen", "Anfällige Defensive"),
          lambda v: v["GoalsAgainst"], ascending=True),
    Trait("Abschluss", "Tore je Schuss aufs Tor", ("Eiskalt im Abschluss", "Gute Chancenverwertung"), ("Braucht viele Chancen", "Mäßige Chancenverwertung"),
          lambda v: _when(v["ShotsOnTarget"].notna(), v["GoalsFor"]), lambda v: v["ShotsOnTarget"]),
    Trait("Comeback", "Punkte pro Spiel nach Pausenrückstand", ("Nie abgeschrieben", "Gut nach Rückstand"), ("Nach Rückstand geschlagen", "Schwach nach Rückstand"),
          lambda v: _when(v["HalfTimeFor"] < v["HalfTimeAgainst"], v["Points"])),
    Trait("Führung halten", "Punkte pro Spiel nach Pausenführung", ("Bringt Führungen ins Ziel", "Sicher nach Führung"), ("Verspielt Führungen", "Unsicher nach Führung"),
          lambda v: _when(v["HalfTimeFor"] > v["HalfTimeAgainst"], v["Points"])),
    Trait("Zweite Halbzeit", "Tordifferenz pro Spiel nach der Pause", ("Dreht nach der Pause auf", "Stark nach der Pause"), ("Baut nach der Pause ab", "Schwächer nach der Pause"),
          lambda v: (v["GoalsFor"] - v["HalfTimeFor"]) - (v["GoalsAgainst"] - v["HalfTimeAgainst"]), signed=True),
    Trait("Gegen den Wettmarkt", "Punkte pro Spiel über der Erwartung der Quoten", ("Besser als die Quoten", "Oft unterschätzt"),
          ("Schlechter als die Quoten", "Oft überschätzt"), lambda v: v["Points"] - v["ExpectedPoints"], signed=True),
    Trait("Heimvorteil", "Punkte pro Spiel: zu Hause minus auswärts", ("Heimmacht", "Großer Heimvorteil"), ("Zu Hause kaum stärker", "Kleiner Heimvorteil"),
          lambda v: v["Points"], signed=True),
    Trait("Remis", "Anteil der Unentschieden", ("Remiskönig", "Häufig unentschieden"), ("Fast nie unentschieden", "Selten unentschieden"),
          lambda v: (v["Result"] == "D") * 100.0, digits=1, percent=True),
    Trait("Spektakel", "Tore beider Teams pro Spiel", ("Spektakel garantiert", "Viele Tore"), ("Torarme Spiele", "Eher wenige Tore"),
          lambda v: v["GoalsFor"] + v["GoalsAgainst"]),
    Trait("Karten", "Gelbe und Rote Karten pro Spiel", ("Harte Gangart", "Viele Karten"), ("Fair Play", "Wenige Karten"),
          lambda v: v["YellowCards"] + v["RedCards"]),
]


def _values(team_view: pd.DataFrame, trait: Trait) -> pd.DataFrame:
    """Value and number of matches behind it for every club."""
    numerator = trait.numerator(team_view).astype(float)
    team = team_view["Team"]
    if trait.label == "Heimvorteil":
        by_venue = numerator.groupby([team, team_view["IsHome"]]).agg(["mean", "size"]).unstack()
        return pd.DataFrame({"Value": by_venue["mean"][True] - by_venue["mean"][False], "Matches": by_venue["size"].sum(axis=1)})
    grouped = numerator.groupby(team)
    matches = grouped.count()
    total = trait.denominator(team_view).groupby(team).sum() if trait.denominator else matches
    return pd.DataFrame({"Value": grouped.sum() / total.where(total > 0), "Matches": matches})


def fingerprint(team_view: pd.DataFrame, team: str) -> pd.DataFrame:
    """The club's value and rank for every trait.

    The yardstick are all clubs with at least MIN_MATCHES matches, plus the club itself.
    `Shares` places every club of the ranking between 0 (last) and 1 (first) by its value,
    `Share` does the same for the club. Traits without enough matches are left out.
    """
    sizes = team_view["Team"].value_counts()
    group = set(sizes[sizes >= MIN_MATCHES].index) | {team}
    rows = []
    for trait in TRAITS:
        values = _values(team_view, trait)
        values = values[values.index.isin(group) & (values["Matches"] >= MIN_SITUATIONS)]["Value"].dropna()
        if team not in values.index or len(values) < 2 or values.min() == values.max():
            continue
        ranks = values.rank(ascending=trait.ascending, method="min").astype(int)
        shares = (values - values.min()) / (values.max() - values.min())
        if trait.ascending:
            shares = 1 - shares
        rows.append({"Trait": trait, "Value": values[team], "Rank": ranks[team], "Clubs": len(values),
                     "Median": values.median(), "Share": shares[team], "Shares": list(shares.drop(team))})
    return pd.DataFrame(rows, columns=["Trait", "Value", "Rank", "Clubs", "Median", "Share", "Shares"])


def highlights(profile: pd.DataFrame, count: int = 3) -> list[tuple[str, pd.Series]]:
    """The most extreme traits as (title, row); only ranks in the first or last third qualify."""
    # 0 for the middle of the ranking, 1 for both ends
    extreme = (2 * (profile["Rank"] - 1) / (profile["Clubs"] - 1) - 1).astype(float)
    chosen = extreme.abs().sort_values(ascending=False, kind="stable").head(count).index
    titles = []
    for i in chosen:
        if abs(extreme[i]) >= 1 / 3:
            strong, mild = profile.loc[i, "Trait"].first if extreme[i] < 0 else profile.loc[i, "Trait"].last
            titles.append((strong if abs(extreme[i]) >= 0.8 else mild, profile.loc[i]))
    return titles


def market_seasons(games: pd.DataFrame) -> pd.DataFrame:
    """Points won and points expected by the betting odds, per season. Matches without odds do not count."""
    priced = games.dropna(subset=["ExpectedPoints"])
    table = priced.groupby("Season").agg(Played=("Points", "size"), Points=("Points", "sum"), Expected=("ExpectedPoints", "sum"))
    return table.assign(Diff=table["Points"] - table["Expected"]).reset_index()


def surprises(games: pd.DataFrame, count: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The least likely wins and the least likely defeats according to the odds."""
    priced = games.dropna(subset=["WinProb"])
    loss_prob = 1 - priced["WinProb"] - priced["DrawProb"]
    wins = priced.assign(Prob=priced["WinProb"])[priced["Result"] == "W"]
    losses = priced.assign(Prob=loss_prob)[priced["Result"] == "L"]
    return wins.nsmallest(count, "Prob"), losses.nsmallest(count, "Prob")


@dataclass(frozen=True)
class SeasonTwins:
    season: str
    played: int
    course: np.ndarray  # cumulative points after every match
    twins: list[tuple[str, str, np.ndarray]]  # club, season, course
    same_points: pd.DataFrame  # Team, Season and Final (points) of all teams that stood equally
    tolerance: int  # allowed difference in points for `same_points`


def season_twins(team_view: pd.DataFrame, team: str, count: int = 3) -> SeasonTwins | None:
    """Completed seasons of this league whose points developed most like the club's latest season.

    Only seasons with the same number of matches are comparable. The distance is the average
    difference in points over all matches played so far.
    """
    season = team_view.loc[team_view["Team"] == team, "Season"].max()
    teams = team_view.loc[team_view["Season"] == season, "Team"].nunique()
    full = 2 * (teams - 1)
    ordered = team_view.sort_values(["Date", "MatchId"])
    courses = {key: points.cumsum().to_numpy() for key, points in ordered.groupby(["Team", "Season"])["Points"]}
    course = courses.pop((team, season))
    played = len(course)
    candidates = {key: other for key, other in courses.items() if len(other) == full and key[1] != season}
    if played < MIN_PLAYED or not candidates:
        return None
    distance = {key: np.abs(other[:played] - course).mean() for key, other in candidates.items()}
    nearest = sorted(candidates, key=lambda key: (distance[key], key[1]))[:count]

    reached = pd.DataFrame([(*key, other[played - 1], other[-1]) for key, other in candidates.items()],
                           columns=["Team", "Season", "Then", "Final"])
    for tolerance in range(4):
        same = reached[(reached["Then"] - course[-1]).abs() <= tolerance]
        if len(same) >= MIN_SAME_POINTS:
            break
    return SeasonTwins(season, played, course, [(*key, candidates[key]) for key in nearest],
                       same[["Team", "Season", "Final"]].reset_index(drop=True), tolerance)
