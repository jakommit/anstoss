import json
import re

import pandas as pd
import pytest

from anstoss import builder, charts, clubs, data, dna, features, labels, leagues, model, records, simulation, situations, standings, theme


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


def test_club_reference():
    names = [club.name for club in clubs.CLUBS.values()]
    assert len(names) == len(set(names))
    for club in clubs.CLUBS.values():
        for crest in (club.crest, club.crest_dark):
            assert crest is None or crest.startswith("https://")
        assert re.fullmatch("#[0-9a-f]{6}", club.primary) and re.fullmatch("#[0-9a-f]{6}", club.secondary)


def test_official_tables_use_known_clubs_and_are_consistent():
    tables = json.loads(leagues.TABLES_FILE.read_text(encoding="utf-8"))
    assert set(tables) <= set(leagues.LEAGUES)
    for seasons in tables.values():
        for rows in seasons.values():
            assert {row[0] for row in rows} <= set(clubs.CLUBS)
            assert len({row[0] for row in rows}) == len(rows)
            assert all(points <= 3 * won + drawn for _, won, drawn, _, _, _, points in rows)


def test_relegation_zone_changes_over_time():
    ligue_1 = leagues.LEAGUES["F1"]
    assert [ligue_1.relegation_from(year) for year in (2005, 2018, 2022, 2026)] == [18, 18, 17, 16]


def test_head_to_head_decides_before_goal_difference():
    rows = [("A", "B", 1, 0), ("B", "A", 0, 0), ("A", "C", 0, 1), ("C", "A", 0, 0), ("B", "C", 5, 0), ("C", "B", 0, 0)]
    df = pd.DataFrame(rows, columns=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])
    df = df.assign(Date=pd.Timestamp("2030-08-01"), SeasonStart=2030, Season="2030/31", MatchId=df.index)
    view = features.to_team_view(df)
    # All three have 5 points; the deduction leaves only A and B level
    rules = leagues.League("X", "", "", "", "", {2005: 3}, head_to_head=True, deductions={(2030, "C"): 1})
    by_rules = features.league_table(view, "2030/31", rules)
    assert list(features.league_table(view, "2030/31").index)[0] == "B"  # better goal difference
    assert list(by_rules.index) == ["A", "B", "C"]                       # A won the direct comparison
    assert by_rules.loc["C", "Pts"] == 4


def test_rows_with_surplus_fields_are_kept(tmp_path):
    path = tmp_path / "D1_0708.csv"
    path.write_text("Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\n"
                    "D1,10/08/07,Mainz ,Dortmund,1,0,H\nD1,11/08/07,Dortmund,Mainz,2,2,D,,\n")
    loaded = data.load_matches("D1", raw_dir=tmp_path)
    assert list(loaded["HomeTeam"]) == ["Mainz", "Dortmund"]


@pytest.mark.parametrize("digits", [0, 1])
@pytest.mark.parametrize("shares", [(0.104, 0.194, 0.702), (1, 1, 1), (0.105, 0.195, 0.7), (1, 0, 0), (143, 78, 85)])
def test_rounded_percentages_add_up_to_100(shares, digits):
    rounded = labels.rounded_percentages(shares, digits)
    assert sum(rounded) == pytest.approx(100)
    for value, share in zip(rounded, shares):
        assert abs(value - share / sum(shares) * 100) < 10**-digits


def test_rounded_percentages_without_matches():
    assert labels.rounded_percentages([0, 0, 0]) == [0, 0, 0]


def test_club_colours_stand_out_in_dark_mode():
    for club in clubs.CLUBS.values():
        assert theme.LIGHT.line_colors(club) == (club.primary, club.secondary)
        primary, secondary = theme.DARK.line_colors(club)
        assert primary != secondary
        for color in (primary, secondary):
            assert theme.contrast(color, theme.DARK.background) >= theme.MIN_CONTRAST


@pytest.fixture
def rich_view(matches):
    """Team view with half-time scores and odds; the odds are fair, i.e. without a margin."""
    return features.to_team_view(matches.assign(
        HTHG=[0, 1, 0, 0, 2, 0, 0], HTAG=[1, 0, 0, 1, 0, 0, 1],
        B365H=[5, 1.25, 2, 2.5, 1.25, 4, 10], B365D=[5, 10, 4, 5, 10, 4, 5], B365A=[1 / 0.6, 10, 4, 2.5, 10, 2, 1 / 0.7]))


def test_expected_points_come_from_the_odds(rich_view):
    first = rich_view[(rich_view["MatchId"] == 0) & (rich_view["Team"] == "Mainz")].iloc[0]
    assert first["WinProb"] == pytest.approx(0.2) and first["ExpectedPoints"] == pytest.approx(0.8)
    season = dna.market_seasons(rich_view[rich_view["Team"] == "Mainz"]).iloc[0]
    assert season["Points"] == 7 and season["Diff"] == pytest.approx(season["Points"] - season["Expected"])


def test_statistics_do_not_need_odds_or_half_time_scores(matches):
    view = features.to_team_view(matches)
    assert dna.market_seasons(view).empty
    assert all(group.empty for group in dna.surprises(view))
    assert builder.evaluate(builder.select(view, builder.Query(half_time="Rückstand")), "Mainz", builder.Query()).empty


def test_surprises_are_the_least_likely_results(rich_view):
    wins, losses = dna.surprises(rich_view[rich_view["Team"] == "Mainz"], count=1)
    assert wins.iloc[0]["Opponent"] == "Dortmund" and wins.iloc[0]["Prob"] == pytest.approx(0.25)
    assert losses.iloc[0]["Prob"] == pytest.approx(0.7)


def test_builder_combines_filters(rich_view):
    query = builder.Query(half_time="Rückstand", venue="Heim")
    result = builder.evaluate(builder.select(rich_view, query), "Mainz", query)
    # At home behind at half-time: draw against Bayern, win against Dortmund, defeat against Bayern
    assert result["Matches"].tolist() == [3]
    assert result["Value"].iloc[0] == pytest.approx(4 / 3)


@pytest.mark.parametrize("grouping", builder.GROUPINGS)
def test_builder_groupings_cover_every_match(rich_view, grouping):
    query = builder.Query("Siegquote", grouping)
    selected = builder.select(rich_view, query)
    assert builder.evaluate(selected, "Mainz", query)["Matches"].sum() <= 5
    if grouping not in ("Rolle",):  # equal odds have no favourite
        assert builder.evaluate(selected, "Mainz", query)["Matches"].sum() == 5


def _season(start, results):
    """Double round robin of four teams; A wins the first `results` of its matches and loses the rest."""
    pairs = [(home, away) for home in "ABCD" for away in "ABCD" if home != away]
    rows, seen = [], 0
    for day, (home, away) in enumerate(pairs):
        goals = (1, 1)
        if "A" in (home, away):
            goals = (1, 0) if (home == "A") == (seen < results) else (0, 1)
            seen += 1
        rows.append((pd.Timestamp(start, 8, 1) + pd.Timedelta(days=day), home, away, *goals))
    return pd.DataFrame(rows, columns=["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]).assign(
        SeasonStart=start, Season=data.season_label(start))


def test_season_twin_is_the_most_similar_completed_season():
    matches = pd.concat([_season(2020, 6), _season(2021, 3), _season(2022, 3)], ignore_index=True)
    view = features.to_team_view(matches.assign(MatchId=matches.index))
    result = dna.season_twins(view, "A", count=1)
    assert result.season == "2022/23" and result.course[-1] == 9
    assert result.twins[0][:2] == ("A", "2021/22")


def test_spread_keeps_order_and_gap():
    placed = charts.spread([52, 41, 52.5], 4)
    assert placed[1] == 41 and placed[2] - placed[0] == pytest.approx(4)


def _games(*scores, starts=None):
    """One club's matches from (goals for, goals against), one per week."""
    df = pd.DataFrame(scores, columns=["GoalsFor", "GoalsAgainst"])
    return df.assign(Team="A", Opponent="B", IsHome=True, SeasonStart=starts or 2020,
                     Date=pd.date_range("2020-08-01", periods=len(df), freq="7D"),
                     Result=["W" if a > b else "D" if a == b else "L" for a, b in scores])


def test_streaks():
    result = records.streaks(_games((1, 0), (2, 0), (0, 0), (0, 1), (1, 0), (3, 1))).set_index("Label")
    assert result.loc["Siege", ["Record", "Current"]].tolist() == [2, 2]
    assert result.loc["Siege", "From"] == pd.Timestamp("2020-08-29")  # the later one of two equal streaks
    assert result.loc["Ungeschlagen", ["Record", "Current"]].tolist() == [3, 2]
    assert result.loc["Sieglos", ["Record", "Current"]].tolist() == [2, 0]


def test_streaks_end_with_a_season_in_another_league():
    games = _games((1, 0), (1, 0), (1, 0), starts=[2020, 2022, 2023])
    assert records.streaks(games).set_index("Label").loc["Siege", "Record"] == 2


def test_record_matches():
    found = dict(records.record_matches(_games((4, 0), (5, 1), (0, 2), (2, 2))))
    assert tuple(found["Höchster Heimsieg"][["GoalsFor", "GoalsAgainst"]]) == (5, 1)  # same margin, more goals
    assert "Höchster Auswärtssieg" not in found


def test_scorelines_count_every_match_once(matches):
    view = features.to_team_view(matches)
    scores = records.scorelines(view, "Mainz")
    assert scores["Count"].sum() == 5 and scores["League"].sum() == len(view)
    assert len(scores) == (records.GRID_GOALS + 1) ** 2


def _round_robin(teams):
    """Complete double round robin in which the team listed first always wins 1:0."""
    rows = [(home, away, int(teams.index(home) < teams.index(away)), int(teams.index(home) > teams.index(away)))
            for home in teams for away in teams if home != away]
    df = pd.DataFrame(rows, columns=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])
    df["FTR"] = ["H" if h > a else "A" for h, a in zip(df["FTHG"], df["FTAG"])]
    df["Date"] = pd.date_range("2024-08-01", periods=len(df), freq="D")
    return df.assign(SeasonStart=2024, Season="2024/25", MatchId=df.index)


GOALS = simulation.GoalModel(home=(0.4, 0.0015), away=(0.2, -0.0015))


def test_simulation_chances_add_up_and_favour_the_strong():
    season = _round_robin(list("ABCDEF")).head(12)
    ratings = dict(zip("ABCDEF", (1700, 1600, 1500, 1500, 1400, 1300)))
    table = simulation.simulate_season(season, ratings, GOALS, runs=500)
    places = table.drop(columns="Points")
    assert places.sum(axis=1).round(9).eq(1).all() and places.sum(axis=0).round(9).eq(1).all()
    assert places[1].idxmax() == "A" and places[6].idxmax() == "F"


def test_simulation_of_a_finished_season_returns_its_table():
    season = _round_robin(list("ABCD"))
    assert simulation.remaining_fixtures(season) == [] and not simulation.can_simulate(season)
    table = simulation.simulate_season(season, dict.fromkeys("ABCD", 1500), GOALS, runs=10)
    assert [table.loc[team, place] for place, team in enumerate("ABCD", 1)] == [1, 1, 1, 1]


def test_simulation_applies_deductions_and_head_to_head():
    season = _round_robin(list("ABCD"))
    # A drops from 18 to 12 points, level with B, but won both duels
    league = leagues.League("X", "X", "X", "#000000", "", {2005: 4}, head_to_head=True, deductions={(2024, "A"): 6})
    table = simulation.simulate_season(season, dict.fromkeys("ABCD", 1500), GOALS, league, runs=10)
    assert table.loc["A", "Points"] == 12 and table.loc["A", 1] == 1


def test_partial_tables_split_the_season():
    view = features.to_team_view(_round_robin(list("ABCD")).assign(HTHG=0, HTAG=0))
    full = features.league_table(view, "2024/25")
    for first, second in (("Heimtabelle", "Auswärtstabelle"), ("Hinrunde", "Rückrunde")):
        parts = [standings.partial_table(view, "2024/25", name) for name in (first, second)]
        assert (parts[0]["Pts"] + parts[1]["Pts"]).reindex(full.index).equals(full["Pts"])
    assert (standings.partial_table(view, "2024/25", "Halbzeittabelle")["D"] == 6).all()


def test_position_course_ends_with_the_table():
    view = features.to_team_view(_round_robin(list("ABCD")))
    table = features.league_table(view, "2024/25")
    course = standings.position_course(view, "2024/25", table)
    last = course[course["Match"] == 6].set_index("Team")
    assert last["Pos"].to_dict() == table["Pos"].to_dict() and last["Points"].to_dict() == table["Pts"].to_dict()
    assert (course.groupby("Match")["Pos"].apply(sorted).map(tuple) == (1, 2, 3, 4)).all()


def test_all_time_table_and_record_seasons():
    tables = features.season_tables(features.to_team_view(_round_robin(list("ABCD")))).assign(Finished=True)
    total = standings.all_time_table(tables)
    assert total.loc["A", ["Titles", "Seasons", "Pts"]].tolist() == [1, 1, 18]
    records_by_label = {label: (row["Team"], value) for label, row, value, _ in standings.record_seasons(tables)}
    assert records_by_label["Größter Vorsprung"] == ("A", "6")
    assert records_by_label["Punktbester Letzter"] == ("D", "0")


def test_trend_needs_data():
    season = _round_robin(list("ABCD"))
    assert standings.trend(season, "Tore").tolist() == [1.0]
    assert standings.trend(season, "Gelbe Karten").isna().all()
    assert standings.trend(season, "Favoritensiege").isna().all()


def test_elo_course_ends_with_the_current_rating(matches):
    elo = features.compute_elo(matches)
    course = features.elo_course(matches, elo, "Mainz")
    assert len(course) == 6 and course["Elo"].iloc[0] == 1500
    assert course["Elo"].iloc[-1] == elo.attrs["final_ratings"]["Mainz"]


def test_balance_by_half_time_and_previous_result(matches):
    view = features.to_team_view(matches.assign(HTHG=[0, 1, 0, 0, 2, 1, 0], HTAG=[1, 0, 0, 1, 0, 0, 0]))
    half_time = situations.by_half_time(view, "Mainz").set_index("Group")
    assert half_time.loc["Rückstand", ["Played", "W", "D", "L"]].tolist() == [3, 1, 1, 1]
    assert half_time["Played"].sum() == 5
    after = situations.after_result(view, "Mainz").set_index("Group")
    # Draw, win, win, 0:4 defeat, defeat: the first match has no predecessor, the heavy defeat counts twice
    assert after["Played"].to_dict() == {"Nach einem Sieg": 2, "Nach einem Remis": 1, "Nach einer Niederlage": 1,
                                         "Nach einer hohen Niederlage": 1}
    assert after.loc["Nach einem Sieg", "PPG"] == 1.5


def test_balance_by_opponent_strength(matches):
    view = features.to_team_view(matches)
    strength = situations.by_opponent_strength(view, features.season_tables(view), "Mainz").set_index("Group")
    assert strength["Played"].to_dict() == {"Oberes Drittel": 3, "Unteres Drittel": 2}
    assert strength.loc["Unteres Drittel", "PPG"] == 3


def test_turnarounds(matches):
    view = features.to_team_view(matches.assign(HTHG=[0, 1, 0, 0, 2, 1, 0], HTAG=[1, 0, 0, 1, 0, 0, 0]))
    rescued, wasted = situations.turnarounds(view[view["Team"] == "Mainz"])
    assert rescued["Opponent"].tolist() == ["Dortmund", "Bayern Munich"] and wasted.empty


@pytest.mark.parametrize("results, expected", [
    ("LWW", (2, "Siege in Folge")), ("LWD", (2, "Duelle ungeschlagen")), ("WLDL", (3, "Duelle sieglos")),
    ("WL", (1, "Niederlage im letzten Duell")), ("WDD", (3, "Duelle ungeschlagen")),
])
def test_current_run(results, expected):
    assert situations.current_run(pd.DataFrame({"Result": list(results)})) == expected


def test_balance_skips_situations_the_club_never_had(matches):
    view = features.to_team_view(matches)
    after = situations.after_result(view, "Bayern Munich")
    assert "Nach einer hohen Niederlage" not in after["Group"].tolist()
    assert after["Played"].dtype == int and after.notna().all().all()
