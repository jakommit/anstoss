"""League-wide statistics: partial tables, the course of a season, all-time table, league records and trends.

Functions take the team view (see features.to_team_view) or the season tables (see
features.season_tables). Names of tables and statistics are German and translated when they are
shown (see i18n.py).
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from . import records
from .features import POINTS, league_table
from .i18n import tr


def _half_time(games: pd.DataFrame) -> pd.DataFrame:
    """The matches as if they had ended at half-time."""
    known = games.dropna(subset=["HalfTimeFor", "HalfTimeAgainst"])
    margin = known["HalfTimeFor"] - known["HalfTimeAgainst"]
    result = pd.Series(np.select([margin > 0, margin == 0], ["W", "D"], default="L"), index=known.index)
    return known.assign(GoalsFor=known["HalfTimeFor"].astype(int), GoalsAgainst=known["HalfTimeAgainst"].astype(int),
                        Result=result, Points=result.map(POINTS))


def _first_half(games: pd.DataFrame) -> pd.Series:
    """Every team's first n - 1 matches. Counted per team, because some leagues do not play each opponent once first."""
    return games.groupby("Team").cumcount() < games["Team"].nunique() - 1


# name: which of the season's matches count, and how
VARIANTS: dict[str, Callable[[pd.DataFrame], pd.DataFrame]] = {
    "Heimtabelle": lambda g: g[g["IsHome"]],
    "Auswärtstabelle": lambda g: g[~g["IsHome"]],
    "Letzte 5 Spiele": lambda g: g.groupby("Team").tail(5),
    "Letzte 10 Spiele": lambda g: g.groupby("Team").tail(10),
    "Hinrunde": lambda g: g[_first_half(g)],
    "Rückrunde": lambda g: g[~_first_half(g)],
    "Halbzeittabelle": _half_time,
}


def partial_table(team_view: pd.DataFrame, season: str, variant: str) -> pd.DataFrame | None:
    """Table of a season from only a part of its matches; None if there are no such matches yet."""
    games = VARIANTS[variant](team_view[team_view["Season"] == season])
    return None if games.empty else league_table(games, season)


def position_course(team_view: pd.DataFrame, season: str, final: pd.DataFrame) -> pd.DataFrame:
    """Every team's points and position after each of its matches, with the columns Team, Match, Points and Pos.

    Teams that are a match behind keep their last value. `final` is the season's table indexed by Team; it sets
    the last position, so that deductions and tie-breakers are respected there.
    """
    games = team_view[team_view["Season"] == season].copy()
    games["Match"] = games.groupby("Team").cumcount() + 1
    games["Margin"] = games["GoalsFor"] - games["GoalsAgainst"]
    totals = {column: games.pivot(index="Match", columns="Team", values=column).cumsum().ffill().fillna(0)
              for column in ("Points", "Margin", "GoalsFor")}
    # One number per team that sorts like points, then goal difference, then goals
    order = totals["Points"] * 1e6 + totals["Margin"] * 1e3 + totals["GoalsFor"]
    positions = order.rank(axis=1, ascending=False, method="first").astype(int)
    positions.iloc[-1] = final["Pos"].reindex(positions.columns)
    course = positions.stack().rename("Pos").to_frame()
    course["Points"] = totals["Points"].stack().astype(int)
    return course.reset_index()


def luck_table(team_view: pd.DataFrame, season: str) -> pd.DataFrame:
    """Points won compared to the points expected by the betting odds, luckiest team first."""
    priced = team_view[team_view["Season"] == season].dropna(subset=["ExpectedPoints"])
    table = priced.groupby("Team").agg(Played=("Points", "size"), Points=("Points", "sum"), Expected=("ExpectedPoints", "sum"))
    return table.assign(Diff=table["Points"] - table["Expected"]).sort_values("Diff", ascending=False).reset_index()


def all_time_table(tables: pd.DataFrame) -> pd.DataFrame:
    """Sum of all season tables, with the number of seasons and first places in completed seasons."""
    total = tables.groupby("Team").agg(
        Seasons=("Season", "size"), Played=("Played", "sum"), W=("W", "sum"), D=("D", "sum"), L=("L", "sum"),
        GF=("GF", "sum"), GA=("GA", "sum"), GD=("GD", "sum"), Pts=("Pts", "sum"))
    champions = tables[tables["Finished"] & (tables["Pos"] == 1)]["Team"].value_counts()
    total["Titles"] = champions.reindex(total.index, fill_value=0)
    total["PPG"] = total["Pts"] / total["Played"]
    total = total.sort_values(["Pts", "GD", "GF"], ascending=False)
    total.insert(0, "Pos", range(1, len(total) + 1))
    return total


def biggest_matches(team_view: pd.DataFrame, count: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The clearest wins (from the winner's view) and the matches with the most goals (from the home team's view)."""
    games = team_view.assign(Margin=team_view["GoalsFor"] - team_view["GoalsAgainst"],
                             Goals=team_view["GoalsFor"] + team_view["GoalsAgainst"])
    wins = games.sort_values(["Margin", "Goals", "Date"], ascending=False).head(count)
    goals = games[games["IsHome"]].sort_values(["Goals", "Date"], ascending=False).head(count)
    return wins, goals


def league_streaks(team_view: pd.DataFrame) -> pd.DataFrame:
    """The longest streak of every kind in the league and the longest one that is still running.

    Columns as in records.streaks plus Team, CurrentTeam and Current.
    """
    latest = team_view["Season"].max()
    active = set(team_view.loc[team_view["Season"] == latest, "Team"])
    runs = pd.concat([records.streaks(games).assign(Team=team) for team, games in team_view.groupby("Team")],
                     ignore_index=True)
    rows = []
    for label in records.STREAKS:
        kind = runs[runs["Label"] == label]
        # Ties go to the latest streak
        record = kind.sort_values(["Record", "To"]).iloc[-1]
        running = kind[kind["Team"].isin(active)].sort_values("Current").iloc[-1]
        rows.append({**record, "Current": running["Current"], "CurrentTeam": running["Team"]})
    return pd.DataFrame(rows)


def record_seasons(tables: pd.DataFrame) -> list[tuple[str, pd.Series, str, str]]:
    """Extreme seasons as (label, table row, value, unit). Only seasons that were played to the end count."""
    full = tables[tables["Finished"] & (tables["Played"] == 2 * (tables["Teams"] - 1))]
    if full.empty:
        return []
    ordered = full.sort_values(["SeasonStart", "Pos"])
    by_season = ordered.groupby("SeasonStart")
    champions = ordered[ordered["Pos"] == 1]
    lead = champions["Pts"] - champions["SeasonStart"].map(ordered[ordered["Pos"] == 2].set_index("SeasonStart")["Pts"])
    runners_up = ordered[(ordered["Pos"] > 1)]
    last = by_season.tail(1)

    def entry(label: str, rows: pd.DataFrame, values: pd.Series, unit: str, highest: bool = True):
        best = values[::-1].idxmax() if highest else values[::-1].idxmin()  # ties go to the latest season
        return label, rows.loc[best], f"{values[best]}", unit

    return [
        entry(tr("Meiste Punkte"), full, ordered["Pts"], tr("Punkte")),
        entry(tr("Wenigste Punkte"), full, ordered["Pts"], tr("Punkte"), highest=False),
        entry(tr("Meiste Tore"), full, ordered["GF"], tr("Tore")),
        entry(tr("Wenigste Tore"), full, ordered["GF"], tr("Tore"), highest=False),
        entry(tr("Wenigste Gegentore"), full, ordered["GA"], tr("Gegentore"), highest=False),
        entry(tr("Meiste Gegentore"), full, ordered["GA"], tr("Gegentore")),
        entry(tr("Größter Vorsprung"), champions, lead, tr("Punkte")),
        entry(tr("Punktbester Zweiter"), runners_up, runners_up["Pts"], tr("Punkte")),
        entry(tr("Schwächster Meister"), champions, champions["Pts"], tr("Punkte"), highest=False),
        entry(tr("Punktbester Letzter"), last, last["Pts"], tr("Punkte")),
    ]


def _favourite_won(matches: pd.DataFrame) -> pd.Series:
    """Whether the team with the lowest odds won; NaN without odds."""
    known = matches[["B365H", "B365D", "B365A"]].notna().all(axis=1) if "B365H" in matches else pd.Series(False, matches.index)
    if not known.any():
        return pd.Series(np.nan, index=matches.index)
    favourite = np.where(matches["B365H"] <= matches["B365A"], "H", "A")
    return (matches["FTR"] == favourite).astype(float).where(known)


def _sum_of(matches: pd.DataFrame, *columns: str) -> pd.Series:
    if not set(columns) <= set(matches.columns):
        return pd.Series(np.nan, index=matches.index)
    return matches[list(columns)].sum(axis=1, min_count=len(columns))


# name: (value per match, is it a share?, explanation)
TRENDS: dict[str, tuple[Callable[[pd.DataFrame], pd.Series], bool, str]] = {
    "Tore": (lambda m: _sum_of(m, "FTHG", "FTAG"), False, "Tore pro Spiel"),
    "Heimsiege": (lambda m: (m["FTR"] == "H").astype(float), True, "Anteil der Heimsiege"),
    "Remis": (lambda m: (m["FTR"] == "D").astype(float), True, "Anteil der Unentschieden"),
    "Favoritensiege": (_favourite_won, True, "Spiele, die der Favorit der Wettanbieter gewonnen hat"),
    "Gelbe Karten": (lambda m: _sum_of(m, "HY", "AY"), False, "Gelbe Karten pro Spiel, beide Teams zusammen"),
    "Rote Karten": (lambda m: _sum_of(m, "HR", "AR"), False, "Platzverweise pro Spiel, beide Teams zusammen"),
}
MIN_COVERAGE = 0.9  # share of a season's matches that must have the statistic


def trend(matches: pd.DataFrame, name: str) -> pd.Series:
    """Average per match for every season; shares are percentages. Seasons with too little data are NaN."""
    value, is_share, _ = TRENDS[name]
    by_season = value(matches).groupby(matches["Season"])
    return by_season.mean().where(by_season.count() >= MIN_COVERAGE * by_season.size()) * (100 if is_share else 1)


def league_profile(matches: pd.DataFrame, tables: pd.DataFrame) -> dict[str, float]:
    """Figures that characterise a league, averaged over the given completed seasons."""
    profile = {}
    for name, (value, is_share, _) in TRENDS.items():
        values = value(matches)
        covered = values.notna().mean() >= MIN_COVERAGE
        profile[name] = values.mean() * (100 if is_share else 1) if covered else np.nan
    points = pd.DataFrame({"H": matches["FTR"].map({"H": 3, "D": 1, "A": 0}), "A": matches["FTR"].map({"H": 0, "D": 1, "A": 3})})
    profile["Heimvorteil"] = points["H"].mean() - points["A"].mean()
    top = tables[tables["Pos"] <= 2].pivot(index="Season", columns="Pos", values="Pts")
    profile["Vorsprung des Meisters"] = (top[1] - top[2]).mean()
    profile["Verschiedene Meister"] = tables[tables["Pos"] == 1]["Team"].nunique()
    # Points per match, so that leagues of different sizes are comparable
    profile["Leistungsgefälle"] = (tables["Pts"] / tables["Played"]).groupby(tables["Season"]).std().mean()
    return profile


# Traits for comparing leagues: (name in league_profile, note, unit, digits)
COMPARISON = [
    ("Tore", "Tore pro Spiel", "", 2),
    ("Heimvorteil", "Punkte pro Spiel: zu Hause minus auswärts", "", 2),
    ("Remis", "Anteil der Unentschieden", " %", 1),
    ("Favoritensiege", "Spiele, die der Favorit der Wettanbieter gewonnen hat", " %", 1),
    ("Leistungsgefälle", "Streuung der Punkte pro Spiel; je niedriger, desto ausgeglichener", "", 2),
    ("Vorsprung des Meisters", "Punkte vor dem Zweiten, im Schnitt", "", 1),
    ("Verschiedene Meister", "Wie viele Vereine am Ende vorn standen", "", 0),
    ("Gelbe Karten", "Gelbe Karten pro Spiel, beide Teams zusammen", "", 2),
    ("Rote Karten", "Platzverweise pro Spiel, beide Teams zusammen", "", 2),
]
