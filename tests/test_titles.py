import pandas as pd

from anstoss import features, leagues, titles


def season(rows, start=2024):
    """Matches given as (home, away, home goals, away goals), a week apart."""
    matches = pd.DataFrame(rows, columns=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])
    matches["Date"] = pd.date_range(f"{start}-08-24", periods=len(rows), freq="7D")
    matches["SeasonStart"], matches["Season"], matches["MatchId"] = start, f"{start}/{(start + 1) % 100:02d}", matches.index
    return matches


def prepared(matches):
    team_view = features.to_team_view(matches)
    league = leagues.LEAGUES["D1"]
    return titles.prepare(team_view, features.season_tables(team_view, league), league)


def test_runs_before_the_match_are_those_of_the_opponent():
    # B loses three times, then plays C
    view = prepared(season([("A", "B", 1, 0), ("B", "A", 0, 2), ("A", "B", 3, 0), ("B", "C", 1, 0)]))
    last = view[view["MatchId"] == 3].set_index("Team")
    assert last.loc["C", "OpponentLossRun"] == 3 and last.loc["B", "OpponentLossRun"] == 0
    assert view.loc[(view["MatchId"] == 2) & (view["Team"] == "B"), "OpponentWinRun"].item() == 2


def test_first_half_of_the_season():
    view = prepared(season([("A", "B", 1, 0), ("B", "A", 0, 2)]))
    assert list(view.loc[view["Team"] == "A", "FirstHalf"]) == [True, False]


def test_equal_values_share_a_title(monkeypatch):
    monkeypatch.setattr(titles, "MIN_MATCHES", 1)
    # Every match ends 1:1, so all clubs have the same share of draws
    view = prepared(season([("A", "B", 1, 1), ("B", "C", 1, 1), ("C", "A", 1, 1)]))
    held = titles.holders(view)
    assert all("Remis-König" in held[team] for team in "ABC")
    assert "Beton" not in held["A"]


def test_too_few_matches_hold_no_title():
    view = prepared(season([("A", "B", 1, 1), ("B", "C", 0, 0)]))
    assert titles.holders(view) == {}


def test_combined_rates_need_both_parts(monkeypatch):
    monkeypatch.setattr(titles, "MIN_MATCHES", 1)
    # A only plays at home, so it has no away rate and cannot hold Heimmacht
    view = prepared(season([("A", "B", 2, 0), ("A", "C", 2, 0), ("B", "C", 1, 0), ("C", "B", 0, 1)]))
    held = titles.holders(view)
    assert "Heimmacht" not in held.get("A", []) and "Heimmacht" in held["B"]


def test_giant_killers_are_not_strong_themselves(monkeypatch):
    monkeypatch.setattr(titles, "MIN_MATCHES", 1)
    # A wins the league, so its own wins never count; C's win over A does
    view = prepared(season([("A", "B", 2, 0), ("B", "A", 0, 1), ("C", "A", 1, 0), ("A", "C", 3, 0), ("B", "C", 2, 0), ("C", "B", 0, 2)]))
    assert view.loc[view["Team"] == "A", "OwnThird"].eq("top").all()
    held = titles.holders(view)
    assert "Riesentöter" in held["C"] and "Riesentöter" not in held.get("A", [])


def test_rankings_carry_the_value_of_every_part():
    view = prepared(season([("A", "B", 2, 0), ("A", "C", 2, 0), ("B", "C", 1, 0), ("C", "B", 0, 1), ("B", "A", 1, 1)]))
    ranking = titles.rankings(view, min_matches=1)["Heimmacht"]
    assert ranking["Team"][0] == "A" and ranking["Parts"][0] == (3.0, 1.0) and ranking["Value"][0] == 2.0
    assert (ranking["Value"] > 0).all() and list(ranking["Rank"]) == sorted(ranking["Rank"])
    assert titles.rankings(view, min_matches=50)["Heimmacht"].empty


def test_equal_shares_go_to_the_club_with_more_hits():
    # A and B both drew half of their matches, but B played twice as many
    view = prepared(season([("A", "C", 1, 1), ("A", "C", 2, 0), ("B", "D", 0, 0), ("B", "D", 1, 1), ("D", "B", 1, 0), ("B", "D", 3, 0)]))
    ranking = titles.rankings(view, min_matches=1)["Remis-König"].set_index("Team")
    assert ranking.loc["A", "Value"] == ranking.loc["B", "Value"] == 0.5
    assert ranking.loc["B", "Rank"] < ranking.loc["A", "Rank"]


def test_every_title_has_its_own_icon():
    assert len({title.icon for title in titles.TITLES}) == len(titles.TITLES)
    assert all(titles.icon(title.icon).startswith("<svg") for title in titles.TITLES)
