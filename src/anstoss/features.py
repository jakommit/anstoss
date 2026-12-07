"""Aufbereitung: Team-Sicht, Tabellen, Formkurve und Elo-Rating.

Grundregel gegen "Data Leakage": Jedes Feature für ein Spiel darf nur
Informationen aus Spielen VOR diesem Spiel enthalten.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

POINTS = {"W": 3, "D": 1, "L": 0}


def to_team_view(matches: pd.DataFrame) -> pd.DataFrame:
    """Jedes Spiel zweimal: einmal aus Sicht der Heim-, einmal der Gastmannschaft.

    Praktisch für alle Fragen der Art "Wie hat Team X gespielt?".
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
    """Abschlusstabelle (bzw. aktueller Stand) einer Saison."""
    s = team_view[team_view["Season"] == season]
    table = s.groupby("Team").agg(
        Spiele=("Points", "size"),
        S=("Result", lambda r: (r == "W").sum()),
        U=("Result", lambda r: (r == "D").sum()),
        N=("Result", lambda r: (r == "L").sum()),
        Tore=("GoalsFor", "sum"),
        Gegentore=("GoalsAgainst", "sum"),
        Punkte=("Points", "sum"),
    )
    table["Diff"] = table["Tore"] - table["Gegentore"]
    table = table.sort_values(["Punkte", "Diff", "Tore"], ascending=False)
    table.insert(0, "Platz", range(1, len(table) + 1))
    return table


def team_positions(team_view: pd.DataFrame, team: str) -> pd.DataFrame:
    """Tabellenplatz und Punkte eines Teams für jede Saison."""
    rows = []
    for season in sorted(team_view["Season"].unique()):
        table = league_table(team_view, season)
        if team in table.index:
            r = table.loc[team]
            rows.append({
                "Season": season, "Platz": int(r["Platz"]), "Punkte": int(r["Punkte"]),
                "Spiele": int(r["Spiele"]), "Diff": int(r["Diff"]),
            })
    return pd.DataFrame(rows)


def add_rolling_form(team_view: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """Formkurve: Durchschnitt der letzten `window` Spiele VOR dem aktuellen Spiel."""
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
    """Elo-Rating vor jedem Spiel (klassisches Schach-Elo, an Fußball angepasst).

    Gibt die Spalten HomeElo / AwayElo zurück – jeweils der Stand VOR dem Spiel.
    Neu auftauchende Teams (Aufsteiger) starten mit `promoted_rating`.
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
        # Tordifferenz-Multiplikator: klare Siege zählen etwas mehr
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
    """Eine Zeile pro Spiel mit Features für Heim- und Gastteam + Zielvariable FTR."""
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
