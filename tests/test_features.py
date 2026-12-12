import pandas as pd
import pytest

from anstoss import clubs, data, features, labels, model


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
    assert table.loc["Bayern Munich", "Pts"] == 11
    assert table.loc["Mainz", "Pts"] == 7
    assert table.loc["Bayern Munich", "Pos"] == 1


def test_form_uses_only_past_matches(matches):
    view = features.add_rolling_form(features.to_team_view(matches), window=5)
    mainz = view[view["Team"] == "Mainz"].sort_values("Date")
    # The first 3 matches lack enough history (min_periods=3)
    assert mainz["FormPts"].iloc[:3].isna().all()
    # 4th match: mean of D, W, W = (1+3+3)/3; the current match does NOT count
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


def test_fixture_prediction(matches):
    later = matches.assign(
        Date=matches["Date"] + pd.DateOffset(years=1), SeasonStart=2025, Season="2025/26"
    )
    both = pd.concat([matches, later], ignore_index=True)
    both["MatchId"] = both.index
    train = model.usable_matches(features.build_match_features(both))
    assert set(train["SeasonStart"]) == {2025}

    p = model.predict_fixture(
        model.train_model(train),
        features.compute_elo(both).attrs["final_ratings"],
        features.to_team_view(both),
        "Mainz", "Dortmund",
    )
    assert set(p) == {"H", "D", "A"}
    assert sum(p.values()) == pytest.approx(1)


def test_every_club_has_a_name_and_a_crest():
    assert set(labels.TEAM_NAMES) == set(clubs.CLUBS)
    assert all(club.crest.startswith("https://") for club in clubs.CLUBS.values())


@pytest.mark.parametrize("digits", [0, 1])
@pytest.mark.parametrize("shares", [(0.104, 0.194, 0.702), (1, 1, 1), (0.105, 0.195, 0.7), (1, 0, 0), (143, 78, 85)])
def test_rounded_percentages_add_up_to_100(shares, digits):
    rounded = labels.rounded_percentages(shares, digits)
    assert sum(rounded) == pytest.approx(100)
    for value, share in zip(rounded, shares):
        assert abs(value - share / sum(shares) * 100) < 10**-digits


def test_rounded_percentages_without_matches():
    assert labels.rounded_percentages([0, 0, 0]) == [0, 0, 0]
