"""Streamlit dashboard. Start with: uv run streamlit run app.py"""

import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import streamlit as st

from anstoss import charts, clubs, config, data, features, labels, model
from anstoss.labels import team_name
from anstoss.plotting import DRAW, GRID, LOSS, RESULT_COLORS, TEXT, TEXT_SECONDARY, WIN

HEADING_FONT = "font-family:Poppins,sans-serif;font-weight:600"
FIGURE_FONT = "font-family:Barlow Condensed,sans-serif;font-weight:600"
CARD = f"border:1px solid {GRID};border-radius:16px;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.04)"
# Streamlit's fixed header is 3.75rem high and can be opaque, so content must start below it
PAGE_STYLE = """<style>
.stMainBlockContainer { max-width: 1080px; padding-top: 5rem; padding-bottom: 8rem; }

/* Sections: generous space above each heading, a little below it */
.stMain [data-testid="stHeading"] { margin-top: 4.5rem; margin-bottom: .75rem; }

/* Tabs: slightly larger than the default, with room before the content */
.stMain [data-testid="stTabs"] { margin-top: 1rem; }
.stMain [data-testid="stTab"], .stMain [data-testid="stTab"] p { font-size: .95rem; }
.stMain [role="tablist"] { gap: 1.5rem; }
.stMain [role="tabpanel"] { padding-top: 2.5rem; }

/* Table toggles: quiet text links instead of full-width boxes */
.stMain [data-testid="stExpander"] details { border: none; background: none; }
.stMain [data-testid="stExpander"] summary { width: fit-content; padding-left: 0; color: #666; background: none; }
.stMain [data-testid="stExpander"] summary:hover { color: #191919; }
.stMain [data-testid="stExpanderDetails"] { padding-left: 0; padding-right: 0; }

@media (max-width: 640px) {
  .stMain [data-testid="stHeading"] { margin-top: 3rem; }
  .stMain [role="tabpanel"] { padding-top: 1.5rem; }
}
</style>"""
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


def signed(value):
    """One decimal with an explicit sign, e.g. +0,4 or −0,6."""
    text = number(abs(value), 1)
    return text if text == "0,0" else ("+" if value > 0 else "−") + text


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
    st.html('<div style="display:flex;align-items:center;padding:48px 0 32px">'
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


def figure_cards(figures):
    """Row of key figures given as (label, value, note)."""
    st.html('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px">' + "".join(
        f'<div style="padding:16px 18px;{CARD}">'
        f'<div style="color:{TEXT_SECONDARY}">{escape(label)}</div>'
        f'<div style="font-size:3rem;line-height:1.15;{FIGURE_FONT}">{escape(value)}</div>'
        f'<div style="font-size:.85rem;color:{TEXT_SECONDARY}">{escape(note)}</div></div>'
        for label, value, note in figures) + '</div>')


def team_comparison(home, away, rows):
    """Two teams side by side. Rows are (label, note, home value, away value, home minus away)."""
    grid = "display:grid;grid-template-columns:1fr minmax(120px,1.2fr) 1fr;align-items:center;text-align:center;gap:12px"

    def head(team):
        return ('<div style="display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:6px 10px;'
                f'font-weight:600;line-height:1.2">{crest(team, 28)}<span>{escape(team_name(team))}</span></div>')

    def value(text, leads):
        # The weaker value steps back in grey; equal values both stay dark
        return (f'<div style="font-size:2.5rem;line-height:1;color:{TEXT if leads else "#8a8a8a"};{FIGURE_FONT}">'
                f'{escape(text)}</div>')

    body = "".join(
        f'<div style="{grid};padding:22px 0;border-top:1px solid {GRID}">{value(home_text, diff >= 0)}'
        f'<div><div style="font-weight:600">{escape(label)}</div>'
        f'<div style="font-size:.85rem;color:{TEXT_SECONDARY}">{escape(note)}</div></div>'
        f'{value(away_text, diff <= 0)}</div>'
        for label, note, home_text, away_text, diff in rows)
    st.html(f'<div style="padding:4px 20px;{CARD}"><div style="{grid};padding:18px 0">'
            f'{head(home)}<span></span>{head(away)}</div>{body}</div>')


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
            f'{CARD}">'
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
        .configure_axis(gridColor=GRID, domain=False, ticks=False, labelPadding=8, labelFontSize=13,
                        labelColor=TEXT_SECONDARY)
        .configure_view(stroke=None)
        .configure_legend(orient="top", title=None)
    )


def table(df, label="Als Tabelle anzeigen", **kwargs):
    with st.expander(label):
        st.dataframe(df, **kwargs)


def club_tab(team_view, team, seasons):
    club = clubs.get(team)
    games = team_view[team_view["Team"] == team]
    positions = load_positions(team_view, team)
    latest = positions.iloc[-1]
    full = positions[positions["Played"] == MATCHES_PER_SEASON]

    best = full.loc[full["Pos"].idxmin()] if not full.empty else None

    figures = [("Platz", f"{latest['Pos']}.", f"Saison {latest['Season']}"),
               ("Punkte", f"{latest['Pts']}", f"nach {latest['Played']} Spielen")]
    if best is not None:
        figures.append(("Beste Saison", f"{best['Pos']}.", f"{best['Season']}, {best['Pts']} Punkte"))
    figures.append(("1. Liga", f"{len(positions)}", f"{'Saison' if len(positions) == 1 else 'Saisons'} seit 2005/06"))
    figure_cards(figures)

    st.subheader("Tabellenplatz je Saison")
    show(charts.position_chart(positions, seasons, best["Season"] if best is not None else None, club.primary))
    st.caption("Markiert sind die beste und die letzte Saison. "
               "Abstiegszone: Plätze 16 bis 18, seit 2008/09 mit Relegation für Platz 16. "
               "Lücken: Saisons außerhalb der 1. Liga.")
    table(labels.localize(positions), hide_index=True)

    st.subheader("Punkte pro Spiel: Heim und auswärts")
    ppg = games.groupby(["Season", "IsHome"])["Points"].mean().unstack().reindex(seasons)
    ppg = ppg.rename(columns={True: "Heim", False: "Auswärts"})[["Heim", "Auswärts"]]
    ppg.columns.name = None
    show(charts.points_chart(ppg, club))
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
    show(charts.season_result_bars(long, {name: RESULT_COLORS[key] for key, name in names.items()}), height=380)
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
    (home_pts, home_gd), (away_pts, away_gd) = (model.recent_form(team_view, t) for t in (home, away))
    team_comparison(home, away, [
        ("Elo-Rating", "Spielstärke aus allen Spielen", f"{ratings[home]:.0f}", f"{ratings[away]:.0f}",
         ratings[home] - ratings[away]),
        ("Punkte pro Spiel", "letzte 5 Spiele", number(home_pts, 1), number(away_pts, 1), home_pts - away_pts),
        ("Tordifferenz pro Spiel", "letzte 5 Spiele", signed(home_gd), signed(away_gd), home_gd - away_gd),
    ])
    st.caption(f"In den letzten zwei abgeschlossenen Saisons lag das Modell bei {percent(scores['model'])} der Spiele richtig. "
               f"Immer auf Heimsieg zu tippen hätte {percent(scores['home'])} gebracht. "
               "Verletzungen, Sperren und Transfers kennt das Modell nicht.")


def main():
    st.set_page_config(page_title="anstoss", page_icon="⚽", layout="wide")
    st.html(PAGE_STYLE)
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
