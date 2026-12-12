"""Streamlit dashboard. Start with: uv run streamlit run app.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import altair as alt
import pandas as pd
import streamlit as st

from anstoss import config, data, features, labels, model
from anstoss.labels import team_name
from anstoss.plotting import BLUE, GRAY, GRID, ORANGE, TEXT_SECONDARY

MATCHES_PER_SEASON = 34
MIN_MEETINGS = 10
GERMAN_NUMBERS = {"number": {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["", " €"]}}


@st.cache_data(ttl="6h", show_spinner="Lade Bundesliga-Daten …")
def load_data():
    """Refresh the current season, then load everything. Falls back to local files when offline."""
    data.download_seasons()
    matches = data.load_matches()
    return matches, features.to_team_view(matches)


@st.cache_data(show_spinner=False)
def load_positions(team_view, team):
    return features.team_positions(team_view, team)


@st.cache_resource(ttl="6h", show_spinner="Trainiere Modell …")
def load_model(matches):
    """Forecast model on all matches, plus its hit rate on the last two completed seasons."""
    usable = model.usable_matches(features.build_match_features(matches))
    completed = sorted(s for s in usable["SeasonStart"].unique() if s < data.current_season_start())
    first_test = completed[-2]
    train = usable[usable["SeasonStart"] < first_test]
    test = usable[usable["SeasonStart"].isin(completed[-2:])]
    predicted = model.train_model(train).predict(test[model.FEATURES])
    scores = {"model": (predicted == test["FTR"]).mean(), "home": (test["FTR"] == "H").mean()}
    ratings = features.compute_elo(matches).attrs["final_ratings"]
    return model.train_model(usable), ratings, scores


def number(value, digits=2):
    return f"{value:.{digits}f}".replace(".", ",")


def percent(value):
    return f"{value * 100:.0f} %"


def show(chart, height=320):
    st.altair_chart(
        chart.properties(height=height)
        .configure(locale=GERMAN_NUMBERS)
        .configure_axis(gridColor=GRID, domainColor=GRID, tickColor=GRID,
                        labelColor=TEXT_SECONDARY, titleColor=TEXT_SECONDARY)
        .configure_legend(orient="top", title=None)
    )


def table(df, **kwargs):
    with st.expander("Als Tabelle anzeigen"):
        st.dataframe(df, **kwargs)


def season_lines(df, value, title, fmt, colors, domain=None):
    """One line per series over the seasons. Missing seasons stay visible as gaps."""
    base = alt.Chart(df).encode(
        x=alt.X("Season:N", title=None, axis=alt.Axis(labelAngle=-45)),
        y=alt.Y(f"{value}:Q", title=title,
                scale=alt.Scale(domain=domain) if domain else alt.Scale(zero=False)),
        color=alt.Color("Series:N", scale=alt.Scale(domain=list(colors), range=list(colors.values()))),
        tooltip=[alt.Tooltip("Season:N", title="Saison"), alt.Tooltip("Series:N", title="Reihe"),
                 alt.Tooltip(f"{value}:Q", title=title, format=fmt)],
    )
    return base.mark_line(strokeWidth=2) + base.mark_circle(size=70, opacity=1)


def club_tab(team_view, team, seasons):
    games = team_view[team_view["Team"] == team]
    positions = load_positions(team_view, team)
    latest = positions.iloc[-1]
    full = positions[positions["Played"] == MATCHES_PER_SEASON]

    cols = st.columns(4)
    cols[0].metric(f"Platz {latest['Season']}", f"{latest['Pos']}.")
    cols[1].metric(f"Punkte {latest['Season']}", f"{latest['Pts']}", help=f"Nach {latest['Played']} Spielen")
    if not full.empty:
        best = full.loc[full["Pos"].idxmin()]
        cols[2].metric("Beste Saison", f"{best['Pos']}. ({best['Season']})", help="Nur abgeschlossene Saisons ab 2005/06")
    cols[3].metric("Saisons in der 1. Liga", len(positions), help="Seit 2005/06, inklusive der laufenden")

    st.subheader("Tabellenplatz je Saison")
    by_season = positions.set_index("Season").reindex(seasons).rename_axis("Season").reset_index()
    # Both layers need the same scale, otherwise Vega merges the domains into an empty chart
    position_axis = {
        "title": "Platz",
        "scale": alt.Scale(domain=[0.5, 18.5], reverse=True, nice=False, zero=False),
        "axis": alt.Axis(values=[1, 4, 7, 10, 13, 16, 18]),
    }
    base = alt.Chart(by_season).encode(
        x=alt.X("Season:N", title=None, axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("Pos:Q", **position_axis),
        tooltip=[alt.Tooltip("Season:N", title="Saison"), alt.Tooltip("Pos:Q", title="Platz"),
                 alt.Tooltip("Pts:Q", title="Punkte"), alt.Tooltip("Played:Q", title="Spiele")],
    )
    zone = alt.Chart(pd.DataFrame({"top": [15.5], "bottom": [18.5]})).mark_rect(color=ORANGE, opacity=0.1).encode(
        y=alt.Y("top:Q", **position_axis), y2="bottom:Q")
    show(zone + base.mark_line(color=BLUE, strokeWidth=2) + base.mark_circle(color=BLUE, size=70, opacity=1))
    st.caption("Orange hinterlegt: Plätze 16 bis 18 (Relegation und Abstieg). "
               "Lücken: Saisons außerhalb der 1. Liga. Die laufende Saison zeigt den aktuellen Stand.")
    table(labels.localize(positions), hide_index=True)

    st.subheader("Punkte pro Spiel: Heim und auswärts")
    ppg = games.groupby(["Season", "IsHome"])["Points"].mean().unstack().reindex(seasons)
    ppg = ppg.rename(columns={True: "Heim", False: "Auswärts"})[["Heim", "Auswärts"]].rename_axis("Season")
    long = ppg.reset_index().melt("Season", var_name="Series", value_name="PPG")
    show(season_lines(long, "PPG", "Punkte pro Spiel", ".2f", {"Heim": BLUE, "Auswärts": ORANGE}, [0, 3]))
    table(ppg.dropna(how="all").round(2).rename_axis("Saison"))

    st.subheader("Lieblings- und Angstgegner")
    opponents = games.groupby("Opponent").agg(
        Played=("Points", "size"),
        Wins=("Result", lambda r: (r == "W").sum()),
        Draws=("Result", lambda r: (r == "D").sum()),
        Losses=("Result", lambda r: (r == "L").sum()),
        PPG=("Points", "mean"),
    ).query("Played >= @MIN_MEETINGS").sort_values("PPG", ascending=False)
    if opponents.empty:
        st.info(f"Noch kein Gegner mit mindestens {MIN_MEETINGS} Duellen seit 2005/06.")
        return
    opponents.index = opponents.index.map(team_name)
    opponents.index.name = "Opponent"
    bars = alt.Chart(opponents.reset_index()).mark_bar(color=BLUE, cornerRadiusEnd=4, size=14).encode(
        x=alt.X("PPG:Q", title="Punkte pro Spiel", scale=alt.Scale(domain=[0, 3])),
        y=alt.Y("Opponent:N", title=None, sort=None, axis=alt.Axis(labelLimit=220)),
        tooltip=[alt.Tooltip("Opponent:N", title="Gegner"), alt.Tooltip("PPG:Q", title="Punkte pro Spiel", format=".2f"),
                 alt.Tooltip("Wins:Q", title="Siege"), alt.Tooltip("Draws:Q", title="Remis"),
                 alt.Tooltip("Losses:Q", title="Niederlagen")],
    )
    show(bars, height=24 * len(opponents) + 50)
    st.caption(f"Nur Gegner mit mindestens {MIN_MEETINGS} Duellen seit 2005/06. "
               f"Durchschnitt gegen alle Gegner: {number(games['Points'].mean())} Punkte pro Spiel.")
    table(labels.localize(opponents.round(2)))


def home_advantage_tab(matches):
    names = {"H": "Heimsieg", "D": "Remis", "A": "Auswärtssieg"}
    shares = (matches.groupby("Season")["FTR"].value_counts(normalize=True).unstack()[list(names)] * 100)
    shares = shares.rename(columns=names)
    overall = matches["FTR"].value_counts(normalize=True)

    for col, (key, name) in zip(st.columns(3), names.items()):
        col.metric(name, percent(overall[key]), help="Anteil aller Spiele seit 2005/06")

    st.subheader("Spielausgänge je Saison")
    long = shares.reset_index().melt("Season", var_name="Series", value_name="Share")
    show(season_lines(long, "Share", "Anteil der Spiele (%)", ".1f",
                      dict(zip(names.values(), [BLUE, GRAY, ORANGE])), [0, 60]), height=380)
    st.caption("2020/21 wurde fast komplett ohne Zuschauer gespielt. Die letzte Saison läuft eventuell noch.")
    table(shares.round(1).rename_axis("Saison"))


def forecast_tab(matches, team_view, team):
    outcome_model, ratings, scores = load_model(matches)
    current = sorted(data.list_teams(matches, season_start=matches["SeasonStart"].max()), key=team_name)
    home_default = team if team in current else current[0]

    left, right = st.columns(2)
    home = left.selectbox("Heimteam", current, index=current.index(home_default), format_func=team_name)
    rivals = [t for t in current if t != home]
    away_default = "Bayern Munich" if "Bayern Munich" in rivals else rivals[0]
    away = right.selectbox("Auswärtsteam", rivals, index=rivals.index(away_default), format_func=team_name)
    if team not in current:
        st.info(f"{team_name(team)} spielt aktuell nicht in der 1. Liga. Zur Auswahl stehen nur aktuelle Erstligisten.")

    p = model.predict_fixture(outcome_model, ratings, team_view, home, away)
    cols = st.columns(3)
    cols[0].metric(f"Sieg {team_name(home)}", percent(p["H"]))
    cols[1].metric("Remis", percent(p["D"]))
    cols[2].metric(f"Sieg {team_name(away)}", percent(p["A"]))

    st.subheader("Grundlage der Prognose")
    rows = []
    for t in (home, away):
        pts, gd = model.recent_form(team_view, t)
        rows.append({"Team": team_name(t), "Elo-Rating": round(ratings[t]),
                     "Punkte/Spiel (letzte 5)": number(pts, 1), "Tordifferenz/Spiel (letzte 5)": number(gd, 1)})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(f"In den letzten zwei abgeschlossenen Saisons lag das Modell bei {percent(scores['model'])} der Spiele richtig. "
               f"Immer auf Heimsieg zu tippen hätte {percent(scores['home'])} gebracht. "
               "Verletzungen, Sperren und Transfers kennt das Modell nicht.")


def main():
    st.set_page_config(page_title="anstoss", page_icon="⚽", layout="wide")
    try:
        matches, team_view = load_data()
    except FileNotFoundError:
        st.error("Keine Daten vorhanden und der Download ist fehlgeschlagen. Prüfe die Internetverbindung und lade neu.")
        st.stop()

    teams = sorted(data.list_teams(matches), key=team_name)
    with st.sidebar:
        st.title("anstoss")
        team = st.selectbox("Verein", teams, index=teams.index(config.TEAM) if config.TEAM in teams else 0,
                            format_func=team_name)
        if st.button("Daten aktualisieren"):
            load_data.clear()
            st.rerun()
        st.caption(f"Letztes Spiel in den Daten: {matches['Date'].max():%d.%m.%Y}  \nQuelle: football-data.co.uk")

    st.title(team_name(team))
    club, home_advantage, forecast = st.tabs(["Verein", "Heimvorteil", "Prognose"])
    with club:
        club_tab(team_view, team, sorted(matches["Season"].unique()))
    with home_advantage:
        home_advantage_tab(matches)
    with forecast:
        forecast_tab(matches, team_view, team)


main()
