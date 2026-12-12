"""Feature engineering: team view, league tables, rolling form and Elo rating.

Ground rule against data leakage: every feature for a match may only use
information from matches played BEFORE that match.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

POINTS = {"W": 3, "D": 1, "L": 0}


def to_team_view(matches: pd.DataFrame) -> pd.DataFrame:
    """Every match twice: once from the home team's view, once from the away team's.

    Handy for any question of the form "How did team X do?".
    """
    home = pd.DataFrame({
        "MatchId": matches["MatchId"],
        "Date": matches["Date"],
        "Season": matches["Season"],
        "SeasonStart": matches["SeasonStart"],
        "Team": matches["HomeTeam"],
        "Opponent": matches["AwayTeam"],
        "IsHome": True,
        "GoalsFor": matches["FTHG"],
        "GoalsAgainst": matches["FTAG"],
        "Shots": matches.get("HS"),
        "ShotsOnTarget": matches.get("HST"),
    })
    away = pd.DataFrame({
        "MatchId": matches["MatchId"],
        "Date": matches["Date"],
        "Season": matches["Season"],
        "SeasonStart": matches["SeasonStart"],
        "Team": matches["AwayTeam"],
        "Opponent": matches["HomeTeam"],
        "IsHome": False,
        "GoalsFor": matches["FTAG"],
        "GoalsAgainst": matches["FTHG"],
        "Shots": matches.get("AS"),
        "ShotsOnTarget": matches.get("AST"),
    })
    view = pd.concat([home, away], ignore_index=True)
    diff = view["GoalsFor"] - view["GoalsAgainst"]
    view["Result"] = np.select([diff > 0, diff == 0], ["W", "D"], default="L")
    view["Points"] = view["Result"].map(POINTS)
    return view.sort_values(["Date", "MatchId", "IsHome"], ascending=[True, True, False]).reset_index(drop=True)


def league_table(team_view: pd.DataFrame, season: str) -> pd.DataFrame:
    """Final table (or current standings) of a season."""
    s = team_view[team_view["Season"] == season]
    table = s.groupby("Team").agg(
        Played=("Points", "size"),
        W=("Result", lambda r: (r == "W").sum()),
        D=("Result", lambda r: (r == "D").sum()),
        L=("Result", lambda r: (r == "L").sum()),
        GF=("GoalsFor", "sum"),
        GA=("GoalsAgainst", "sum"),
        Pts=("Points", "sum"),
    )
    table["GD"] = table["GF"] - table["GA"]
    table = table.sort_values(["Pts", "GD", "GF"], ascending=False)
    table.insert(0, "Pos", range(1, len(table) + 1))
    return table


def team_positions(team_view: pd.DataFrame, team: str) -> pd.DataFrame:
    """A team's league position and points for every season."""
    rows = []
    for season in sorted(team_view["Season"].unique()):
        table = league_table(team_view, season)
        if team in table.index:
            r = table.loc[team]
            rows.append({
                "Season": season, "Pos": int(r["Pos"]), "Pts": int(r["Pts"]),
                "Played": int(r["Played"]), "GD": int(r["GD"]),
            })
    return pd.DataFrame(rows)


def add_rolling_form(team_view: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """Rolling form: average over the last `window` matches BEFORE the current one."""
    view = team_view.sort_values(["Team", "Date"]).copy()
    grouped = view.groupby("Team")
    for col, name in [("Points", "FormPts"), ("GoalsFor", "FormGF"), ("GoalsAgainst", "FormGA")]:
        view[name] = grouped[col].transform(
            lambda s: s.shift(1).rolling(window, min_periods=3).mean()
        )
    return view.sort_index()


def compute_elo(
    matches: pd.DataFrame,
    k: float = 20.0,
    home_advantage: float = 60.0,
    start_rating: float = 1500.0,
    promoted_rating: float = 1450.0,
) -> pd.DataFrame:
    """Elo rating before every match (classic chess Elo, adapted to football).

    Returns the columns HomeElo / AwayElo, each the rating BEFORE the match.
    Teams that appear later (promoted teams) start at `promoted_rating`.
    """
    ratings: dict[str, float] = {}
    first_season = matches["SeasonStart"].min()
    home_elo, away_elo = [], []

    for row in matches.itertuples(index=False):
        for team in (row.HomeTeam, row.AwayTeam):
            if team not in ratings:
                ratings[team] = start_rating if row.SeasonStart == first_season else promoted_rating
        rh, ra = ratings[row.HomeTeam], ratings[row.AwayTeam]
        home_elo.append(rh)
        away_elo.append(ra)

        expected_home = 1 / (1 + 10 ** ((ra - (rh + home_advantage)) / 400))
        actual_home = {"H": 1.0, "D": 0.5, "A": 0.0}[row.FTR]
        # Goal-margin multiplier: clear wins count a bit more
        margin = abs(row.FTHG - row.FTAG)
        multiplier = 1.0 if margin <= 1 else np.log2(margin) + 1
        delta = k * multiplier * (actual_home - expected_home)
        ratings[row.HomeTeam] = rh + delta
        ratings[row.AwayTeam] = ra - delta

    out = matches[["MatchId"]].copy()
    out["HomeElo"] = home_elo
    out["AwayElo"] = away_elo
    out.attrs["final_ratings"] = ratings
    return out


def build_match_features(matches: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """One row per match with features for home and away team, plus the target FTR."""
    form = add_rolling_form(to_team_view(matches), window=window)
    cols = ["MatchId", "FormPts", "FormGF", "FormGA"]
    home_form = form[form["IsHome"]][cols].add_prefix("Home").rename(columns={"HomeMatchId": "MatchId"})
    away_form = form[~form["IsHome"]][cols].add_prefix("Away").rename(columns={"AwayMatchId": "MatchId"})

    df = (
        matches
        .merge(compute_elo(matches), on="MatchId")
        .merge(home_form, on="MatchId")
        .merge(away_form, on="MatchId")
    )
    df["EloDiff"] = df["HomeElo"] - df["AwayElo"]
    df["FormPtsDiff"] = df["HomeFormPts"] - df["AwayFormPts"]
    df["FormGDDiff"] = (df["HomeFormGF"] - df["HomeFormGA"]) - (df["AwayFormGF"] - df["AwayFormGA"])
    return df.sort_values("Date").reset_index(drop=True)
