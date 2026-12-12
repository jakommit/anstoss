"""Check the season forecast against past seasons.

For every league and season it forecasts the final table after 20, 40, 60 and 80 % of the matches, using only
what was known at that time, and compares the chances for first place and relegation with the real outcome.

Usage: uv run python scripts/backtest_simulation.py [rating noise ...]
"""

import sys

import numpy as np
import pandas as pd

from anstoss import data, features, simulation
from anstoss.leagues import LEAGUES

FIRST_SEASON = 2010
RUNS = 2000


def forecasts(noises: list[float]) -> pd.DataFrame:
    rows = []
    for code, league in LEAGUES.items():
        matches = data.load_matches(code)
        rated = matches.merge(features.compute_elo(matches), on="MatchId")
        rated["EloDiff"] = rated["HomeElo"] - rated["AwayElo"]
        for start in range(FIRST_SEASON, int(matches["SeasonStart"].max())):
            season = matches[matches["SeasonStart"] == start]
            if simulation.remaining_fixtures(season):
                continue  # cut short, there is no complete final table
            past = rated[(rated["SeasonStart"] < start) & (rated["SeasonStart"] > rated["SeasonStart"].min())]
            goal_model = simulation.fit_goal_model(past)
            final = features.league_table(features.to_team_view(season), season["Season"].iloc[0])
            for share in (0.2, 0.4, 0.6, 0.8):
                played = season.head(int(len(season) * share))
                ratings = features.compute_elo(matches[matches["MatchId"] <= played["MatchId"].max()]).attrs["final_ratings"]
                now = features.league_table(features.to_team_view(played), season["Season"].iloc[0])
                for noise in noises:
                    table = simulation.simulate_season(played, ratings, goal_model, runs=RUNS, noise=noise)
                    for team, chances in table.iterrows():
                        places = chances.drop("Points")
                        rows.append({
                            "League": code, "Season": start, "Share": share, "Noise": noise, "Team": team,
                            "First": places[1], "IsFirst": final.loc[team, "Pos"] == 1,
                            "Down": places.loc[league.relegation_from(start):].sum(),
                            "IsDown": final.loc[team, "Pos"] >= league.relegation_from(start),
                            "PointsError": abs(chances["Points"] - final.loc[team, "Pts"]),
                            "PaceError": abs(now.loc[team, "Pts"] / now.loc[team, "Played"] * final.loc[team, "Played"]
                                             - final.loc[team, "Pts"]),
                            "Leads": now.loc[team, "Pos"] == 1})
    return pd.DataFrame(rows)


def log_loss(chance: pd.Series, happened: pd.Series) -> float:
    chance = chance.clip(1 / RUNS, 1 - 1 / RUNS)
    return float(-np.where(happened, np.log(chance), np.log(1 - chance)).mean())


def main() -> None:
    noises = [float(value) for value in sys.argv[1:]] or [simulation.RATING_NOISE]
    result = forecasts(noises)
    for noise, group in result.groupby("Noise"):
        print(f"\nRating noise {noise:.0f}: {group.groupby(['League', 'Season']).ngroups} seasons")
        for share, part in group.groupby("Share"):
            favourite = part.loc[part.groupby(["League", "Season"])["First"].idxmax(), "IsFirst"].mean()
            print(f"  after {share:.0%}: log loss first {log_loss(part['First'], part['IsFirst']):.4f}, "
                  f"relegation {log_loss(part['Down'], part['IsDown']):.4f}; "
                  f"favourite wins {favourite:.0%}, leader wins {part.loc[part['Leads'], 'IsFirst'].mean():.0%}; "
                  f"points off by {part['PointsError'].mean():.1f}, by extrapolation {part['PaceError'].mean():.1f}")
        for name in ("First", "Down"):
            bins = pd.cut(group[name], [0, .02, .1, .2, .3, .4, .5, .6, .7, .8, .9, .98, 1], include_lowest=True)
            table = group.groupby(bins, observed=True).agg(Forecast=(name, "mean"), Actual=(f"Is{name}", "mean"), Cases=(name, "size"))
            print((table * [100, 100, 1]).round(0).astype(int).to_string())


if __name__ == "__main__":
    main()
