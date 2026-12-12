"""Streamlit dashboard. Start with: uv run streamlit run app.py"""

import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import altair as alt
import pandas as pd
import streamlit as st

from anstoss import clubs, config, data, features, labels, model
from anstoss.labels import team_name
from anstoss.plotting import DRAW, GRID, LOSS, RESULT_COLORS, TEXT_SECONDARY, WIN

HEADING_FONT = "font-family:Asimovian,sans-serif;font-weight:400"
FIGURE_FONT = "font-family:Barlow Condensed,sans-serif;font-weight:600"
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


def crest(team, size):
    url = clubs.get(team).crest
    if not url:
        return ""
    return (f'<img src="{escape(url)}" alt="" '
            f'style="width:{size}px;height:{size}px;object-fit:contain;flex:none">')


def club_header(team):
    """Crest and name above a stripe in the club's primary colour."""
    club = clubs.get(team)
    st.html(
        '<div style="display:flex;align-items:center;gap:20px;padding-bottom:16px">'
        f'{crest(team, 80)}'
        f'<h1 style="margin:0;padding:0;font-size:2.5rem;line-height:1.15;'
        f'{HEADING_FONT}">{escape(team_name(team))}</h1></div>'
        f'<div style="height:5px;border-radius:3px;background:{club.primary}"></div>'
    )


def fixture_header(home, away):
    def side(team):
        return ('<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:10px;'
                'text-align:center;font-weight:600;font-size:1.1rem">'
                f'{crest(team, 88)}<span>{escape(team_name(team))}</span></div>')
    st.html('<div style="display:flex;align-items:center;padding:20px 0 8px">'
            f'{side(home)}<span style="color:{TEXT_SECONDARY}">gegen</span>{side(away)}</div>')


def probability_bar(segments):
    """Segmented bar with a legend that carries the exact values."""
    bar = "".join(f'<div style="flex:{p:.4f} 0 0;background:{color}"></div>' for _, p, color in segments)
    legend = "".join(
        '<div style="display:flex;flex-direction:column;gap:2px">'
        '<span style="display:flex;align-items:center;gap:8px">'
        f'<i style="width:12px;height:12px;border-radius:3px;background:{color}"></i>{escape(name)}</span>'
        f'<span style="font-size:2.75rem;line-height:1.1;{FIGURE_FONT}">{percent(p)}</span></div>'
        for name, p, color in segments)
    st.html('<div style="display:flex;gap:2px;height:28px;border-radius:6px;overflow:hidden">' + bar + '</div>'
            '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:16px;padding-top:14px">'
            + legend + '</div>')


def result_bars(df, category, count, colors, *, horizontal=False):
    """100 % stacked bars of match results. `df` needs the columns Result, Order and Share."""
    cat_title = "Gegner" if horizontal else "Saison"
    cat = dict(title=None, sort=None)
    share = dict(stack="zero", title="Anteil der Spiele (%)", scale=alt.Scale(domain=[0, 100], nice=False))
    if horizontal:
        position = {"y": alt.Y(f"{category}:N", axis=alt.Axis(labelLimit=260), **cat), "x": alt.X("Share:Q", **share)}
    else:
        position = {"x": alt.X(f"{category}:N", axis=alt.Axis(labelAngle=-45), **cat), "y": alt.Y("Share:Q", **share)}
    return alt.Chart(df).mark_bar(stroke="white", strokeWidth=1.5).encode(
        **position,
        color=alt.Color("Result:N", sort=None, scale=alt.Scale(domain=list(colors), range=list(colors.values()))),
        order=alt.Order("Order:Q"),
        tooltip=[alt.Tooltip(f"{category}:N", title=cat_title), alt.Tooltip("Result:N", title="Ergebnis"),
                 alt.Tooltip(f"{count}:Q", title="Spiele"), alt.Tooltip("Share:Q", title="Anteil (%)", format=".1f")],
    )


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
    """One line per series over the seasons. Missing seasons stay visible as gaps.

    The second series gets hollow points, so the lines differ by more than colour.
    """
    base = alt.Chart(df).encode(
        x=alt.X("Season:N", title=None, axis=alt.Axis(labelAngle=-45)),
        y=alt.Y(f"{value}:Q", title=title,
                scale=alt.Scale(domain=domain) if domain else alt.Scale(zero=False)),
        color=alt.Color("Series:N", scale=alt.Scale(domain=list(colors), range=list(colors.values()))),
        tooltip=[alt.Tooltip("Season:N", title="Saison"), alt.Tooltip("Series:N", title="Reihe"),
                 alt.Tooltip(f"{value}:Q", title=title, format=fmt)],
    )
    second = alt.datum.Series == list(colors)[1]
    return (base.mark_line(strokeWidth=2.5)
            + base.transform_filter(~second).mark_point(size=60, filled=True, opacity=1)
            + base.transform_filter(second).mark_point(size=60, fill="white", strokeWidth=2, opacity=1))


def club_tab(team_view, team, seasons):
    club = clubs.get(team)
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
    zone = alt.Chart(pd.DataFrame({"top": [15.5], "bottom": [18.5]})).mark_rect(color=LOSS, opacity=0.1).encode(
        y=alt.Y("top:Q", **position_axis), y2="bottom:Q")
    show(zone + base.mark_line(color=club.primary, strokeWidth=2.5)
         + base.mark_circle(color=club.primary, size=75, opacity=1))
    st.caption("Rot hinterlegt: Plätze 16 bis 18 (Relegation und Abstieg). "
               "Lücken: Saisons außerhalb der 1. Liga. Die laufende Saison zeigt den aktuellen Stand.")
    table(labels.localize(positions), hide_index=True)

    st.subheader("Punkte pro Spiel: Heim und auswärts")
    ppg = games.groupby(["Season", "IsHome"])["Points"].mean().unstack().reindex(seasons)
    ppg = ppg.rename(columns={True: "Heim", False: "Auswärts"})[["Heim", "Auswärts"]].rename_axis("Season")
    long = ppg.reset_index().melt("Season", var_name="Series", value_name="PPG")
    show(season_lines(long, "PPG", "Punkte pro Spiel", ".2f", {"Heim": club.primary, "Auswärts": club.secondary}, [0, 3]))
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
    colors = {"Siege": WIN, "Remis": DRAW, "Niederlagen": LOSS}
    long = opponents.reset_index().rename(columns=labels.COLUMNS)
    long["Label"] = [f"{name}  ·  {number(ppg)}" for name, ppg in zip(long["Gegner"], long["PPG"])]
    long = long.melt(["Label", "Spiele"], list(colors), var_name="Result", value_name="Count")
    long["Share"] = long["Count"] / long["Spiele"] * 100
    long["Order"] = long["Result"].map(list(colors).index)
    show(result_bars(long, "Label", "Count", colors, horizontal=True), height=26 * len(opponents) + 80)
    st.caption("Die Zahl hinter dem Gegner sind die Punkte pro Spiel, danach ist auch sortiert. "
               f"Nur Gegner mit mindestens {MIN_MEETINGS} Duellen seit 2005/06. "
               f"Durchschnitt gegen alle Gegner: {number(games['Points'].mean())} Punkte pro Spiel.")
    table(labels.localize(opponents.round(2)))


def home_advantage_tab(matches):
    names = {"H": "Heimsieg", "D": "Remis", "A": "Auswärtssieg"}
    counts = matches.groupby("Season")["FTR"].value_counts().unstack()[list(names)].rename(columns=names)
    shares = counts.div(counts.sum(axis=1), axis=0) * 100
    overall = matches["FTR"].value_counts(normalize=True)

    probability_bar([(name, overall[key], RESULT_COLORS[key]) for key, name in names.items()])
    st.caption("Alle Bundesliga-Spiele seit 2005/06, unabhängig vom gewählten Verein.")

    st.subheader("Spielausgänge je Saison")
    long = counts.reset_index().melt("Season", var_name="Result", value_name="Count")
    long["Share"] = shares.reset_index().melt("Season")["value"]
    long["Order"] = long["Result"].map(list(names.values()).index)
    show(result_bars(long, "Season", "Count", {name: RESULT_COLORS[key] for key, name in names.items()}), height=380)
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
    fixture_header(home, away)
    probability_bar([
        (f"Sieg {team_name(home)}", p["H"], RESULT_COLORS["H"]),
        ("Remis", p["D"], RESULT_COLORS["D"]),
        (f"Sieg {team_name(away)}", p["A"], RESULT_COLORS["A"]),
    ])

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
    # Streamlit's fixed header is 3.75rem high and can be opaque, so content must start below it
    st.html("<style>.stMainBlockContainer{max-width:1080px;padding-top:5rem}"
            f"[data-testid=stMetricValue],[data-testid=stMetricValue] *{{{FIGURE_FONT}}}"
            "[data-testid=stMetricValue]{font-size:2.75rem;line-height:1.1}</style>")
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

    club_header(team)
    club, home_advantage, forecast = st.tabs(["Verein", "Heimvorteil", "Prognose"])
    with club:
        club_tab(team_view, team, sorted(matches["Season"].unique()))
    with home_advantage:
        home_advantage_tab(matches)
    with forecast:
        forecast_tab(matches, team_view, team)


main()
