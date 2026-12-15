import pandas as pd
import pytest

from anstoss import features, leagues, questions
from anstoss.questions import Condition, Question, evaluate


@pytest.fixture
def view():
    rows = [  # home, away, full time, half time, corners
        ("A", "B", 2, 1, 0, 1, 10, 2), ("B", "C", 0, 0, 0, 0, 4, 4), ("C", "A", 0, 3, 0, 1, 6, 8),
        ("B", "A", 1, 0, 1, 0, 3, 9), ("C", "B", 1, 1, 1, 0, None, None), ("A", "C", 1, 2, 1, 0, 7, 1),
    ]
    matches = pd.DataFrame(rows, columns=["HomeTeam", "AwayTeam", "FTHG", "FTAG", "HTHG", "HTAG", "HC", "AC"])
    matches["Date"] = pd.date_range("2024-08-24", periods=len(rows), freq="7D")
    matches["SeasonStart"], matches["Season"], matches["MatchId"] = 2024, "2024/25", matches.index
    team_view = features.to_team_view(matches)
    return questions.prepare(team_view, features.season_tables(team_view), "D1")


def values(answer, key="Team"):
    return dict(zip(answer.ranking[key], answer.ranking["Value"]))


def test_average_ignores_matches_without_data(view):
    answer = evaluate(view, Question(min_matches=1))
    assert values(answer) == {"A": 8.5, "B": 3.0, "C": pytest.approx(11 / 3)}
    assert list(answer.ranking["Team"]) == ["A", "C", "B"] and answer.missing == pytest.approx(1 / 6)


def test_conditions_are_chained(view):
    comeback = Question(measure="wins", min_matches=1, conditions=(Condition("halftime", value="behind"),))
    assert values(evaluate(view, comeback)) == {"A": 50, "B": 0, "C": 50}
    away = Question(measure="wins", min_matches=1, conditions=(*comeback.conditions, Condition("venue", value="away")))
    assert values(evaluate(view, away)) == {"A": 0, "B": 0, "C": 100}


def test_same_field_can_be_a_range(view):
    between = (Condition("corners", "ge", 3), Condition("corners", "le", 8))
    answer = evaluate(view, Question(measure=questions.MATCHES, total=True, conditions=between))
    assert values(answer) == {"A": 2, "B": 2, "C": 2}


def test_share_of_matches_only_counts_known_ones(view):
    answer = evaluate(view, Question(measure=questions.MATCHES, min_matches=1, conditions=(Condition("corners", "ge", 4),)))
    assert values(answer) == {"A": 100, "B": pytest.approx(100 / 3), "C": pytest.approx(200 / 3)}


def test_shared_values_count_once_per_match(view):
    goals = sum(view.loc[view["IsHome"], "GoalsFor"] + view.loc[view["IsHome"], "GoalsAgainst"])
    for measure in ("goals", "total_goals"):
        assert values(evaluate(view, Question("league", measure, total=True)), "League") == {"D1": goals}
    draws = Question("league", questions.MATCHES, total=True, conditions=(Condition("result", value="d"),))
    assert values(evaluate(view, draws), "League") == {"D1": 2}
    assert len(evaluate(view, Question("match", "total_goals")).ranking) == 6


def test_previous_match_and_minimum(view):
    after_win = Question(measure="points", min_matches=1, conditions=(Condition("previous", value="w"),))
    assert values(evaluate(view, after_win)) == {"A": 1.5, "B": 1}
    assert evaluate(view, Question(min_matches=5)).left_out == 3


def test_ascending_and_ties(view):
    ranking = evaluate(view, Question(measure="draws", total=True, ascending=True)).ranking
    assert list(zip(ranking["Team"], ranking["Rank"])) == [("A", 1), ("B", 2), ("C", 2)]


def test_no_match_left(view):
    assert evaluate(view, Question(conditions=(Condition("goals", "ge", 50),))).ranking.empty
    assert evaluate(view, Question(leagues=("E0",))).ranking.empty
    too_few = evaluate(view, Question(min_matches=200))
    assert too_few.ranking.empty and too_few.left_out == 3


@pytest.mark.parametrize("subject", questions.SUBJECTS)
def test_every_measure_and_condition_works(view, subject):
    for measure in questions.measures_for(subject):
        for total in (False, True):
            evaluate(view, Question(subject, measure, total, min_matches=1))
    for field, definition in questions.CONDITIONS.items():
        options = getattr(definition, "options", None)
        for value in options or (["A"] if options is not None else [1]):
            evaluate(view, Question(subject, "goals", conditions=(Condition(field, value=value),)))


@pytest.mark.parametrize("question", [Question(), Question("match", "corners", ascending=True), Question(
    measure="wins", conditions=(Condition("venue", value="away"), Condition("halftime", value="behind"))), Question(
    "club_season", "goals", True, (Condition("opponent", value="Nott'm Forest"), Condition("goal_difference", "le", -3)),
    ("D1", "E0"), 2010, 2020, True, 50)])
def test_links_keep_the_question(question):
    params = {key: value for key, value in questions.to_params(question).items() if value}
    assert questions.from_params(params, leagues.LEAGUES) == question


def test_broken_links_fall_back():
    params = {"rank": "x", "measure": "x", "where": "x~goals.ge.x~goals.x.1~goals.ge.999~venue.eq.x~venue.eq.home", "leagues": "X-D1",
              "from": "abc", "min": "3"}
    assert questions.from_params(params, leagues.LEAGUES) == Question(conditions=(Condition("venue", value="home"),), leagues=("D1",))
