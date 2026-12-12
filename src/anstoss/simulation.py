"""Season forecast: play the remaining matches of a season many times and count the final positions.

Goals follow two Poisson distributions whose means depend on the Elo difference and the venue.
Recent form is left out on purpose: it says little about a match that is months away.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor

from .leagues import League

RUNS = 10_000
# Elo is only an estimate of a team's strength, and strength changes until May. Every run therefore shifts each
# rating at random. 40 to 80 did about equally well for past seasons, see scripts/backtest_simulation.py.
RATING_NOISE = 60.0
MIN_PLAYED = 3  # matches per team; before that some clubs may not even be in the data


@dataclass(frozen=True)
class GoalModel:
    """Expected goals are exp(intercept + slope * EloDiff), separately for the home and the away team."""

    home: tuple[float, float]
    away: tuple[float, float]

    def means(self, elo_diff: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return tuple(np.exp(intercept + slope * elo_diff) for intercept, slope in (self.home, self.away))


def fit_goal_model(match_features: pd.DataFrame) -> GoalModel:
    """`match_features` needs EloDiff (before the match), FTHG and FTAG."""
    # Scaled, because the solver struggles with differences in the hundreds
    diff = match_features[["EloDiff"]].to_numpy() / 100
    fits = [PoissonRegressor(alpha=0).fit(diff, match_features[goals]) for goals in ("FTHG", "FTAG")]
    return GoalModel(*((float(fit.intercept_), float(fit.coef_[0]) / 100) for fit in fits))


def remaining_fixtures(season_matches: pd.DataFrame) -> list[tuple[str, str]]:
    """Every pairing of a double round robin that has not been played yet."""
    teams = sorted(set(season_matches["HomeTeam"]) | set(season_matches["AwayTeam"]))
    played = set(zip(season_matches["HomeTeam"], season_matches["AwayTeam"]))
    return [(home, away) for home in teams for away in teams if home != away and (home, away) not in played]


def can_simulate(season_matches: pd.DataFrame) -> bool:
    """False right after the start of a season and once all matches are played."""
    played = pd.concat([season_matches["HomeTeam"], season_matches["AwayTeam"]]).value_counts()
    return bool(played.min() >= MIN_PLAYED) and bool(remaining_fixtures(season_matches))


def simulate_season(season_matches: pd.DataFrame, ratings: dict[str, float], goal_model: GoalModel,
                    league: League | None = None, runs: int = RUNS, noise: float = RATING_NOISE,
                    seed: int = 1) -> pd.DataFrame:
    """Probability of every final position, one row per team, plus the column Points (average final points).

    The position columns are the numbers 1 to n; each row and each position column adds up to 1. With a
    `league`, its points deductions and its head-to-head tie-breaker apply.
    """
    rng = np.random.default_rng(seed)
    teams = sorted(set(season_matches["HomeTeam"]) | set(season_matches["AwayTeam"]))
    index = {team: i for i, team in enumerate(teams)}
    n = len(teams)
    points, difference, scored = (np.zeros((runs, n), dtype=np.int64) for _ in range(3))
    head_to_head = bool(league and league.head_to_head)
    # Points and goal difference of the row team against the column team
    duel_points, duel_difference = (np.zeros((runs, n, n) if head_to_head else 0, dtype=np.int16) for _ in range(2))

    def add(home: int, away: int, home_goals, away_goals) -> None:
        margin = home_goals - away_goals
        for team, other, goals, own_margin in ((home, away, home_goals, margin), (away, home, away_goals, -margin)):
            won = np.where(own_margin > 0, 3, np.where(own_margin == 0, 1, 0))
            points[:, team] += won
            difference[:, team] += own_margin
            scored[:, team] += goals
            if head_to_head:
                duel_points[:, team, other] += won.astype(np.int16)
                duel_difference[:, team, other] += np.asarray(own_margin, dtype=np.int16)

    for row in season_matches.itertuples(index=False):
        add(index[row.HomeTeam], index[row.AwayTeam], row.FTHG, row.FTAG)
    if league:
        start = int(season_matches["SeasonStart"].iloc[0])
        for (year, team), deducted in league.deductions.items():
            if year == start and team in index:
                points[:, index[team]] -= deducted

    strength = np.array([ratings[team] for team in teams]) + rng.normal(0, noise, (runs, n))
    for home, away in remaining_fixtures(season_matches):
        h, a = index[home], index[away]
        home_mean, away_mean = goal_model.means(strength[:, h] - strength[:, a])
        add(h, a, rng.poisson(home_mean), rng.poisson(away_mean))

    # Tie-breakers in order of importance; the random number decides between fully equal teams
    keys = [rng.random((runs, n)), scored, difference]
    if head_to_head:
        tied = points[:, :, None] == points[:, None, :]
        keys += [(duel_difference * tied).sum(axis=2), (duel_points * tied).sum(axis=2)]
    best_first = np.lexsort([*keys, points], axis=1)[:, ::-1]
    chances = np.stack([np.bincount(best_first[:, place], minlength=n) for place in range(n)], axis=1) / runs
    table = pd.DataFrame(chances, index=pd.Index(teams, name="Team"), columns=range(1, n + 1))
    table.insert(0, "Points", points.mean(axis=0))
    return table.sort_values("Points", ascending=False)
