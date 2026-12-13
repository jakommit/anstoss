"""Statistics put together by the user: one metric, any filters, one grouping.

Every metric is the average of a value per match, so filters and groupings can be combined
freely. Works on the team view (see features.to_team_view). The keys of the dictionaries are
German and translated when they are shown (see i18n.py).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .i18n import tr

FEW_MATCHES = 5  # averages of fewer matches are marked as unreliable
ALL = "Alle"


@dataclass(frozen=True)
class Metric:
    value: Callable[[pd.DataFrame], pd.Series]
    percent: bool = False
    signed: bool = False


def _share(condition: Callable[[pd.DataFrame], pd.Series]) -> Metric:
    return Metric(lambda v: condition(v) * 100.0, percent=True)


METRICS = {
    "Punkte pro Spiel": Metric(lambda v: v["Points"]),
    "Siegquote": _share(lambda v: v["Result"] == "W"),
    "Remisquote": _share(lambda v: v["Result"] == "D"),
    "Niederlagenquote": _share(lambda v: v["Result"] == "L"),
    "Punkte über Wettmarkt": Metric(lambda v: v["Points"] - v["ExpectedPoints"], signed=True),
    "Tore pro Spiel": Metric(lambda v: v["GoalsFor"]),
    "Gegentore pro Spiel": Metric(lambda v: v["GoalsAgainst"]),
    "Tordifferenz pro Spiel": Metric(lambda v: v["GoalsFor"] - v["GoalsAgainst"], signed=True),
    "Tore nach der Pause": Metric(lambda v: v["GoalsFor"] - v["HalfTimeFor"]),
    "Spiele ohne Gegentor": _share(lambda v: v["GoalsAgainst"] == 0),
    "Spiele ohne eigenes Tor": _share(lambda v: v["GoalsFor"] == 0),
    "Spiele mit 3 oder mehr Toren": _share(lambda v: v["GoalsFor"] + v["GoalsAgainst"] >= 3),
    "Schüsse pro Spiel": Metric(lambda v: v["Shots"]),
    "Schüsse aufs Tor pro Spiel": Metric(lambda v: v["ShotsOnTarget"]),
    "Ecken pro Spiel": Metric(lambda v: v["Corners"]),
    "Gelbe Karten pro Spiel": Metric(lambda v: v["YellowCards"]),
    "Rote Karten pro Spiel": Metric(lambda v: v["RedCards"]),
}

VENUES = {"Heim": True, "Auswärts": False}
HALF_TIMES = ["Führung", "Gleichstand", "Rückstand"]
ROLES = ["Favorit", "Außenseiter"]
WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONTHS = {7: "Jul", 8: "Aug", 9: "Sep", 10: "Okt", 11: "Nov", 12: "Dez", 1: "Jan", 2: "Feb", 3: "Mär", 4: "Apr", 5: "Mai", 6: "Jun"}


def _venue(view: pd.DataFrame) -> pd.Series:
    return view["IsHome"].map({is_home: name for name, is_home in VENUES.items()})


def half_time_state(view: pd.DataFrame) -> pd.Series:
    """State at half-time; None where the score is unknown."""
    lead = view["HalfTimeFor"] - view["HalfTimeAgainst"]
    return pd.Series(np.select([lead > 0, lead == 0, lead < 0], HALF_TIMES, default=None), index=view.index, dtype=object)


def _role(view: pd.DataFrame) -> pd.Series:
    """Favourite or underdog by the odds; None without odds or with equal ones."""
    lead = 2 * view["WinProb"] + view["DrawProb"] - 1  # win minus loss probability
    return pd.Series(np.select([lead > 1e-9, lead < -1e-9], ROLES, default=None), index=view.index, dtype=object)


@dataclass(frozen=True)
class Grouping:
    key: Callable[[pd.DataFrame], pd.Series]
    order: list[str] | None = None  # None: alphabetical, which is chronological for seasons
    phrase: str = ""


GROUPINGS = {
    "Saison": Grouping(lambda v: v["Season"], phrase="je Saison"),
    "Gegner": Grouping(lambda v: v["Opponent"], phrase="je Gegner"),
    "Monat": Grouping(lambda v: v["Date"].dt.month.map(MONTHS), list(MONTHS.values()), "je Monat"),
    "Wochentag": Grouping(lambda v: v["Date"].dt.day_of_week.map(dict(enumerate(WEEKDAYS))), WEEKDAYS, "je Wochentag"),
    "Spielort": Grouping(_venue, list(VENUES), "nach Spielort"),
    "Halbzeitstand": Grouping(half_time_state, HALF_TIMES, "nach Halbzeitstand"),
    "Rolle": Grouping(_role, ROLES, "nach Rolle laut Wettquoten"),
}


@dataclass(frozen=True)
class Query:
    metric: str = "Punkte pro Spiel"
    grouping: str = "Saison"
    venue: str = ALL
    half_time: str = ALL
    role: str = ALL
    opponent: str | None = None
    seasons: tuple[str, str] | None = None  # first and last season


def describe(query: Query, opponent_name: str | None = None) -> str:
    """The query as a heading in the current language, e.g. "Siegquote als Außenseiter, auswärts, je Saison"."""
    parts = []
    if query.role != ALL:
        parts.append({"Favorit": tr("als Favorit"), "Außenseiter": tr("als Außenseiter")}[query.role])
    if query.venue != ALL:
        parts.append({"Heim": tr("zu Hause"), "Auswärts": tr("auswärts")}[query.venue])
    if query.opponent:
        parts.append(tr("gegen {team}", team=opponent_name or query.opponent))
    if query.half_time != ALL:
        parts.append({"Führung": tr("nach Pausenführung"), "Gleichstand": tr("bei Gleichstand zur Pause"),
                      "Rückstand": tr("nach Pausenrückstand")}[query.half_time])
    return f"{tr(query.metric)} " + ", ".join([*parts, tr(GROUPINGS[query.grouping].phrase)])


def select(team_view: pd.DataFrame, query: Query) -> pd.DataFrame:
    """Matches of all teams that pass the filters and have the metric, with the columns Value and Group."""
    view = team_view
    if query.seasons:
        view = view[view["Season"].between(*query.seasons)]
    if query.opponent:
        view = view[view["Opponent"] == query.opponent]
    if query.venue != ALL:
        view = view[view["IsHome"] == VENUES[query.venue]]
    if query.half_time != ALL:
        view = view[half_time_state(view) == query.half_time]
    if query.role != ALL:
        view = view[_role(view) == query.role]
    view = view.assign(Value=METRICS[query.metric].value(view).astype(float), Group=GROUPINGS[query.grouping].key(view))
    return view.dropna(subset=["Value", "Group"])


def evaluate(selected: pd.DataFrame, team: str, query: Query) -> pd.DataFrame:
    """Club value, league average and number of club matches per group, in display order."""
    own = selected[selected["Team"] == team].groupby("Group")["Value"].agg(["mean", "size"])
    groups = pd.DataFrame({"Value": own["mean"], "Matches": own["size"],
                           "League": selected.groupby("Group")["Value"].mean()}).dropna(subset=["Value"])
    order = GROUPINGS[query.grouping].order
    if query.grouping == "Gegner":
        groups = groups.sort_values("Value", ascending=False, kind="stable")
    elif order:
        groups = groups.reindex([name for name in order if name in groups.index])
    groups["Matches"] = groups["Matches"].astype(int)
    groups["Few"] = groups["Matches"] < FEW_MATCHES
    return groups.rename_axis("Group").reset_index()
