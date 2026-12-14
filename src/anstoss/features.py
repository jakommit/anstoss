"""Feature engineering: team view, league tables, rolling form and Elo rating.

Ground rule against data leakage: every feature for a match may only use
information from matches played BEFORE that match.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .leagues import League, official_table

POINTS = {"W": 3, "D": 1, "L": 0}


def _side(matches: pd.DataFrame, own: str, other: str) -> pd.DataFrame:
    """All matches from the view of the home ("H") or the away team ("A").

    Not every league has every statistic in every season; missing ones are NaN.
    """
    def column(name: str):
        return matches[name] if name in matches else np.nan

    names = {"H": "HomeTeam", "A": "AwayTeam"}
    # The inverse odds add up to more than 1, the surplus is the bookmaker's margin
    inverse = {result: 1 / column(f"B365{result}") for result in "HDA"}
    total = sum(inverse.values())
    return pd.DataFrame({
        "MatchId": matches["MatchId"],
        "Date": matches["Date"],
        "Season": matches["Season"],
        "SeasonStart": matches["SeasonStart"],
        "Team": matches[names[own]],
        "Opponent": matches[names[other]],
        "IsHome": own == "H",
        "GoalsFor": matches[f"FT{own}G"],
        "GoalsAgainst": matches[f"FT{other}G"],
        "HalfTimeFor": column(f"HT{own}G"),
        "HalfTimeAgainst": column(f"HT{other}G"),
        "Shots": column(f"{own}S"),
        "ShotsOnTarget": column(f"{own}ST"),
        "Corners": column(f"{own}C"),
        "YellowCards": column(f"{own}Y"),
        "RedCards": column(f"{own}R"),
        "ShotsAgainst": column(f"{other}S"),
        "ShotsOnTargetAgainst": column(f"{other}ST"),
        "CornersAgainst": column(f"{other}C"),
        "YellowCardsAgainst": column(f"{other}Y"),
        "RedCardsAgainst": column(f"{other}R"),
        "WinOdds": column(f"B365{own}"),
        "WinProb": inverse[own] / total,
        "DrawProb": inverse["D"] / total,
    })


def to_team_view(matches: pd.DataFrame) -> pd.DataFrame:
    """Every match twice: once from the home team's view, once from the away team's.

    Handy for any question of the form "How did team X do?".
    """
    view = pd.concat([_side(matches, "H", "A"), _side(matches, "A", "H")], ignore_index=True)
    diff = view["GoalsFor"] - view["GoalsAgainst"]
    view["Result"] = np.select([diff > 0, diff == 0], ["W", "D"], default="L")
    view["Points"] = view["Result"].map(POINTS)
    view["ExpectedPoints"] = 3 * view["WinProb"] + view["DrawProb"]
    return view.sort_values(["Date", "MatchId", "IsHome"], ascending=[True, True, False]).reset_index(drop=True)


def league_table(team_view: pd.DataFrame, season: str, league: League | None = None) -> pd.DataFrame:
    """Final table (or current standings) of a season.

    With a `league`, its rules apply: points deductions, head-to-head
    tie-breaker, and the official final table where one is on file.
    """
    s = team_view[team_view["Season"] == season]
    start = int(s["SeasonStart"].iloc[0])
    official = official_table(league.code, start) if league else None
    if official:
        table = pd.DataFrame(official, columns=["Team", "W", "D", "L", "GF", "GA", "Pts"]).set_index("Team")
        table.insert(0, "Played", table["W"] + table["D"] + table["L"])
        table["GD"] = table["GF"] - table["GA"]
        table.insert(0, "Pos", range(1, len(table) + 1))
        return table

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
    if league:
        for (year, team), points in league.deductions.items():
            if year == start and team in table.index:
                table.loc[team, "Pts"] -= points
    table["H2HPts"] = table["H2HGD"] = 0
    if league and league.head_to_head:
        for _, tied in table.groupby("Pts"):
            duels = s[s["Team"].isin(tied.index) & s["Opponent"].isin(tied.index)]
            # The direct comparison only counts once all matches between the tied teams are played
            if len(tied) > 1 and len(duels) == 2 * len(tied) * (len(tied) - 1):
                by_team = duels.groupby("Team")
                table.loc[tied.index, "H2HPts"] = by_team["Points"].sum()
                table.loc[tied.index, "H2HGD"] = by_team["GoalsFor"].sum() - by_team["GoalsAgainst"].sum()
    table = table.sort_values(["Pts", "H2HPts", "H2HGD", "GD", "GF"], ascending=False)
    table = table.drop(columns=["H2HPts", "H2HGD"])
    table.insert(0, "Pos", range(1, len(table) + 1))
    return table


def is_finished(team_view: pd.DataFrame, season: str) -> bool:
    """True once every team has played every other team twice, or when a later season exists.

    The second case covers seasons that were cut short, such as 2019/20.
    """
    if season != team_view["Season"].max():
        return True
    played = team_view.loc[team_view["Season"] == season, "Team"].value_counts()
    return bool((played == 2 * (len(played) - 1)).all())


def season_tables(team_view: pd.DataFrame, league: League | None = None) -> pd.DataFrame:
    """Tables of all seasons below each other, with the columns Season, Team, Teams (league size) and Finished."""
    tables = []
    for season in sorted(team_view["Season"].unique()):
        table = league_table(team_view, season, league).rename_axis("Team").reset_index()
        tables.append(table.assign(Season=season, SeasonStart=int(season[:4]), Teams=len(table), Finished=is_finished(team_view, season)))
    return pd.concat(tables, ignore_index=True)


def team_positions(team_view: pd.DataFrame, team: str, league: League | None = None) -> pd.DataFrame:
    """A team's league position and points for every season."""
    tables = season_tables(team_view, league)
    columns = ["Season", "Pos", "Pts", "Played", "GD"]
    return tables.loc[tables["Team"] == team, columns].reset_index(drop=True)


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


def elo_course(matches: pd.DataFrame, elo: pd.DataFrame, team: str) -> pd.DataFrame:
    """A team's rating before every match plus its current one, with the columns Date, Elo and Stint.

    A new stint starts whenever the team returns from another league.
    """
    rated = matches.merge(elo, on="MatchId")
    home = rated["HomeTeam"] == team
    own = rated[home | (rated["AwayTeam"] == team)]
    course = pd.DataFrame({"Date": own["Date"], "Elo": own["HomeElo"].where(home, own["AwayElo"]),
                           "Stint": (own["SeasonStart"].astype(int).diff() > 1).cumsum()})
    after = course.tail(1).assign(Date=course["Date"].iloc[-1] + pd.Timedelta(days=1), Elo=elo.attrs["final_ratings"][team])
    return pd.concat([course, after], ignore_index=True)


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
