"""Outcome model (H/D/A): training and predictions for upcoming fixtures."""

from __future__ import annotations

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = ["EloDiff", "FormPtsDiff", "FormGDDiff"]


def usable_matches(match_features: pd.DataFrame) -> pd.DataFrame:
    """Drop the first season (Elo has not settled yet) and rows without form history."""
    settled = match_features["SeasonStart"] > match_features["SeasonStart"].min()
    return match_features[settled].dropna(subset=FEATURES)


def train_model(train: pd.DataFrame) -> Pipeline:
    """Fit the logistic regression on rows from usable_matches()."""
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    return model.fit(train[FEATURES], train["FTR"])


def recent_form(team_view: pd.DataFrame, team: str, window: int = 5) -> tuple[float, float]:
    """Points and goal difference per match over a team's last `window` matches."""
    last = team_view[team_view["Team"] == team].tail(window)
    return last["Points"].mean(), last["GoalsFor"].mean() - last["GoalsAgainst"].mean()


def predict_fixture(
    model: Pipeline,
    ratings: dict[str, float],
    team_view: pd.DataFrame,
    home: str,
    away: str,
) -> dict[str, float]:
    """Probabilities for H, D and A, based on current Elo ratings and recent form."""
    home_pts, home_gd = recent_form(team_view, home)
    away_pts, away_gd = recent_form(team_view, away)
    fixture = pd.DataFrame([{
        "EloDiff": ratings[home] - ratings[away],
        "FormPtsDiff": home_pts - away_pts,
        "FormGDDiff": home_gd - away_gd,
    }])[FEATURES]
    return dict(zip(model.classes_, model.predict_proba(fixture)[0].tolist()))
