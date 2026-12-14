"""How a club does in certain situations: after a half-time lead, after a defeat, against strong teams, in one fixture.

All functions work on the team view (see features.to_team_view), which is in chronological order.
Names of situations are German and translated when they are shown (see i18n.py).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import builder, records
from .i18n import tr

HEAVY_DEFEAT = 3  # goals
AFTER = {"W": "Nach einem Sieg", "D": "Nach einem Remis", "L": "Nach einer Niederlage"}
AFTER_HEAVY = "Nach einer hohen Niederlage"
# How the states of builder.HALF_TIMES are called as a starting point
AT_HALF_TIME = {"Führung": "Führung zur Pause", "Gleichstand": "Gleichstand zur Pause", "Rückstand": "Rückstand zur Pause"}
THIRDS = ["Oberes Drittel", "Mittleres Drittel", "Unteres Drittel"]


def balance(view: pd.DataFrame, groups: pd.Series, team: str, order: list[str]) -> pd.DataFrame:
    """The club's matches, results and points per game in every group, plus the league's points per game.

    `groups` assigns a group to every row of the view; rows without one do not count.
    """
    own = view["Team"] == team
    results = pd.crosstab(groups[own], view.loc[own, "Result"]).reindex(columns=["W", "D", "L"], fill_value=0)
    played = results.sum(axis=1)
    # Aligned to the club's groups: the league also knows situations the club has never been in
    league = view["Points"].groupby(groups).mean().reindex(results.index)
    table = results.assign(Played=played, PPG=(3 * results["W"] + results["D"]) / played, League=league)
    return table.reindex([name for name in order if name in table.index]).rename_axis("Group").reset_index()


def by_half_time(view: pd.DataFrame, team: str) -> pd.DataFrame:
    return balance(view, builder.half_time_state(view), team, builder.HALF_TIMES)


def after_result(view: pd.DataFrame, team: str) -> pd.DataFrame:
    """Balance by the result of the previous match in the same season; heavy defeats are listed a second time."""
    margin = view["GoalsFor"] - view["GoalsAgainst"]
    seasons = [view["Team"], view["Season"]]
    previous = view["Result"].groupby(seasons).shift()
    heavy = margin.groupby(seasons).shift() <= -HEAVY_DEFEAT
    return pd.concat([balance(view, previous.map(AFTER), team, list(AFTER.values())),
                      balance(view, pd.Series(AFTER_HEAVY, index=view.index).where(heavy), team, [AFTER_HEAVY])],
                     ignore_index=True)


def opponent_third(view: pd.DataFrame, tables: pd.DataFrame) -> pd.Series:
    """Third of the table in which the opponent finished the season of the match, or stands now in a running season."""
    places = tables.set_index(["Team", "Season"])
    third = np.ceil(places["Pos"] * 3 / places["Teams"]).astype(int).map(dict(enumerate(THIRDS, start=1)))
    keys = pd.MultiIndex.from_frame(view[["Opponent", "Season"]])
    return pd.Series(third.reindex(keys).to_numpy(), index=view.index)


def by_opponent_strength(view: pd.DataFrame, tables: pd.DataFrame, team: str) -> pd.DataFrame:
    """Balance by the opponent's position, see opponent_third."""
    return balance(view, opponent_third(view, tables), team, THIRDS)


def turnarounds(games: pd.DataFrame, count: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A club's largest half-time deficits that still brought points, and largest leads that were not won."""
    lead = games["HalfTimeFor"] - games["HalfTimeAgainst"]
    games = games.assign(Lead=lead)
    rescued = games[(lead < 0) & (games["Result"] != "L")].sort_values(["Lead", "Points", "Date"], ascending=[True, False, False])
    wasted = games[(lead > 0) & (games["Result"] != "W")].sort_values(["Lead", "Points", "Date"], ascending=[False, True, False])
    return rescued.head(count), wasted.head(count)


def current_run(duels: pd.DataFrame) -> tuple[int, str]:
    """The most telling streak up to the latest match, e.g. (4, "Duelle ungeschlagen")."""
    def length(holds: pd.Series) -> int:
        return int(holds[::-1].cumprod().sum())

    result = duels["Result"]
    options = [(length(result == "W"), tr("Siege in Folge")), (length(result == "L"), tr("Niederlagen in Folge")),
               (length(result == "D"), tr("Remis in Folge")),
               (length(result != "L"), tr("Duelle ungeschlagen")), (length(result != "W"), tr("Duelle sieglos"))]
    count, label = max(options, key=lambda option: option[0])  # the first one wins a tie, so "Siege" beats "ungeschlagen"
    if count == 1:
        label = {"W": tr("Sieg im letzten Duell"), "D": tr("Remis im letzten Duell"), "L": tr("Niederlage im letzten Duell")}[result.iloc[-1]]
    return count, label


def duel_records(duels: pd.DataFrame) -> list[tuple[str, pd.Series]]:
    """The club's highest win and highest defeat in a fixture, if there are any."""
    margin = duels["GoalsFor"] - duels["GoalsAgainst"]
    found = [(tr("Höchster Sieg"), records.biggest(duels[margin > 0], margin)),
             (tr("Höchste Niederlage"), records.biggest(duels[margin < 0], -margin))]
    return [(label, match) for label, match in found if match is not None]
