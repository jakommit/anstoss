import pandas as pd
import pytest

from anstoss import data, features


@pytest.fixture
def matches():
    rows = [
        # Date, Home, Away, FTHG, FTAG, FTR
        ("2024-08-24", "Mainz", "Bayern Munich", 1, 1, "D"),
        ("2024-08-31", "Bayern Munich", "Dortmund", 3, 0, "H"),
        ("2024-09-07", "Dortmund", "Mainz", 0, 2, "A"),
        ("2024-09-14", "Mainz", "Dortmund", 2, 1, "H"),
        ("2024-09-21", "Bayern Munich", "Mainz", 4, 0, "H"),
        ("2024-09-28", "Dortmund", "Bayern Munich", 1, 1, "D"),
        ("2024-10-05", "Mainz", "Bayern Munich", 0, 1, "A"),
    ]
    df = pd.DataFrame(rows, columns=["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"])
    df["Date"] = pd.to_datetime(df["Date"])
    df["SeasonStart"] = 2024
    df["Season"] = "2024/25"
    df["MatchId"] = df.index
    return df


def test_team_view_has_two_rows_per_match(matches):
    view = features.to_team_view(matches)
    assert len(view) == 2 * len(matches)
    assert view["Points"].sum() == 3 * (matches["FTR"] != "D").sum() + 2 * (matches["FTR"] == "D").sum()


def test_league_table(matches):
    table = features.league_table(features.to_team_view(matches), "2024/25")
    assert table.loc["Bayern Munich", "Punkte"] == 11
    assert table.loc["Mainz", "Punkte"] == 7
    assert table.loc["Bayern Munich", "Platz"] == 1


def test_form_uses_only_past_matches(matches):
    view = features.add_rolling_form(features.to_team_view(matches), window=5)
    mainz = view[view["Team"] == "Mainz"].sort_values("Date")
    # Die ersten 3 Spiele haben keine ausreichende Historie (min_periods=3)
    assert mainz["FormPts"].iloc[:3].isna().all()
    # 4. Spiel: Schnitt aus D, W, W = (1+3+3)/3, das aktuelle Spiel zählt NICHT mit
    assert mainz["FormPts"].iloc[3] == pytest.approx(7 / 3)


def test_elo_is_zero_sum_and_pre_match(matches):
    elo = features.compute_elo(matches)
    assert elo["HomeElo"].iloc[0] == 1500 and elo["AwayElo"].iloc[0] == 1500
    final = elo.attrs["final_ratings"]
    assert sum(final.values()) == pytest.approx(3 * 1500)
    assert final["Bayern Munich"] > final["Dortmund"]


def test_build_match_features(matches):
    df = features.build_match_features(matches)
    assert len(df) == len(matches)
    assert {"EloDiff", "FormPtsDiff", "FormGDDiff"} <= set(df.columns)


def test_list_teams(matches):
    assert data.list_teams(matches) == ["Bayern Munich", "Dortmund", "Mainz"]


def test_season_codes():
    assert data.season_code(2024) == "2425"
    assert data.season_code(2009) == "0910"
    assert data.season_label(2024) == "2024/25"
