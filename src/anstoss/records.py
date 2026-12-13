"""A club's record matches, streaks and scorelines.

All functions work on one club's rows of the team view (see features.to_team_view) in
chronological order. Streak names are German and translated
when they are shown (see i18n.py).
"""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from .i18n import tr

GRID_GOALS = 6  # the scoreline grid covers 0 to 6 goals per team


def biggest(games: pd.DataFrame, size: pd.Series) -> pd.Series | None:
    """The match with the largest `size`; ties go to the one with more goals, then to the latest."""
    if games.empty:
        return None
    ranked = games.assign(Size=size, Goals=games["GoalsFor"] + games["GoalsAgainst"])
    return ranked.sort_values(["Size", "Goals", "Date"]).iloc[-1]


def record_matches(games: pd.DataFrame) -> list[tuple[str, pd.Series]]:
    """Record matches as (label, match); records that do not exist yet are left out."""
    margin = games["GoalsFor"] - games["GoalsAgainst"]
    goals = games["GoalsFor"] + games["GoalsAgainst"]
    home = games["IsHome"]
    records = [
        (tr("Höchster Heimsieg"), biggest(games[(margin > 0) & home], margin)),
        (tr("Höchste Heimniederlage"), biggest(games[(margin < 0) & home], -margin)),
        (tr("Höchster Auswärtssieg"), biggest(games[(margin > 0) & ~home], margin)),
        (tr("Höchste Auswärtsniederlage"), biggest(games[(margin < 0) & ~home], -margin)),
        (tr("Torreichstes Spiel"), biggest(games, goals)),
        (tr("Torreichstes Remis"), biggest(games[margin == 0], goals)),
    ]
    return [(label, match) for label, match in records if match is not None]


# label: (good for the club?, condition for a match that continues the streak)
STREAKS: dict[str, tuple[bool, Callable[[pd.DataFrame], pd.Series]]] = {
    "Siege": (True, lambda g: g["Result"] == "W"),
    "Ungeschlagen": (True, lambda g: g["Result"] != "L"),
    "Ohne Gegentor": (True, lambda g: g["GoalsAgainst"] == 0),
    "Immer getroffen": (True, lambda g: g["GoalsFor"] > 0),
    "Niederlagen": (False, lambda g: g["Result"] == "L"),
    "Sieglos": (False, lambda g: g["Result"] != "W"),
    "Ohne eigenes Tor": (False, lambda g: g["GoalsFor"] == 0),
}


def streaks(games: pd.DataFrame) -> pd.DataFrame:
    """The longest streak of every kind (the latest one if there are several) and the current one.

    Streaks continue over the summer break, but not over seasons spent in another league.
    """
    start = games["SeasonStart"].astype(int)
    stint = (start.diff() > 1).cumsum()
    rows = []
    for label, (good, condition) in STREAKS.items():
        holds = condition(games)
        # Every match that breaks the streak starts a new run, and so does a return to the league
        run = (~holds).cumsum()
        lengths = holds.groupby([stint, run]).sum()
        longest = lengths[lengths == lengths.max()].index[-1]
        matches = games[holds & (stint == longest[0]) & (run == longest[1])]
        if matches.empty:
            continue
        rows.append({"Label": label, "Good": good, "Record": len(matches), "Current": int(lengths.iloc[-1]),
                     "From": matches["Date"].iloc[0], "To": matches["Date"].iloc[-1]})
    return pd.DataFrame(rows, columns=["Label", "Good", "Record", "Current", "From", "To"])


def scorelines(team_view: pd.DataFrame, team: str) -> pd.DataFrame:
    """How often the club and the whole league had every scoreline, seen from the team's side.

    Covers every scoreline that has occurred in the league plus the full grid up to GRID_GOALS.
    """
    score = ["GoalsFor", "GoalsAgainst"]
    own = team_view[team_view["Team"] == team].groupby(score).agg(
        Count=("Date", "size"), LastDate=("Date", "last"), LastOpponent=("Opponent", "last"))
    league = team_view.groupby(score).size().rename("League")
    grid = pd.MultiIndex.from_product([range(GRID_GOALS + 1)] * 2, names=score)
    table = own.join(league, how="outer")
    table = table.reindex(table.index.union(grid))
    return table.fillna({"Count": 0, "League": 0}).astype({"Count": int, "League": int}).reset_index()
