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

HEADING_FONT = "font-family:Poppins,sans-serif;font-weight:600"
FIGURE_FONT = "font-family:Barlow Condensed,sans-serif;font-weight:600"
MATCHES_PER_SEASON = 34
MIN_MEETINGS = 10
TOP_OPPONENTS = 5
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
    bar = "".join(f'<div style="flex:{p:.4f} 0 0;background:{color};border-radius:5px"></div>' for _, p, color in segments)
    legend = "".join(
        '<div style="display:flex;flex-direction:column;gap:2px">'
        '<span style="display:flex;align-items:center;gap:8px">'
        f'<i style="width:12px;height:12px;border-radius:3px;background:{color}"></i>{escape(name)}</span>'
        f'<span style="font-size:2.75rem;line-height:1.1;{FIGURE_FONT}">{percent(p)}</span></div>'
        for name, p, color in segments)
    st.html('<div style="display:flex;gap:3px;height:32px">' + bar + '</div>'
            '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:16px;padding-top:14px">'
            + legend + '</div>')


def season_result_bars(df, colors):
    """100 % stacked columns per season. `df` needs the columns Season, Result, Order, Count and Share."""
    return alt.Chart(df).mark_bar(stroke="white", strokeWidth=2, cornerRadius=4).encode(
        x=alt.X("Season:N", title=None, sort=None, axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("Share:Q", stack="zero", title="Anteil der Spiele (%)", scale=alt.Scale(domain=[0, 100], nice=False)),
        color=alt.Color("Result:N", sort=None, scale=alt.Scale(domain=list(colors), range=list(colors.values()))),
        order=alt.Order("Order:Q"),
        tooltip=[alt.Tooltip("Season:N", title="Saison"), alt.Tooltip("Result:N", title="Ergebnis"),
                 alt.Tooltip("Count:Q", title="Spiele"), alt.Tooltip("Share:Q", title="Anteil (%)", format=".1f")],
    )


def opponent_cards(opponents):
    """One card per opponent: crest, slim win/draw/loss bar, counts and points per game."""
    cards = []
    for team, row in opponents.iterrows():
        results = [(int(row["Wins"]), "Sieg", "Siege", WIN), (int(row["Draws"]), "Remis", "Remis", DRAW),
                   (int(row["Losses"]), "Niederlage", "Niederlagen", LOSS)]
        bar = "".join(f'<div style="flex:{n} 0 0;background:{color};border-radius:99px"></div>'
                      for n, _, _, color in results if n)
        counts = "".join(
            '<span style="display:inline-flex;align-items:center;gap:5px;white-space:nowrap">'
            f'<i style="width:7px;height:7px;border-radius:50%;background:{color}"></i>{n} {one if n == 1 else many}</span>'
            for n, one, many, color in results)
        cards.append(
            '<div style="display:flex;align-items:center;gap:16px;padding:14px 18px;margin-bottom:10px;'
            f'border:1px solid {GRID};border-radius:16px;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.04)">'
            f'{crest(team, 44)}'
            '<div style="flex:1;min-width:0">'
            f'<div style="font-weight:600;font-size:1.05rem;line-height:1.3">{escape(team_name(team))}</div>'
            f'<div style="display:flex;gap:3px;height:8px;margin:7px 0">{bar}</div>'
            f'<div style="display:flex;flex-wrap:wrap;gap:2px 12px;font-size:.85rem;color:{TEXT_SECONDARY}">{counts}</div>'
            '</div>'
            '<div style="text-align:right;flex:none;min-width:58px">'
            f'<div style="font-size:2.1rem;line-height:1;{FIGURE_FONT}">{number(row["PPG"])}</div>'
            f'<div style="font-size:.75rem;color:{TEXT_SECONDARY}">Pkt./Spiel</div></div></div>')
    st.html("".join(cards))


def show(chart, height=320):
    st.altair_chart(
        chart.properties(height=height)
        .configure(locale=GERMAN_NUMBERS)
        .configure_axis(gridColor=GRID, domainColor=GRID, tickColor=GRID,
                        labelColor=TEXT_SECONDARY, titleColor=TEXT_SECONDARY)
        .configure_legend(orient="top", title=None)
    )


def table(df, label="Als Tabelle anzeigen", **kwargs):
    with st.expander(label):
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

    opponents = games.groupby("Opponent").agg(
        Played=("Points", "size"),
        Wins=("Result", lambda r: (r == "W").sum()),
        Draws=("Result", lambda r: (r == "D").sum()),
        Losses=("Result", lambda r: (r == "L").sum()),
        PPG=("Points", "mean"),
    ).query("Played >= @MIN_MEETINGS").sort_values("PPG", ascending=False)
    if opponents.empty:
        st.subheader("Lieblings- und Angstgegner")
        st.info(f"Noch kein Gegner mit mindestens {MIN_MEETINGS} Duellen seit 2005/06.")
        return
    # With few opponents, split the list so that nobody shows up on both sides
    favourites = opponents.head(min(TOP_OPPONENTS, (len(opponents) + 1) // 2))
    bogeys = opponents.iloc[len(favourites):].tail(TOP_OPPONENTS).iloc[::-1]
    left, right = st.columns(2, gap="medium")
    with left:
        st.subheader("Lieblingsgegner")
        opponent_cards(favourites)
    if not bogeys.empty:
        with right:
            st.subheader("Angstgegner")
            opponent_cards(bogeys)
    st.caption(f"Sortiert nach Punkten pro Spiel, nur Gegner mit mindestens {MIN_MEETINGS} Duellen seit 2005/06. "
               f"Durchschnitt gegen alle Gegner: {number(games['Points'].mean())} Punkte pro Spiel.")
    everyone = opponents.round(2).rename(index=team_name)
    everyone.index.name = "Opponent"
    table(labels.localize(everyone), label=f"Alle {len(opponents)} Gegner als Tabelle")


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
    show(season_result_bars(long, {name: RESULT_COLORS[key] for key, name in names.items()}), height=380)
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
