"""Streamlit dashboard. Start with: uv run streamlit run app.py"""

import hashlib
import sys
from html import escape
from pathlib import Path

SOURCE = Path(__file__).parent / "src"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))


def code_version():
    """Changes with every edit of the package or its reference files."""
    digest = hashlib.md5()
    for path in sorted((SOURCE / "anstoss").rglob("*")):
        if path.suffix in (".py", ".csv", ".json"):
            digest.update(path.read_bytes())
    return digest.hexdigest()


# A deployment replaces the files while the server keeps running, with the old modules still loaded and
# old results in the cache. So load the package again after a change, and make the version part of cache keys.
VERSION = code_version()
if getattr(sys.modules.get("anstoss"), "loaded_version", None) != VERSION:
    for name in [name for name in sys.modules if name.split(".")[0] == "anstoss"]:
        del sys.modules[name]

import pandas as pd
import streamlit as st

import anstoss

from anstoss import builder, charts, clubs, config, data, dna, features, model, picker, records, simulation, situations, standings
from anstoss.labels import rounded_percentages, team_name
from anstoss.leagues import LEAGUES
from anstoss.plotting import DRAW, LOSS, RESULT_COLORS, WIN, WIN_LIGHT
from anstoss.theme import DARK, LIGHT

anstoss.loaded_version = VERSION

HEADING_FONT = "font-family:Poppins,sans-serif;font-weight:600"
FIGURE_FONT = "font-family:Barlow Condensed,sans-serif;font-weight:600"
# Colours are CSS variables, so that every element follows the light or dark theme (see theme.py)
CARD = "border:1px solid var(--grid);border-radius:16px;background:var(--card);box-shadow:0 1px 3px rgba(0,0,0,.04)"
# Streamlit's fixed header is 3.75rem high and can be opaque, so content must start below it
PAGE_STYLE = """<style>
.stMainBlockContainer { max-width: 1080px; padding-top: 5rem; padding-bottom: 8rem; }

/* Out of the flow, so that the invisible component takes up no space */
[data-testid="stLayoutWrapper"]:has(> .st-key-theme_watcher), .st-key-theme_watcher { position: absolute; }

/* Sections: generous space above each heading, a little below it */
.stMain [data-testid="stHeading"] { margin-top: 4.5rem; margin-bottom: .75rem; }

/* Chart sections: heading with a quiet settings icon at the right edge */
[class*="st-key-section_"] { margin-top: 4.5rem; margin-bottom: .5rem; flex-wrap: nowrap; }
.stMain [class*="st-key-section_"] [data-testid="stHeading"] { margin: 0; }
[class*="st-key-section_"] [data-testid="stPopover"] button {
  width: 40px; height: 40px; min-height: 40px; padding: 0; border: none; border-radius: 12px;
  background: transparent; color: var(--text-faint);
}
[class*="st-key-section_"] [data-testid="stPopover"] button:hover,
[class*="st-key-section_"] [data-testid="stPopover"] button[aria-expanded="true"] { background: var(--control); color: var(--text); }
[class*="st-key-section_"] [data-testid="stPopover"] button:focus-visible { outline: 2px solid var(--text); }
/* Icon only: drop the arrow, keep the label for screen readers */
[class*="st-key-section_"] [data-testid="stPopover"] button > div > [aria-hidden="true"] { display: none; }
[class*="st-key-section_"] [data-testid="stPopover"] button [data-testid="stMarkdownContainer"] {
  position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
}
[class*="st-key-section_"] [data-testid="stPopover"] button :is(div, span) { gap: 0; margin: 0; padding: 0; }
[class*="st-key-section_"] [data-testid="stPopover"] button [data-testid="stIconMaterial"] { font-size: 1.35rem; }

/* A section at the very top of a tab needs no extra space */
[role="tabpanel"] [data-testid="stVerticalBlock"] > :first-child[class*="st-key-section_"],
[role="tabpanel"] [data-testid="stVerticalBlock"] > :first-child > [class*="st-key-section_"] { margin-top: 0; }

/* Tabs: slightly larger than the default, with room before the content */
.stMain [data-testid="stTabs"] { margin-top: 1rem; }
.stMain [data-testid="stTab"], .stMain [data-testid="stTab"] p { font-size: .95rem; }
.stMain [role="tablist"] { gap: 1.5rem; }
.stMain [role="tabpanel"] { padding-top: 2.5rem; }

/* Controls: switch and button share height, radius, fill and font size, without borders */
[data-testid="stButtonGroup"] [role="radiogroup"],
[data-testid="stButton"] button {
  box-sizing: border-box; height: 44px; min-height: 44px; border: none; border-radius: 12px;
  background: var(--control); box-shadow: none;
}
[data-testid="stButton"] button:hover { background: var(--control-hover); color: var(--text); }
[data-testid="stButtonGroup"] button p, [data-testid="stButton"] button p { font-size: 1rem; }
[data-testid="stWidgetLabel"] p { font-size: .95rem; }
/* Streamlit spaces the labels differently per widget; stack both the same way so the fields line up */
[data-testid="stButtonGroup"] { display: flex; flex-direction: column; gap: 6px; }
[data-testid="stButtonGroup"] > * { margin-top: 0; margin-bottom: 0; }

/* Select boxes look like the other controls */
[data-testid="stSelectbox"] [data-baseweb="select"] > div, [data-testid="stSelectbox"] [role="group"] {
  min-height: 44px; border: none; border-radius: 12px; background: var(--control); cursor: pointer;
}
[data-testid="stSelectbox"] :is([role="group"], [data-baseweb="select"]) * { font-size: 1rem; cursor: pointer; }
[data-testid="stSelectbox"] input { padding-left: 14px; }

/* Switch: the selected option is a raised pill inside the filled track */
[data-testid="stButtonGroup"] [role="radiogroup"] { padding: 4px; gap: 4px; flex-wrap: nowrap; }
[data-testid="stButtonGroup"] [role="radio"] {
  flex: 1; height: 36px; min-height: 36px; margin: 0; border: none; border-radius: 9px;
  background: transparent; color: var(--text-secondary);
}
[data-testid="stButtonGroup"] [role="radio"]:hover { color: var(--text); }
[data-testid="stButtonGroup"] [role="radio"][aria-checked="true"] {
  background: var(--control-active) !important; color: var(--text); box-shadow: 0 1px 3px rgba(0, 0, 0, .12);
}
[data-testid="stButtonGroup"] [role="radio"]:focus-visible,
[data-testid="stButton"] button:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }

/* Examples are separate buttons that wrap, not a switch */
.st-key-example [data-testid="stButtonGroup"] [role="radiogroup"] {
  height: auto; padding: 0; gap: 8px; flex-wrap: wrap; background: transparent;
}
.st-key-example [data-testid="stButtonGroup"] [role="radio"] {
  flex: none; max-width: none; padding: 0 14px; background: var(--control); color: var(--text);
}
.st-key-example [data-testid="stButtonGroup"] [role="radio"]:hover { background: var(--control-hover); }

[role="dialog"] h2 { font-family: Poppins, sans-serif; font-weight: 600; }

/* All-black logos that turn white in dark mode */
img[src$="#invert"] { filter: invert(1); }

/* Picker fields: a button that looks like the other controls, with the crest on the left */
.pick-label { font-size: .95rem; margin-bottom: 6px; }
[class*="st-key-open_"] button { justify-content: flex-start; gap: 10px; padding: 0 12px; }
[class*="st-key-open_"] button::before {
  content: ""; flex: none; width: 26px; height: 26px; background: center / contain no-repeat;
}
[class*="st-key-open_"] button > div { flex: 0 1 auto; width: auto; min-width: 0; margin-right: auto; }
[class*="st-key-open_"] button p { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
[class*="st-key-open_"] button { position: relative; padding-right: 40px; }
[class*="st-key-open_"] button [data-testid="stIconMaterial"] {
  position: absolute; right: 12px; top: 50%; transform: translateY(-50%); font-size: 1.2rem;
}

/* Tables */
.table-card { padding: 8px 20px; }
.data-table { width: 100%; border-collapse: collapse; }
.data-table th, .data-table td { border: none; border-top: 1px solid var(--grid); padding: 10px 8px; text-align: right; }
.data-table th { border-top: none; color: var(--text-secondary); font-weight: 400; font-size: .85rem; }
.data-table .pos { width: 2rem; color: var(--text-secondary); }
.data-table .team { text-align: left; }
.data-table td.team { font-weight: 600; }
.data-table .team div { display: flex; align-items: center; gap: 12px; }
/* Numbers below each other: monospaced, so that the digits line up */
.data-table td:not(.team), .data-table td.number { font-family: Iosevka Charon Mono, Barlow Semi Condensed, monospace; }
.data-table td.number { font-weight: 400; }
.data-table small { display: block; font: 400 .85rem/1.3 Barlow Semi Condensed, sans-serif; color: var(--text-secondary); }
.data-table td:not(.team) { white-space: nowrap; }
.data-table td small, .data-table td:has(.text) { white-space: normal; }
.data-table .text { font-family: Barlow Semi Condensed, sans-serif; }
.data-table td.points { font-weight: 700; }
.data-table .relegation td { border-top: 2px dotted #e8474c; }

/* Fingerprint: one row per trait with all clubs on a line */
.trait { display: grid; grid-template-columns: 240px 1fr 4.5rem 6rem; align-items: center; gap: 0 20px;
  padding: 14px 0; border-top: 1px solid var(--grid); }
.trait:first-child { border-top: none; }
.trait .name { font-weight: 600; line-height: 1.25; }
.trait .note, .trait .rank { font-size: .85rem; line-height: 1.3; color: var(--text-secondary); }
.trait .value { font: 600 1.9rem/1 Barlow Condensed, sans-serif; text-align: right; white-space: nowrap; }
.trait .strip { position: relative; height: 28px; margin: 0 10px; }
.trait .strip::before { content: ""; position: absolute; left: -10px; right: -10px; top: 13px; height: 2px;
  border-radius: 2px; background: var(--grid); }
.trait .strip i { position: absolute; top: 9px; width: 10px; height: 10px; margin-left: -5px; border-radius: 50%;
  background: var(--text-faint); opacity: .4; }
.trait .strip i.club { top: 4px; width: 20px; height: 20px; margin-left: -10px; opacity: 1;
  box-shadow: 0 0 0 3px var(--card); }

/* Streaks: the track is the record, the filled part the current streak */
.streak { display: grid; grid-template-columns: 240px 1fr 9rem; align-items: center; gap: 0 20px; padding: 14px 0;
  border-top: 1px solid var(--grid); }
.streak:first-child { border-top: none; }
.streak .name { font-weight: 600; line-height: 1.25; }
.streak .note { font-size: .85rem; line-height: 1.3; color: var(--text-secondary); }
.streak .track { height: 12px; border-radius: 6px; background: var(--control); overflow: hidden; }
.streak .track div { height: 100%; border-radius: 6px; }
.streak .value { font: 600 1.9rem/1 Barlow Condensed, sans-serif; text-align: right; white-space: nowrap; }
.streak .value small { font-size: 1.3rem; color: var(--text-secondary); }

/* Results per situation: name, bar of wins, draws and losses, points per game */
.outcome { display: grid; grid-template-columns: 240px 1fr 5.5rem; align-items: center; gap: 0 20px; padding: 16px 0;
  border-top: 1px solid var(--grid); }
.outcome:first-child { border-top: none; }
.outcome .name { font-weight: 600; line-height: 1.25; }
.outcome .note { font-size: .85rem; line-height: 1.3; color: var(--text-secondary); }
.outcome .bar { display: flex; gap: 3px; height: 18px; }
.outcome .bar div { border-radius: 5px; }
.outcome .legend { display: flex; flex-wrap: wrap; gap: 2px 14px; margin-top: 8px; font-size: .85rem; color: var(--text-secondary); }
.outcome .legend span { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
.outcome .legend i { width: 7px; height: 7px; border-radius: 50%; }
.outcome > :last-child { text-align: right; white-space: nowrap; }
.outcome .value { font: 600 1.9rem/1.1 Barlow Condensed, sans-serif; }

/* Scoreline grid: own goals from left to right, goals against from top to bottom */
.bingo { display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; }
.bingo div { display: flex; flex-direction: column; align-items: center; justify-content: center; min-width: 0; height: 72px;
  border-radius: 12px; }
.bingo b { font: 600 1.7rem/1 Barlow Condensed, sans-serif; }
.bingo span { margin-top: 4px; font-size: .85rem; line-height: 1; }
.bingo .missing { color: var(--text-faint); border: 2px dashed var(--grid); }

/* Ranking with one bar per club or league */
.bar-row { display: grid; grid-template-columns: 230px 1fr 4.5rem; align-items: center; gap: 0 16px; padding: 7px 0; }
.bar-row .name { display: flex; align-items: center; gap: 12px; min-width: 0; font-weight: 600; line-height: 1.2; }
.bar-row .track { position: relative; height: 18px; }
.bar-row .track div { position: absolute; top: 0; height: 100%; min-width: 3px; border-radius: 5px; }
.bar-row .track.diverging::before { content: ""; position: absolute; left: 50%; top: -9px; bottom: -9px; width: 1px;
  background: var(--text-faint); }
.bar-row .value { font: 600 1.6rem/1 Barlow Condensed, sans-serif; text-align: right; white-space: nowrap; }
.narrow .bar-row { grid-template-columns: 170px 1fr 4rem; }

/* Chances for every final position: clubs from top to bottom, positions from left to right */
.places { display: grid; gap: 3px; align-items: center; }
.places .name { display: flex; align-items: center; gap: 10px; min-width: 0; padding-right: 10px; font-weight: 600; line-height: 1.15; }
.places .head { text-align: center; font-size: .85rem; color: var(--text-secondary); }
.places .cell { display: flex; align-items: center; justify-content: center; height: 32px; min-width: 0; border-radius: 6px;
  font: 600 1rem/1 Barlow Condensed, sans-serif; }
.places .zone { position: relative; }
.places .zone::before { content: ""; position: absolute; left: -3px; top: -2px; bottom: -2px; border-left: 2px dotted #e8474c; }

/* Match cards */
.match { display: flex; align-items: center; gap: 14px; padding: 12px 16px; margin-bottom: 10px; }
.match .text { flex: 1; min-width: 0; }
.match .name { font-weight: 600; line-height: 1.3; }
.match .note { font-size: .85rem; line-height: 1.35; color: var(--text-secondary); }
.match .value { font: 600 2.1rem/1 Barlow Condensed, sans-serif; text-align: right; white-space: nowrap; }

@media (max-width: 640px) {
  .stMain [data-testid="stButtonGroup"] [role="radiogroup"] { gap: 0; }
  .stMain [data-testid="stButtonGroup"] [role="radio"] { padding: 0 6px; }
  .stMain .st-key-example [data-testid="stButtonGroup"] [role="radiogroup"] { gap: 8px; }
  .stMain .st-key-example [data-testid="stButtonGroup"] [role="radio"] { padding: 0 12px; }
  .trait { grid-template-columns: 1fr auto; gap: 2px 12px; }
  .trait .strip { grid-column: 1 / -1; grid-row: 2; margin: 4px 10px; }
  .trait .rank { grid-column: 1 / -1; }
  .streak { grid-template-columns: 1fr auto; gap: 8px 12px; }
  .streak > .track, .streak .progress { grid-column: 1 / -1; grid-row: 2; }
  .outcome { grid-template-columns: 1fr auto; gap: 10px 12px; }
  .outcome .results { grid-column: 1 / -1; grid-row: 2; }
  .outcome .legend { gap: 2px 10px; }
  .bingo { gap: 4px; }
  .bingo div { height: 52px; border-radius: 9px; }
  .bingo b { font-size: 1.25rem; }
  .bingo span { margin-top: 2px; font-size: .75rem; }
  .bar-row, .narrow .bar-row { grid-template-columns: minmax(0, 8.5rem) 1fr 3.6rem; gap: 0 10px; }
  .bar-row .name { gap: 8px; }
  .places { gap: 2px 1px; }
  .places .name { padding-right: 4px; }
  .places .name span, .places .cell b { display: none; }
  .places .cell { height: 24px; border-radius: 3px; }
  .places .head { font-size: .7rem; }
  .places .head:nth-child(even) { visibility: hidden; }
  .table-card { padding: 8px 10px; }
  .data-table .wide { display: none; }
  .data-table .team div { gap: 8px; }
  .data-table th, .data-table td { padding: 10px 4px; }
  .stMain [data-testid="stHeading"] { margin-top: 3rem; }
  .stMain [role="tabpanel"] { padding-top: 1.5rem; }
}
</style>"""
MIN_MEETINGS = 10
TOP_OPPONENTS = 5
MAX_BARS = 15
COMPARED_SEASONS = 5
FULL_TABLE = "Gesamttabelle"
# Session state and URL parameter for every field of builder.Query; opponent and period are handled separately
QUERY_KEYS = {"metric": "metric", "grouping": "group", "venue": "venue", "half_time": "halftime", "role": "role"}
EXAMPLES = {
    "Comebacks": builder.Query(half_time="Rückstand"),
    "Favoritenschreck": builder.Query("Siegquote", "Gegner", role="Außenseiter"),
    "Winterblues": builder.Query(grouping="Monat"),
    "Freitag oder Sonntag?": builder.Query(grouping="Wochentag"),
    "Verspielte Führungen": builder.Query("Niederlagenquote", half_time="Führung"),
    "Torfestivals": builder.Query("Spiele mit 3 oder mehr Toren", "Gegner"),
}
GERMAN_NUMBERS = {"number": {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["", " €"]}}


@st.cache_data(ttl="6h", show_spinner="Lade Spieldaten …")
def load_data(code, version):
    """Matches, team view and season tables of a league; `version` is only part of the cache key.

    Refreshes the running season first and falls back to local files when offline.
    """
    data.download_seasons(code)
    matches = data.load_matches(code)
    team_view = features.to_team_view(matches)
    return matches, team_view, features.season_tables(team_view, LEAGUES[code])


@st.cache_resource(ttl="6h", show_spinner="Trainiere Modell …")
def load_model(matches, version):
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


# Streamlit does not rerun the app when the theme changes, so charts and cards would keep the old colours.
# This invisible component watches the app container and triggers a rerun as soon as its colour scheme changes.
@st.cache_data(ttl="6h", show_spinner="Simuliere die restliche Saison …")
def load_forecast(code, matches, version):
    """Chances for every final position of the running season, or None if there is nothing to forecast."""
    season = matches[matches["SeasonStart"] == matches["SeasonStart"].max()]
    if season["SeasonStart"].iloc[0] != data.current_season_start() or not simulation.can_simulate(season):
        return None
    elo = features.compute_elo(matches)
    rated = matches.merge(elo, on="MatchId")
    rated["EloDiff"] = rated["HomeElo"] - rated["AwayElo"]
    # Without the first season, in which the ratings have not settled yet
    goal_model = simulation.fit_goal_model(rated[rated["SeasonStart"] > rated["SeasonStart"].min()])
    return simulation.simulate_season(season, elo.attrs["final_ratings"], goal_model, LEAGUES[code])


@st.cache_data(ttl="6h", show_spinner=False)
def load_league_streaks(team_view, version):
    return standings.league_streaks(team_view)


@st.cache_data(ttl="6h", show_spinner=False)
def load_elo_course(matches, team, version):
    return features.elo_course(matches, features.compute_elo(matches), team)


@st.cache_data(ttl="24h", show_spinner="Vergleiche alle Ligen …")
def load_comparison(version):
    """One row per league with the figures of the last completed seasons; leagues without data are missing."""
    last = data.current_season_start() - 1
    first = last - COMPARED_SEASONS + 1
    profiles = {}
    for code, league in LEAGUES.items():
        data.download_seasons(code, first=first, last=last)
        try:
            matches = data.load_matches(code)
        except FileNotFoundError:
            continue
        matches = matches[matches["SeasonStart"].between(first, last)]
        if matches["SeasonStart"].nunique() == COMPARED_SEASONS:
            tables = features.season_tables(features.to_team_view(matches), league)
            profiles[code] = standings.league_profile(matches, tables)
    return pd.DataFrame.from_dict(profiles, orient="index")


THEME_WATCHER_JS = """export default function ({ parentElement, setTriggerValue }) {
  const host = parentElement.host ?? parentElement;
  const app = host.closest(".stApp");
  if (!app) return;
  const scheme = () => getComputedStyle(app).colorScheme;
  let current = scheme();
  const observer = new MutationObserver(() => {
    if (scheme() === current) return;
    current = scheme();
    setTriggerValue("changed", current);
  });
  observer.observe(app, { attributes: true, attributeFilter: ["class"] });
  return () => observer.disconnect();
}"""
theme_watcher = st.components.v2.component("theme_watcher", js=THEME_WATCHER_JS)


def theme():
    """Colours of the theme the browser shows: the system setting or the choice in the app menu."""
    return DARK if st.context.theme.type == "dark" else LIGHT


def number(value, digits=2):
    return f"{value:.{digits}f}".replace(".", ",")


def signed(value, digits=1):
    """Number with an explicit sign, e.g. +0,4 or −0,6; no sign if it rounds to zero."""
    text = number(abs(value), digits)
    return text if not text.strip("0,") else ("+" if value > 0 else "−") + text


def percent(value):
    return f"{value * 100:.0f} %"


def chance(value, rounded=None):
    """Forecast probability; never claims certainty for something that is only very likely or unlikely."""
    rounded = round(value * 100) if rounded is None else rounded
    if 0 < value and rounded == 0:
        return "<1 %"
    return ">99 %" if value < 1 and rounded == 100 else f"{rounded:.0f} %"


def crest_url(team):
    """Crest of a club; a few defunct clubs have none online and get a badge with their initial."""
    club = clubs.get(team)
    return theme().crest(club) or picker.initial_badge(club.name, club.primary, charts.ink_on(club.primary))


def crest(team, size):
    return (f'<img src="{escape(crest_url(team))}" alt="" '
            f'style="width:{size}px;height:{size}px;object-fit:contain;flex:none">')


def league_logo(league):
    if league.code != "D1":
        return (f'<img src="{escape(theme().logo(league))}" alt="" '
                'style="width:80px;height:80px;object-fit:contain;flex:none">')
    # Only the red field of the Bundesliga logo, without the lettering below it. The player almost touches
    # the edge of the original field, so it is extended in the same red to leave room for rounded corners.
    return (f'<div style="flex:none;padding:5px;border-radius:12px;background:{league.color}">'
            f'<img src="{escape(league.logo)}" alt="" style="display:block;width:70px;height:55px;'
            'object-fit:cover;object-position:top;clip-path:inset(1px)"></div>')


def page_header(name, image, color):
    """Crest and name above a stripe in the primary colour."""
    st.html(
        '<div style="display:flex;align-items:center;gap:20px;min-height:96px;padding-bottom:16px">'
        f'{image}'
        f'<h1 style="margin:0;padding:0;font-size:clamp(1.2rem,6.2vw,2.5rem);line-height:1.15;'
        f'{HEADING_FONT}">{escape(name)}</h1></div>'
        f'<div style="height:5px;border-radius:3px;background:{theme().visible(color)}"></div>'
    )


def fixture_header(team, opponent):
    def side(name):
        return ('<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:10px;'
                'text-align:center;font-weight:600;font-size:1.1rem">'
                f'{crest(name, 88)}<span>{escape(team_name(name))}</span></div>')
    st.html('<div style="display:flex;align-items:center;padding:48px 0 32px">'
            f'{side(team)}<span style="color:var(--text-secondary)">gegen</span>{side(opponent)}</div>')


def probability_bar(segments):
    """Segmented bar with a legend that carries the exact values."""
    bar = "".join(f'<div style="flex:{p:.4f} 0 0;background:{color};border-radius:5px"></div>' for _, p, color in segments)
    percentages = rounded_percentages(p for _, p, _ in segments)
    legend = "".join(
        '<div style="display:flex;flex-direction:column;gap:2px">'
        '<span style="display:flex;align-items:center;gap:8px">'
        f'<i style="width:12px;height:12px;border-radius:3px;background:{color}"></i>{escape(name)}</span>'
        f'<span style="font-size:2.75rem;line-height:1.1;{FIGURE_FONT}">{value:.0f} %</span></div>'
        for (name, _, color), value in zip(segments, percentages))
    st.html('<div style="display:flex;gap:3px;height:32px">' + bar + '</div>'
            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;padding-top:14px">'
            + legend + '</div>')


def figure_cards(figures):
    """Row of key figures given as (label, value, note)."""
    st.html('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px">' + "".join(
        f'<div style="padding:16px 18px;{CARD}">'
        f'<div style="color:var(--text-secondary)">{escape(label)}</div>'
        f'<div style="font-size:3rem;line-height:1.15;{FIGURE_FONT}">{escape(value)}</div>'
        f'<div style="font-size:.85rem;color:var(--text-secondary)">{escape(note)}</div></div>'
        for label, value, note in figures) + '</div>')


def team_comparison(team, opponent, rows):
    """Two teams side by side. Rows are (label, note, team value, opponent value, team minus opponent)."""
    grid = "display:grid;grid-template-columns:1fr minmax(120px,1.2fr) 1fr;align-items:center;text-align:center;gap:12px"

    def head(name):
        return ('<div style="display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:6px 10px;'
                f'font-weight:600;line-height:1.2">{crest(name, 28)}<span>{escape(team_name(name))}</span></div>')

    def value(text, leads):
        # The weaker value steps back in grey; equal values both stay strong
        return (f'<div style="font-size:2.5rem;line-height:1;color:var({"--text" if leads else "--text-faint"});{FIGURE_FONT}">'
                f'{escape(text)}</div>')

    body = "".join(
        f'<div style="{grid};padding:22px 0;border-top:1px solid var(--grid)">{value(team_text, diff >= 0)}'
        f'<div><div style="font-weight:600">{escape(label)}</div>'
        f'<div style="font-size:.85rem;color:var(--text-secondary)">{escape(note)}</div></div>'
        f'{value(opponent_text, diff <= 0)}</div>'
        for label, note, team_text, opponent_text, diff in rows)
    st.html(f'<div style="padding:4px 20px;{CARD}"><div style="{grid};padding:18px 0">'
            f'{head(team)}<span></span>{head(opponent)}</div>{body}</div>')


def data_table(header, rows):
    """Plain table: texts in `header`, HTML cells in `rows`. The first column holds the row label: a club or a season."""
    label_class = "team number" if header[0] == "Saison" else "team"
    head = "".join(f'<th{" class=team" if i == 0 else ""}>{escape(label)}</th>' for i, label in enumerate(header))
    body = "".join("<tr>" + "".join(f'<td class="{label_class if i == 0 else ""}">{cell}</td>' for i, cell in enumerate(row))
                   + "</tr>" for row in rows)
    st.html(f'<div class="table-card" style="{CARD}"><table class="data-table"><thead><tr>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


def section(title, key):
    """Heading with a settings icon that opens the view options.

    Returns (show chart, show table); the chart is the default.
    """
    with st.container(key=f"section_{key}", horizontal=True, vertical_alignment="center"):
        st.subheader(title)
        with st.popover("Darstellung", icon=":material/tune:", type="tertiary", width="content"):
            view = st.segmented_control("Darstellung", ["Grafik", "Tabelle", "Beides"], default="Grafik",
                                        required=True, key=f"view_{key}", width="stretch", persist_state="session")
    return view != "Tabelle", view != "Grafik"


def league_standings(league_table, relegation_from):
    """League table with crests. Less important columns are hidden on small screens."""
    columns = [("Sp.", "Played", ""), ("S", "W", "wide"), ("U", "D", "wide"), ("N", "L", "wide"),
               ("Tore", None, "wide"), ("Diff.", "GD", ""), ("Pkt.", "Pts", "points")]
    head = "".join(f'<th class="{css}">{label}</th>' for label, _, css in columns)
    body = ""
    for team, row in league_table.iterrows():
        cells = ""
        for _, column, css in columns:
            if column is None:
                text = f"{row['GF']}:{row['GA']}"
            elif column == "GD":
                text = signed(row["GD"], 0)
            else:
                text = row[column]
            cells += f'<td class="{css}">{text}</td>'
        zone = ' class="relegation"' if row["Pos"] == relegation_from else ""
        body += (f'<tr{zone}><td class="pos">{row["Pos"]}</td><td class="team"><div>{crest(team, 28)}'
                 f'<span>{escape(team_name(team))}</span></div></td>{cells}</tr>')
    st.html(f'<div class="table-card" style="{CARD}"><table class="data-table"><thead><tr><th></th><th></th>{head}</tr>'
            f'</thead><tbody>{body}</tbody></table></div>')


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
            f'<div style="display:flex;flex-wrap:wrap;gap:2px 12px;font-size:.85rem;color:var(--text-secondary)">{counts}</div>'
            '</div>'
            '<div style="text-align:right;flex:none;min-width:58px">'
            f'<div style="font-size:2.1rem;line-height:1;{FIGURE_FONT}">{number(row["PPG"])}</div>'
            f'<div style="font-size:.75rem;color:var(--text-secondary)">Pkt./Spiel</div></div></div>')
    st.html("".join(cards))


def show(chart, height=320):
    st.altair_chart(
        chart.properties(height=height)
        .configure(locale=GERMAN_NUMBERS)
        .configure_axis(gridColor=theme().grid, domain=False, ticks=False, labelPadding=8, labelFontSize=13,
                        labelColor=theme().text_secondary)
        .configure_view(stroke=None)
        .configure_legend(orient="top", title=None)
    )


def overview_tab(league, matches, team_view, tables, team):
    games = team_view[team_view["Team"] == team]
    positions = tables[tables["Team"] == team]
    latest = positions.iloc[-1]
    finished = positions[positions["Finished"]]
    best = finished.loc[finished["Pos"].idxmin()] if not finished.empty else None

    figures = [("Platz", f"{latest['Pos']}.", f"Saison {latest['Season']}"),
               ("Punkte", f"{latest['Pts']}", f"nach {latest['Played']} Spielen")]
    if best is not None:
        figures.append(("Beste Saison", f"{best['Pos']}.", f"{best['Season']}, {best['Pts']} Punkte"))
    figures.append((league.name, f"{len(positions)}", f"{'Saison' if len(positions) == 1 else 'Saisons'} seit 2005/06"))
    figure_cards(figures)

    show_chart, show_table = section("Tabellenplatz je Saison", "positions")
    if show_chart:
        relegation = tables.groupby("Season")["SeasonStart"].first().map(league.relegation_from)
        show(charts.position_chart(positions, relegation, int(tables["Teams"].max()),
                                   best["Season"] if best is not None else None, theme().visible(clubs.get(team).primary), theme()))
        st.caption("Markiert sind die beste und die letzte Saison. Lücken: Saisons außerhalb dieser Liga. "
                   f"Die Abstiegszone beginnt aktuell bei Platz {relegation.iloc[-1]}. {league.relegation_note}")
    if show_table:
        data_table(["Saison", "Platz", "Spiele", "Diff.", "Punkte"], [
            [r.Season, f"{r.Pos}.", r.Played, signed(r.GD, 0), r.Pts] for r in positions[::-1].itertuples()])

    season = latest["Season"]
    show_chart, show_table = section(f"Saisonverlauf {season}", "course")
    table = tables[tables["Season"] == season].set_index("Team")
    course = standings.position_course(team_view, season, table)
    course = course[(course["Team"] == team) & (course["Match"] <= latest["Played"])]
    color = theme().visible(clubs.get(team).primary)
    if show_chart:
        show(charts.season_course_chart(course, len(table), league.relegation_from(int(latest["SeasonStart"])), color, theme()))
    if show_table:
        played = games[games["Season"] == season]
        data_table(["Gegner", "Ergebnis", "Punkte", "Platz"], [
            [club_cell(g.Opponent, f"{'Zu Hause' if g.IsHome else 'Auswärts'}, {g.Date:%d.%m.%Y}"), f"{g.GoalsFor}:{g.GoalsAgainst}", c.Points, f"{c.Pos}."]
            for g, c in reversed(list(zip(played.itertuples(), course.itertuples())))])
    halves = [season_games["Points"] for _, season_games in games[games["Season"] == season].groupby(
        games[games["Season"] == season].reset_index().index.to_numpy() >= len(table) - 1)]
    st.caption("Tabellenplatz nach jedem Spiel, gepunktete Linie: Beginn der Abstiegszone. "
               + (f"Hinrunde: {halves[0].sum()} Punkte, Rückrunde: {halves[1].sum()} Punkte aus {len(halves[1])} Spielen. " if len(halves) == 2 else "")
               + "Bei Nachholspielen kann der Stand vom damaligen Spieltag abweichen.")

    elo = load_elo_course(matches, team, VERSION)
    show_chart, show_table = section("Formkurve", "elo")
    peak, low = elo.loc[elo["Elo"].idxmax()], elo.loc[elo["Elo"].idxmin()]
    if show_chart:
        show(charts.elo_chart(elo, color, theme()))
    if show_table:
        data_table(["Saison", "Beginn", "Höchster", "Tiefster", "Ende"], [
            [name, *(f"{value:.0f}" for value in (e.iloc[0], e.max(), e.min(), e.iloc[-1]))]
            for name, e in reversed(list(elo.assign(Season=[*games["Season"], games["Season"].iloc[-1]]).groupby("Season")["Elo"]))])
    st.caption(f"Elo-Rating: steigt mit Siegen, vor allem gegen starke Gegner, und fällt mit Niederlagen. 1500 (gepunktet) ist der Startwert. "
               f"Höchststand: {peak['Elo']:.0f} am {peak['Date']:%d.%m.%Y}, Tiefststand: {low['Elo']:.0f} am {low['Date']:%d.%m.%Y}. "
               "Lücken: Jahre in einer anderen Liga.")


def trait_value(trait, value):
    text = signed(value, trait.digits) if trait.signed else number(value, trait.digits)
    return f"{text} %" if trait.percent else text


def trait_rows(profile, color):
    """One line per trait: every club is a dot, the selected one stands out in its colour."""
    rows = ""
    for row in profile.itertuples():
        dots = "".join(f'<i style="left:{share * 100:.1f}%"></i>' for share in row.Shares)
        rows += (f'<div class="trait"><div><div class="name">{escape(row.Trait.label)}</div>'
                 f'<div class="note">{escape(row.Trait.note)}</div></div>'
                 f'<div class="strip">{dots}<i class="club" style="left:{row.Share * 100:.1f}%;background:{color}"></i></div>'
                 f'<div class="value">{trait_value(row.Trait, row.Value)}</div>'
                 f'<div class="rank">Rang {row.Rank} von {row.Clubs}</div></div>')
    st.html(f'<div style="padding:4px 20px;{CARD}">{rows}</div>')


def bar_rows(rows, narrow=False):
    """Ranking as bars. Rows are (image HTML, name, left edge in %, width in %, colour, value); a left edge of
    None means the bars start at the left, otherwise they grow from the zero line in the middle."""
    body = ""
    for image, name, left, width, color, value in rows:
        css = "track" if left is None else "track diverging"
        body += (f'<div class="bar-row"><div class="name">{image}<span>{escape(name)}</span></div>'
                 f'<div class="{css}"><div style="left:{left or 0:.2f}%;width:{width:.2f}%;background:{color}"></div></div>'
                 f'<div class="value">{escape(value)}</div></div>')
    st.html(f'<div{" class=narrow" if narrow else ""} style="padding:10px 20px;{CARD}">{body}</div>')


def column_title(text):
    st.html(f'<div style="font-weight:600;font-size:1.15rem">{escape(text)}</div>')


def club_cell(team, note=""):
    small = f"<small>{escape(note)}</small>" if note else ""
    return f"<div>{crest(team, 28)}<span>{escape(team_name(team))}{small}</span></div>"


def match_cards(entries):
    """Cards with a crest, a name, a note and a large value, given as (team, name, note, value, unit)."""
    st.html("".join(
        f'<div class="match" style="{CARD}">{crest(team, 40)}<div class="text"><div class="name">{escape(name)}</div>'
        f'<div class="note">{escape(note)}</div></div><div><div class="value">{escape(value)}</div>'
        f'<div class="note" style="text-align:right">{escape(unit)}</div></div></div>'
        for team, name, note, value, unit in entries))


def outcome_rows(table, league=True):
    """One bar of wins, draws and losses per situation. `table` comes from situations.balance."""
    body = ""
    for r in table.itertuples():
        counts = [("Siege", r.W, WIN), ("Remis", r.D, DRAW), ("Niederlagen", r.L, LOSS)]
        shares = rounded_percentages([n / r.Played for _, n, _ in counts])
        bar = "".join(f'<div style="flex:{n} 0 0;background:{color}"></div>' for _, n, color in counts if n)
        legend = "".join(f'<span><i style="background:{color}"></i>{share:.0f} % {label}</span>'
                         for (label, _, color), share in zip(counts, shares))
        yardstick = f'<div class="note">Liga: {number(r.League)}</div>' if league else '<div class="note">Pkt./Spiel</div>'
        body += (f'<div class="outcome"><div><div class="name">{escape(r.Group)}</div>'
                 f'<div class="note">{r.Played} {"Spiel" if r.Played == 1 else "Spiele"}</div></div>'
                 f'<div class="results"><div class="bar">{bar}</div><div class="legend">{legend}</div></div>'
                 f'<div><div class="value">{number(r.PPG)}</div>{yardstick}</div></div>')
    st.html(f'<div style="padding:4px 20px;{CARD}">{body}</div>')


def outcome_table(label, table, league=True):
    data_table([label, "Sp.", "S", "U", "N", "Schnitt"], [
        [f"<div><span>{escape(r.Group)}{f'<small>Liga: {number(r.League)}</small>' if league else ''}</span></div>",
         r.Played, r.W, r.D, r.L, number(r.PPG)] for r in table.itertuples()])


def opponents_tab(team_view, tables, team):
    """Record against single clubs and against strong and weak ones."""
    games = team_view[team_view["Team"] == team]
    duel_section(team_view, tables, team, games)

    show_chart, show_table = section("Gegen starke und schwache Gegner", "strength")
    strength = situations.by_opponent_strength(team_view, tables, team)
    if show_chart:
        outcome_rows(strength)
    if show_table:
        outcome_table("Gegner aus", strength)
    st.caption("Punkte pro Spiel, aufgeteilt nach dem Tabellenplatz des Gegners am Ende der jeweiligen Saison, in der laufenden nach dem aktuellen. "
               "Liga: Schnitt aller Vereine gegen dieselbe Gruppe.")

    favourites_section(games)


def duel_section(team_view, tables, team, games):
    meetings = games.groupby("Opponent").agg(Last=("Season", "max"), Count=("Date", "size"), Date=("Date", "max"))
    opponent = st.session_state.get("duel")
    if opponent not in meetings.index:
        opponent = meetings.sort_values(["Last", "Count", "Date"]).index[-1]  # the most frequent current one
    left, _ = st.columns(2)
    with left:
        picker.field("Gegner", "duel", club_item(opponent), "Gegner wählen", lambda: club_options(list(meetings.index), tables),
                     lambda picked: st.session_state.update(duel=picked))
    duels = games[games["Opponent"] == opponent]
    fixture_header(team, opponent)
    shares = duels["Result"].value_counts(normalize=True)
    probability_bar([("Siege", shares.get("W", 0), WIN), ("Remis", shares.get("D", 0), DRAW), ("Niederlagen", shares.get("L", 0), LOSS)])
    st.space("medium")
    run, run_label = situations.current_run(duels)
    figure_cards([
        ("Duelle", f"{len(duels)}", f"seit {duels['Season'].iloc[0]}"),
        ("Punkte pro Spiel", number(duels["Points"].mean()), f"gegen alle Gegner: {number(games['Points'].mean())}"),
        ("Tore", f"{duels['GoalsFor'].sum()}:{duels['GoalsAgainst'].sum()}", "aus Vereinssicht"),
        ("Aktuelle Serie", f"{run}", run_label),
    ])

    show_chart, show_table = section("Alle Duelle", "duels")
    if show_chart:
        show(charts.duel_chart(duels, theme()), height=280)
        extremes = situations.duel_records(duels)
        for column, (label, m) in zip(st.columns(2, gap="medium"), extremes):
            with column:
                match_cards([(opponent, label, f"{'Zu Hause' if m['IsHome'] else 'Auswärts'}, {m['Date']:%d.%m.%Y}",
                              f"{m['GoalsFor']}:{m['GoalsAgainst']}", "")])
    if show_table:
        data_table(["Datum", "Spielort", "Pause", "Ergebnis"], [
            [f'<div><span>{r.Date:%d.%m.%Y}</span></div>', f'<span class="text">{"Zu Hause" if r.IsHome else "Auswärts"}</span>',
             half_time_score(r), f"{r.GoalsFor}:{r.GoalsAgainst}"] for r in duels[::-1].itertuples()])
    st.caption(("Tordifferenz je Spiel, das jüngste rechts. " if show_chart else "") + "Ligaspiele seit 2005/06, Ergebnisse aus Vereinssicht. "
               "Pokalspiele und Duelle in anderen Ligen sind nicht dabei.")

    show_chart, show_table = section(f"Zu Hause und auswärts gegen {team_name(opponent)}", "duel_venues")
    venues = situations.balance(duels, duels["IsHome"].map({True: "Zu Hause", False: "Auswärts"}), team, ["Zu Hause", "Auswärts"])
    if show_chart:
        outcome_rows(venues, league=False)
    if show_table:
        outcome_table("Spielort", venues, league=False)


def half_time_score(match):
    return "–" if pd.isna(match.HalfTimeFor) else f"{match.HalfTimeFor:.0f}:{match.HalfTimeAgainst:.0f}"


def favourites_section(games):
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
    show_chart, show_table = section("Lieblings- und Angstgegner", "opponents")
    if show_chart:
        # With few opponents, split the list so that nobody shows up on both sides
        favourites = opponents.head(min(TOP_OPPONENTS, (len(opponents) + 1) // 2))
        bogeys = opponents.iloc[len(favourites):].tail(TOP_OPPONENTS).iloc[::-1]
        for column, label, group in zip(st.columns(2, gap="medium"), ("Lieblingsgegner", "Angstgegner"),
                                        (favourites, bogeys)):
            if not group.empty:
                with column:
                    st.html(f'<div style="font-weight:600;font-size:1.15rem">{label}</div>')
                    opponent_cards(group)
    if show_table:
        data_table(["Gegner", "Sp.", "S", "U", "N", "Schnitt"], [
            [f"<div>{crest(name, 28)}<span>{escape(team_name(name))}</span></div>",
             r.Played, r.Wins, r.Draws, r.Losses, number(r.PPG)]
            for name, r in zip(opponents.index, opponents.itertuples())])
    st.caption(f"Sortiert nach Punkten pro Spiel, nur Gegner mit mindestens {MIN_MEETINGS} Duellen seit 2005/06. "
               f"Durchschnitt gegen alle Gegner: {number(games['Points'].mean())} Punkte pro Spiel.")


def course_tab(team_view, team):
    """How matches develop after the break, and how the club reacts to its previous result."""
    games = team_view[team_view["Team"] == team]
    known = games.dropna(subset=["HalfTimeFor", "HalfTimeAgainst"])
    if known.empty:
        st.info("Für diesen Verein gibt es keine Halbzeitstände.")
    else:
        half_time_section(team_view, team, known)

    show_chart, show_table = section("Reaktion auf das letzte Spiel", "reaction")
    reaction = situations.after_result(team_view, team)
    if show_chart:
        outcome_rows(reaction)
    if show_table:
        outcome_table("Situation", reaction)
    st.caption(f"Ergebnis des nächsten Ligaspiels derselben Saison. Hohe Niederlage: mindestens {situations.HEAVY_DEFEAT} Tore Unterschied, "
               f"auch in der Zeile darüber enthalten. Durchschnitt über alle Spiele: {number(games['Points'].mean())} Punkte. "
               "Liga: Schnitt aller Vereine in derselben Lage. Nach Siegen liegt er höher, weil starke Vereine öfter gewinnen.")


def half_time_section(team_view, team, known):
    states = situations.by_half_time(team_view, team)
    by_state = states.set_index("Group").reindex(builder.HALF_TIMES, fill_value=0)
    ahead, behind = by_state.loc["Führung"], by_state.loc["Rückstand"]
    goals, early = known["GoalsFor"].sum(), known["HalfTimeFor"].sum()
    figures = [("Spiele gedreht", f"{behind['W']:.0f}", f"Siege nach {behind['Played']:.0f} Pausenrückständen"),
               ("Führung verspielt", f"{ahead['D'] + ahead['L']:.0f}", f"von {ahead['Played']:.0f} Pausenführungen nicht gewonnen")]
    if goals:
        figures.append(("Tore nach der Pause", percent(1 - early / goals), f"{goals - early:.0f} von {goals} Toren"))
    figure_cards(figures)

    show_chart, show_table = section("Von der Halbzeit zum Endstand", "half_time")
    titles = {"Führung": "Führung zur Pause", "Gleichstand": "Gleichstand zur Pause", "Rückstand": "Rückstand zur Pause"}
    states = states.assign(Group=states["Group"].map(titles))
    if show_chart:
        outcome_rows(states)
    if show_table:
        outcome_table("Halbzeit", states)
    st.caption(f"Was aus dem Halbzeitstand wurde, rechts die Punkte pro Spiel. Grundlage: {len(known)} Ligaspiele seit 2005/06. "
               "Liga: Schnitt aller Vereine in derselben Lage.")

    rescued, wasted = situations.turnarounds(known)
    if rescued.empty and wasted.empty:
        return
    show_chart, show_table = section("Aufholjagden und verspielte Führungen", "turnarounds")
    if show_chart:
        for column, label, group in zip(st.columns(2, gap="medium"), ("Größte Aufholjagden", "Verspielte Führungen"), (rescued, wasted)):
            if not group.empty:
                with column:
                    column_title(label)
                    match_cards([(r.Opponent, team_name(r.Opponent), f"{'Zu Hause' if r.IsHome else 'Auswärts'}, {r.Date:%d.%m.%Y}. "
                                  f"Zur Pause {half_time_score(r)}", f"{r.GoalsFor}:{r.GoalsAgainst}", "") for r in group.itertuples()])
    if show_table:
        data_table(["Gegner", "Pause", "Ergebnis"], [
            [club_cell(r.Opponent, f"{'Zu Hause' if r.IsHome else 'Auswärts'}, {r.Date:%d.%m.%Y}"), half_time_score(r), f"{r.GoalsFor}:{r.GoalsAgainst}"]
            for group in (rescued, wasted) for r in group.itertuples()])
    st.caption("Die höchsten Pausenrückstände, aus denen noch Punkte wurden, und die höchsten Pausenführungen ohne Sieg. "
               "Ergebnisse aus Vereinssicht. Zwischenstände innerhalb einer Halbzeit enthalten die Daten nicht.")


def dna_tab(league, team_view, tables, team, seasons):
    """What sets the club apart, with the other clubs of the league as a yardstick."""
    games = team_view[team_view["Team"] == team]
    color = theme().visible(clubs.get(team).primary)
    profile = dna.fingerprint(team_view, team)
    if profile.empty:
        st.info(f"{team_name(team)} hat in dieser Liga zu wenige Spiele für einen Vergleich.")
    else:
        titles = dna.highlights(profile)
        if titles:
            figure_cards([(title, trait_value(row["Trait"], row["Value"]),
                           f"{row['Trait'].note}, Rang {row['Rank']} von {row['Clubs']}") for title, row in titles])
        show_chart, show_table = section("Fingerabdruck", "fingerprint")
        if show_chart:
            trait_rows(profile, color)
        if show_table:
            data_table(["Merkmal", "Wert", "Liga-Mitte", "Rang"], [
                [f"<div><span>{escape(r.Trait.label)}</span></div>", trait_value(r.Trait, r.Value),
                 trait_value(r.Trait, r.Median), f"{r.Rank}/{r.Clubs}"] for r in profile.itertuples()])
        note = (f"Alle Spiele seit 2005/06, soweit Daten vorliegen. Jeder Punkt ist ein Verein mit mindestens {dna.MIN_MATCHES} Spielen "
                "in dieser Liga; je weiter rechts, desto höher der Rang. Rang 1 heißt höchster Wert, bei Gegentoren niedrigster.")
        if len(games) < dna.MIN_MATCHES:
            note += f" Vorsicht: {team_name(team)} kommt nur auf {len(games)} Spiele, die Werte sind entsprechend unsicher."
        st.caption(note)

    market = dna.market_seasons(games)
    if not market.empty:
        show_chart, show_table = section("Gegen den Wettmarkt", "market")
        if show_chart:
            show(charts.market_chart(market, seasons, theme()), height=300)
        if show_table:
            data_table(["Saison", "Spiele", "Punkte", "Erwartet", "Unterschied"], [
                [r.Season, r.Played, r.Points, number(r.Expected, 1), signed(r.Diff)] for r in market[::-1].itertuples()])
        total = market["Diff"].sum()
        balance = f"{number(abs(total), 0)} Punkte {'mehr' if total > 0 else 'weniger'}"
        st.caption(f"Geholte Punkte minus die Punkte, die nach den Wettquoten zu erwarten waren. Über alle Saisons: {balance} als erwartet. "
                   "Ohne Punktabzüge.")

    wins, losses = dna.surprises(games)
    if not wins.empty or not losses.empty:
        show_chart, show_table = section("Sensationen und Blamagen", "surprises")
        if show_chart:
            for column, label, group in zip(st.columns(2, gap="medium"), ("Größte Sensationen", "Größte Blamagen"), (wins, losses)):
                if not group.empty:
                    with column:
                        st.html(f'<div style="font-weight:600;font-size:1.15rem">{label}</div>')
                        match_cards([
                            (r.Opponent, team_name(r.Opponent), f"{'Zu Hause' if r.IsHome else 'Auswärts'}, {r.Date:%d.%m.%Y}. "
                             f"Wahrscheinlichkeit: {percent(r.Prob)}", f"{r.GoalsFor}:{r.GoalsAgainst}", "")
                            for r in group.itertuples()])
        if show_table:
            data_table(["Gegner", "Ergebnis", "Wahrsch."], [
                [f"<div>{crest(r.Opponent, 28)}<span>{escape(team_name(r.Opponent))}"
                 f"<small>{'Zu Hause' if r.IsHome else 'Auswärts'}, {r.Date:%d.%m.%Y}</small></span></div>", f"{r.GoalsFor}:{r.GoalsAgainst}", percent(r.Prob)]
                for group in (wins, losses) for r in group.itertuples()])
        st.caption("Siege und Niederlagen, die nach den Wettquoten vor dem Spiel am unwahrscheinlichsten waren. Ergebnisse aus Vereinssicht.")

    twins_section(league, team_view, tables, team, color)


def twins_section(league, team_view, tables, team, color):
    result = dna.season_twins(team_view, team)
    if result is None:
        st.subheader("Saison-Zwillinge")
        st.info(f"Für einen Vergleich braucht es mindestens {dna.MIN_PLAYED} Spiele und frühere Saisons mit gleich vielen Spieltagen.")
        return
    running = not features.is_finished(team_view, result.season)
    places = tables.set_index(["Team", "Season"])["Pos"]
    show_chart, show_table = section("Saison-Zwillinge", "twins")
    if show_chart:
        st.html(f'<div style="color:var(--text-secondary)">Punkte nach jedem Spiel: <strong style="color:var(--text)">'
                f'{escape(team_name(team))} {result.season}</strong> und die drei ähnlichsten Saisons der Ligageschichte seit 2005/06</div>')
        own = (crest_url(team), f"{team_name(team)} {result.season}", result.course)
        twins = [(crest_url(name), f"{team_name(name)} {season}", course) for name, season, course in result.twins]
        show(charts.twins_chart(own, twins, color, theme(), 380), height=380)
        match_cards([(name, f"{team_name(name)} {season}",
                      f"Nach {result.played} Spielen {course[result.played - 1]} Punkte, am Ende Platz {places[name, season]}",
                      str(course[-1]), "Punkte") for name, season, course in result.twins])
    if show_table:
        data_table(["Verein", "Saison", f"Nach {result.played} Sp.", "Am Ende", "Platz"], [
            [f"<div>{crest(name, 28)}<span>{escape(team_name(name))}</span></div>", season, course[result.played - 1], course[-1],
             f"{places[name, season]}."] for name, season, course in result.twins])
    st.caption("Verglichen wird der Punkteverlauf mit allen abgeschlossenen Saisons dieser Liga, die gleich viele Spieltage hatten. Ohne Punktabzüge.")

    same = result.same_points
    if running and len(same) >= dna.MIN_SAME_POINTS:
        st.subheader("Wohin führt das?")
        starts = same["Season"].str[:4].astype(int)
        relegated = [places[t, s] >= league.relegation_from(start) for t, s, start in zip(same["Team"], same["Season"], starts)]
        low, high = same["Final"].quantile([0.1, 0.9]).round().astype(int)
        figure_cards([
            ("Punkte am Ende", f"{same['Final'].median():.0f}", "mittlerer Wert der Vergleichsteams"),
            ("Übliche Spanne", f"{low}–{high}", "acht von zehn Teams landeten hier"),
            ("Abstiegszone", percent(sum(relegated) / len(relegated)), f"{sum(relegated)} von {len(relegated)} Teams"),
        ])
        points = result.course[-1]
        level = f"{points}" if not result.tolerance else f"{max(points - result.tolerance, 0)} bis {points + result.tolerance}"
        st.caption(f"Grundlage: alle {len(same)} Teams dieser Liga, die nach {result.played} Spielen {level} Punkte hatten. "
                   "Ein Blick in die Geschichte, keine Prognose des Modells.")


def records_tab(team_view, team):
    games = team_view[team_view["Team"] == team]
    playing = games["Season"].max() == team_view["Season"].max()

    show_chart, show_table = section("Rekordspiele", "records")
    matches = records.record_matches(games)
    if show_chart:
        columns = st.columns(2, gap="medium")
        # Wins on the left, defeats on the right
        for side, column in enumerate(columns):
            with column:
                match_cards([(m["Opponent"], label, f"{'Gegen' if m['IsHome'] else 'Bei'} {team_name(m['Opponent'])}, {m['Date']:%d.%m.%Y}",
                              f"{m['GoalsFor']}:{m['GoalsAgainst']}", "") for label, m in matches[side::2]])
    if show_table:
        data_table(["Rekord", "Datum", "Ergebnis"], [
            [f"<div><span>{label}<small>{escape(team_name(m['Opponent']))}</small></span></div>", f"{m['Date']:%d.%m.%Y}",
             f"{m['GoalsFor']}:{m['GoalsAgainst']}"] for label, m in matches])
    st.caption("Alle Spiele in dieser Liga seit 2005/06, Ergebnisse aus Vereinssicht. Bei gleich hohen Ergebnissen zählt das jüngste.")

    show_chart, show_table = section("Serien", "streaks")
    runs = records.streaks(games)
    if show_chart:
        rows = ""
        for r in runs.itertuples():
            current = r.Current if playing else 0
            value = f"{current} <small>von {r.Record}</small>" if playing else f"{r.Record}"
            width = current / r.Record * 100 if playing else 100
            rows += (f'<div class="streak"><div><div class="name">{escape(r.Label)}</div>'
                     f'<div class="note">Rekord: {r.From:%d.%m.%Y} bis {r.To:%d.%m.%Y}</div></div>'
                     f'<div class="track"><div style="width:{width:.1f}%;background:{WIN if r.Good else LOSS}"></div></div>'
                     f'<div class="value">{value}</div></div>')
        st.html(f'<div style="padding:4px 20px;{CARD}">{rows}</div>')
    if show_table:
        data_table(["Serie", "Rekord", *(["Aktuell"] if playing else [])], [
            [f"<div><span>{escape(r.Label)}<small>{r.From:%d.%m.%Y} bis {r.To:%d.%m.%Y}</small></span></div>", r.Record,
             *([r.Current] if playing else [])] for r in runs.itertuples()])
    st.caption(("Spiele in Folge: die aktuelle Serie im Verhältnis zum Rekord. " if playing else "Die längsten Serien, Spiele in Folge. ")
               + "Serien laufen über die Sommerpause weiter, aber nicht über Saisons in einer anderen Liga.")

    scoreline_section(records.scorelines(team_view, team), team)


def scoreline_section(scores, team):
    """Bingo card with all scorelines: the more frequent, the stronger the colour; missing ones stay empty."""
    show_chart, show_table = section("Ergebnis-Bingo", "scorelines")
    limit = records.GRID_GOALS
    inside = (scores["GoalsFor"] <= limit) & (scores["GoalsAgainst"] <= limit)
    grid = scores[inside].sort_values(["GoalsAgainst", "GoalsFor"])
    missing = scores[scores["Count"] == 0]
    common = scores.loc[scores["Count"].idxmax()]
    figures = [("Abgehakt", f"{(grid['Count'] > 0).sum()}/{len(grid)}", f"Ergebnisse bis {limit}:{limit}"),
               ("Häufigstes Ergebnis", f"{common['GoalsFor']}:{common['GoalsAgainst']}", f"{common['Count']}-mal")]
    if missing["League"].max() > 0:
        gap = missing.loc[missing["League"].idxmax()]
        figures.append(("Größte Lücke", f"{gap['GoalsFor']}:{gap['GoalsAgainst']}",
                        f"noch nie, in der Liga schon {gap['League']}-mal"))
    figure_cards(figures)
    if show_chart:
        cells = ""
        weakest, strongest = (25, 80) if theme().dark else (30, 100)  # white text needs a darker background
        for r in grid.itertuples():
            score = f"<b>{r.GoalsFor}:{r.GoalsAgainst}</b>"
            if not r.Count:
                cells += f'<div class="missing">{score}</div>'
                continue
            color = WIN if r.GoalsFor > r.GoalsAgainst else LOSS if r.GoalsFor < r.GoalsAgainst else DRAW
            # Square root, so that rare scorelines remain distinguishable next to the most frequent one
            strength = weakest + (strongest - weakest) * (r.Count / common["Count"]) ** 0.5
            hint = f"Zuletzt am {r.LastDate:%d.%m.%Y} gegen {team_name(r.LastOpponent)}"
            cells += (f'<div title="{escape(hint)}" style="background:color-mix(in srgb,{color} {strength:.0f}%,var(--card))">'
                      f'{score}<span>{r.Count}×</span></div>')
        st.space("small")
        st.html(f'<div class="bingo">{cells}</div>')
    if show_table:
        seen = scores[scores["Count"] > 0].sort_values("Count", ascending=False, kind="stable")
        data_table(["Ergebnis", "Anzahl", "Zuletzt", "Gegner"], [
            [f"<div><span>{r.GoalsFor}:{r.GoalsAgainst}</span></div>", r.Count, f"{r.LastDate:%d.%m.%y}", f'<span class="text">{escape(team_name(r.LastOpponent))}</span>']
            for r in seen.itertuples()])
    notes = [f"Ergebnisse aus Sicht von {team_name(team)}, die eigenen Tore stehen vorn."]
    if show_chart:
        notes.append("Kräftige Felder kamen oft vor, gestrichelte noch nie.")
        beyond = scores[~inside & (scores["Count"] > 0)]
        if not beyond.empty:
            notes.append("Außerhalb des Rasters: " + ", ".join(
                f"{r.GoalsFor}:{r.GoalsAgainst}" + (f" ({r.Count}-mal)" if r.Count > 1 else "") for r in beyond.itertuples()) + ".")
    st.caption(" ".join(notes))


def metric_seasons(team_view, team, metric):
    """Seasons of the club in this league for which the metric exists at all."""
    everything = builder.select(team_view, builder.Query(metric))
    return sorted(everything.loc[everything["Team"] == team, "Season"].unique())


def apply_example(seasons):
    """Fill the controls with the chosen example; everything it does not mention goes back to the default."""
    chosen = st.session_state["example"]
    if chosen:
        set_query(EXAMPLES[chosen], seasons)
        st.session_state["example"] = None


def set_query(query, seasons):
    for field, key in QUERY_KEYS.items():
        st.session_state[key] = getattr(query, field)
    st.session_state["against"] = None
    st.session_state["period"] = (seasons[0], seasons[-1])


def builder_tab(league, team_view, tables, team, seasons):
    """Statistics put together by the user. The settings are part of the URL, so every result can be shared."""
    st.pills("Beispiele", list(EXAMPLES), key="example", on_change=apply_example, args=(seasons,))
    everywhere = {"bind": "query-params", "persist_state": "session"}

    left, right = st.columns(2)
    with left:
        metric = st.selectbox("Kennzahl", list(builder.METRICS), key="metric", filter_mode=None, **everywhere)
    with right:
        grouping = st.selectbox("Aufgeteilt nach", list(builder.GROUPINGS), key="group", filter_mode=None, **everywhere)
    switch = {"default": builder.ALL, "required": True, "width": "stretch", **everywhere}
    left, right = st.columns(2)
    with left:
        venue = st.segmented_control("Spielort", [builder.ALL, *builder.VENUES], key="venue", **switch)
        half_time = st.segmented_control("Halbzeitstand", [builder.ALL, *builder.HALF_TIMES], key="halftime", **switch)
    opponents = list(team_view.loc[team_view["Team"] == team, "Opponent"].unique())
    opponent = st.session_state.get("against")
    if opponent not in opponents:
        opponent = None
    everyone = {"id": "", "name": "Alle Gegner", "note": league.name, "image": theme().logo(league), "search": ""}

    def opponent_options():
        options = club_options(opponents, tables)
        options["items"].append(everyone)
        for sort in options["sorts"]:
            sort["groups"].insert(0, {"title": "", "ids": [""]})
        return options

    with right:
        role = st.segmented_control("Rolle laut Wettquoten", [builder.ALL, *builder.ROLES], key="role", **switch)
        picker.field("Gegner", "against", club_item(opponent) if opponent else everyone, "Gegner wählen", opponent_options,
                     lambda picked: st.session_state.update(against=picked or None))
    period = st.select_slider("Zeitraum", seasons, value=(seasons[0], seasons[-1]), key="period", **everywhere)
    query = builder.Query(metric, grouping, venue, half_time, role, opponent, tuple(period))

    selected = builder.select(team_view, query)
    groups = builder.evaluate(selected, team, query)
    kind = builder.METRICS[metric]

    def text(value):
        digits = 1 if kind.percent else 2
        return (signed(value, digits) if kind.signed else number(value, digits)) + (" %" if kind.percent else "")

    show_chart, show_table = section(builder.describe(query, team_name(opponent) if opponent else None), "custom")
    if groups.empty:
        st.info("Zu dieser Kombination gibt es keine Spiele. Nimm einen Filter heraus oder erweitere den Zeitraum.")
        return
    own = selected.loc[selected["Team"] == team, "Value"]
    figure_cards([
        (team_name(team), text(own.mean()), "Durchschnitt aller ausgewählten Spiele"),
        ("Liga-Schnitt", text(selected["Value"].mean()), "alle Vereine, gleiche Filter"),
        ("Spiele", f"{len(own)}", f"{query.seasons[0]} bis {query.seasons[1]}"),
    ])
    if show_chart:
        # Opponents with the most matches, still sorted by value
        shown = groups
        if grouping == "Gegner":
            shown = groups.loc[groups["Matches"].nlargest(MAX_BARS).index.sort_values()]
            shown = shown.assign(Group=shown["Group"].map(team_name))
        st.space("small")
        show(charts.custom_chart(shown, grouping == "Gegner", theme().visible(clubs.get(team).primary),
                                 " %" if kind.percent else "", theme()),
             height=max(120, 34 * len(shown)) if grouping == "Gegner" else 340)
    if show_table:
        rows = groups[::-1] if grouping == "Saison" else groups
        data_table([grouping, "Spiele", "Wert", "Liga"], [
            [f"<div>{crest(r.Group, 28)}<span>{escape(team_name(r.Group))}</span></div>" if grouping == "Gegner" else r.Group,
             r.Matches, text(r.Value), text(r.League)] for r in rows.itertuples()])
    notes = ["Balken: Verein. Strich: Liga-Schnitt mit denselben Filtern."] if show_chart else []
    if show_chart and len(groups) > MAX_BARS and grouping == "Gegner":
        notes.append(f"Gezeigt sind die {MAX_BARS} häufigsten Gegner, alle stehen in der Tabelle.")
    if groups["Few"].any():
        notes.append(f"{'Blasse Balken beruhen' if show_chart else 'Manche Werte beruhen'} auf weniger als {builder.FEW_MATCHES} Spielen "
                     "und sagen wenig aus.")
    available = metric_seasons(team_view, team, metric)
    played = team_view.loc[team_view["Team"] == team, "Season"].nunique()
    if len(available) < played:
        notes.append(f"Daten zu dieser Kennzahl gibt es für {len(available)} von {played} Saisons.")
    notes.append("Zum Speichern oder Teilen einfach die Adresse der Seite kopieren.")
    st.caption(" ".join(notes))
    if query != builder.Query(seasons=(seasons[0], seasons[-1])):
        st.button("Auswahl zurücksetzen", on_click=set_query, args=(builder.Query(), seasons))


def venue_tab(team_view, team, seasons):
    """How the club does at home compared to away, with the league as a yardstick."""
    games = team_view[team_view["Team"] == team]
    venues = {"Zu Hause": games[games["IsHome"]], "Auswärts": games[~games["IsHome"]]}
    home_ppg, away_ppg = (g["Points"].mean() for g in venues.values())
    league = team_view.groupby("IsHome")["Points"].mean()
    figure_cards([
        ("Zu Hause", number(home_ppg), "Punkte pro Spiel"),
        ("Auswärts", number(away_ppg), "Punkte pro Spiel"),
        ("Heimvorteil", signed(home_ppg - away_ppg, 2), "Heim minus auswärts"),
        ("Liga-Schnitt", signed(league[True] - league[False], 2), "Heimvorteil aller Vereine"),
    ])

    # Away wins get the lighter green, as everywhere in the app
    for column, (name, subset), win_color in zip(st.columns(2, gap="large"), venues.items(), (WIN, WIN_LIGHT)):
        shares = subset["Result"].value_counts(normalize=True)
        with column:
            st.subheader(name)
            probability_bar([("Siege", shares.get("W", 0), win_color), ("Remis", shares.get("D", 0), DRAW),
                             ("Niederlagen", shares.get("L", 0), LOSS)])
            st.caption(f"{len(subset)} Spiele seit 2005/06")

    show_chart, show_table = section("Punkte pro Spiel je Saison", "venues")
    ppg = games.groupby(["Season", "IsHome"])["Points"].mean().unstack().reindex(seasons)
    ppg = ppg.rename(columns={True: "Heim", False: "Auswärts"})[["Heim", "Auswärts"]]
    ppg.columns.name = None
    if show_chart:
        show(charts.points_chart(ppg, theme().line_colors(clubs.get(team)), theme()))
    if show_table:
        data_table(["Saison", "Heim", "Auswärts", "Unterschied"], [
            [r.Index, number(r.Heim), number(r.Auswärts), signed(r.Heim - r.Auswärts, 2)]
            for r in ppg.dropna()[::-1].itertuples()])


def forecast_tab(league, matches, team_view, tables, team):
    current = sorted(data.list_teams(matches, season_start=matches["SeasonStart"].max()), key=team_name)
    if team not in current:
        st.info(f"{team_name(team)} spielt aktuell nicht in dieser Liga ({league.name}). Prognosen gibt es nur für aktuelle Teilnehmer.")
        return
    outcome_model, ratings, scores = load_model(matches, VERSION)

    left, right = st.columns(2)
    opponents = [t for t in current if t != team]
    state = f"opponent_{league.code}_{team}"
    opponent = st.session_state.get(state)
    if opponent not in opponents:
        opponent = max(opponents, key=ratings.get)  # the strongest rival
    with left:
        picker.field("Gegner", "opponent", club_item(opponent), "Gegner wählen",
                     lambda: club_options(opponents, tables), lambda picked: st.session_state.update({state: picked}))
    venue = right.segmented_control("Spielort", ["Gesamt", "Heimspiel", "Auswärtsspiel"], default="Gesamt",
                                    required=True, width="stretch")

    # Win, draw and loss from the club's side; "Gesamt" averages the home and the away fixture
    at_home = model.predict_fixture(outcome_model, ratings, team_view, team, opponent)
    away = model.predict_fixture(outcome_model, ratings, team_view, opponent, team)
    by_venue = {"Heimspiel": (at_home["H"], at_home["D"], at_home["A"]),
                "Auswärtsspiel": (away["A"], away["D"], away["H"])}
    by_venue["Gesamt"] = tuple(sum(pair) / 2 for pair in zip(*by_venue.values()))
    win, draw, loss = by_venue[venue]

    fixture_header(team, opponent)
    probability_bar([("Sieg", win, WIN_LIGHT if venue == "Auswärtsspiel" else WIN),
                     ("Remis", draw, DRAW), ("Niederlage", loss, LOSS)])
    if venue == "Gesamt":
        st.caption("Durchschnitt aus Heim- und Auswärtsspiel.")

    st.subheader("Grundlage der Prognose")
    (pts, gd), (opponent_pts, opponent_gd) = (model.recent_form(team_view, t) for t in (team, opponent))
    team_comparison(team, opponent, [
        ("Elo-Rating", "Spielstärke aus allen Spielen", f"{ratings[team]:.0f}", f"{ratings[opponent]:.0f}",
         ratings[team] - ratings[opponent]),
        ("Punkte pro Spiel", "letzte 5 Spiele", number(pts, 1), number(opponent_pts, 1), pts - opponent_pts),
        ("Tordifferenz pro Spiel", "letzte 5 Spiele", signed(gd), signed(opponent_gd), gd - opponent_gd),
    ])
    st.caption(f"Dazu kommt je nach Spielort der Heimvorteil. In den letzten zwei abgeschlossenen Saisons lag das Modell ligaweit bei "
               f"{percent(scores['model'])} der Spiele richtig, immer auf Heimsieg zu tippen hätte "
               f"{percent(scores['home'])} gebracht. Verletzungen, Sperren und Transfers kennt das Modell nicht.")


def standings_tab(league, matches, team_view, tables, seasons):
    state = f"season_{league.code}"
    season = st.session_state.get(state, seasons[-1])
    winners = tables[tables["Pos"] == 1].set_index("Season")
    left, right, _ = st.columns([1, 1, 1])
    with left:
        picker.field("Saison", "season", season_item(season, winners.loc[season]), "Saison wählen",
                     lambda: season_options(seasons, winners), lambda picked: st.session_state.update({state: picked}))
    variant = right.selectbox("Tabelle", [FULL_TABLE, *standings.VARIANTS], key="table", filter_mode=None,
                              bind="query-params", persist_state="session")
    table = tables[tables["Season"] == season].set_index("Team")
    start = int(table["SeasonStart"].iloc[0])
    relegation = league.relegation_from(start)
    finished = table["Finished"].all()
    last_match = matches.loc[matches["Season"] == season, "Date"].max()
    notes = ["Abschlusstabelle." if finished else f"Stand: {last_match:%d.%m.%Y}."]
    if variant == FULL_TABLE:
        league_standings(table, relegation)
        notes.append("Gepunktete Linie: Beginn der Abstiegszone.")
        if finished and table["Played"].max() < 2 * (len(table) - 1) - 1:
            notes.append("Die Saison wurde vorzeitig abgebrochen.")
        deducted = 3 * table["W"] + table["D"] - table["Pts"]
        if (deducted > 0).any():
            notes.append("Punktabzüge: " + ", ".join(f"{team_name(t)} {n}" for t, n in deducted[deducted > 0].items()) + ".")
        if start in league.season_notes:
            notes.append(league.season_notes[start])
        st.caption(" ".join(notes))
    else:
        part = standings.partial_table(team_view, season, variant)
        if part is None:
            st.info(f"Für die {variant} {season} gibt es noch keine Spiele.")
        else:
            league_standings(part, None)
            explanation = {"Halbzeittabelle": "So stünde es, wenn jedes Spiel nach 45 Minuten vorbei wäre.",
                           "Hinrunde": f"Die ersten {len(table) - 1} Spiele jedes Vereins.",
                           "Rückrunde": f"Alle Spiele ab dem {len(table)}. jedes Vereins."}.get(variant, "")
            st.caption(f"{notes[0]} {explanation} Ohne Punktabzüge.".replace("  ", " "))

    show_chart, show_table = section("Saisonverlauf", "race")
    course = standings.position_course(team_view, season, table)
    if show_chart:
        order = list(table.index)
        height = 26 * len(order)
        show(charts.title_race_chart(
            course, {t: theme().visible(clubs.get(t).primary) for t in order}, {t: crest_url(t) for t in order},
            {t: team_name(t) for t in order}, order[:3], relegation, theme(), height), height=height)
    if show_table:
        # How long every team was in which part of the table
        spells = course.groupby("Team")["Pos"].agg(
            First=lambda p: (p == 1).sum(), Down=lambda p: (p >= relegation).sum(), Best="min", Worst="max").reindex(table.index)
        data_table(["Verein", "Platz 1", "Abstieg", "Plätze"], [
            [club_cell(r.Index), f"{r.First}×", f"{r.Down}×", f"{r.Best}–{r.Worst}" if r.Best < r.Worst else f"{r.Best}"] for r in spells.itertuples()])
    st.caption("Tabellenplatz nach jedem Spiel. " + ("Farbig sind die ersten drei; fahre über eine Linie, um einen anderen Verein hervorzuheben. "
                                                      if show_chart else "Wie oft ein Verein vorn oder in der Abstiegszone stand, daneben beste und schlechteste Platzierung. ")
               + "Bei Nachholspielen kann der Stand vom damaligen Spieltag abweichen. Punktabzüge zählen erst am Ende.")

    luck = standings.luck_table(team_view, season)
    if luck.empty:
        return
    show_chart, show_table = section("Glückstabelle", "luck")
    if show_chart:
        limit = max(luck["Diff"].abs().max(), 1)
        rows = []
        for r in luck.itertuples():
            width = abs(r.Diff) / limit * 50
            rows.append((crest(r.Team, 26), team_name(r.Team), 50 if r.Diff >= 0 else 50 - width, width,
                         WIN if r.Diff >= 0 else LOSS, signed(r.Diff)))
        bar_rows(rows)
    if show_table:
        data_table(["Verein", "Punkte", "Erwartet", "Differenz"], [
            [club_cell(r.Team), r.Points, number(r.Expected, 1), signed(r.Diff)] for r in luck.itertuples()])
    st.caption("Geholte Punkte minus die Punkte, die nach den Wettquoten zu erwarten waren. Grün: mehr als erwartet, rot: weniger. "
               "Das kann Glück sein oder ein Team, das die Wettanbieter falsch eingeschätzt haben. Ohne Punktabzüge.")


def season_forecast_tab(league, matches, tables):
    """Chances for the title and relegation, from playing the rest of the season thousands of times."""
    forecast = load_forecast(league.code, matches, VERSION)
    if forecast is None:
        st.info(f"Eine Prognose gibt es, sobald in der neuen Saison jeder Verein mindestens {simulation.MIN_PLAYED} Spiele hat. "
                "Nach dem letzten Spieltag endet sie.")
        return
    table = tables[tables["Season"] == tables["Season"].max()].set_index("Team").reindex(forecast.index)
    places = forecast.drop(columns="Points")
    relegation = league.relegation_from(int(table["SeasonStart"].iloc[0]))
    upper = league.promotion or 4
    upper_name = "Aufstieg" if league.promotion else "Top 4"
    chances = pd.DataFrame({"Title": places[1], "Upper": places.loc[:, :upper].sum(axis=1).clip(upper=1),
                            "Down": places.loc[:, relegation:].sum(axis=1).clip(upper=1)})
    # The title chances are shares of one whole and must add up to 100
    title_percent = pd.Series(rounded_percentages(chances["Title"]), index=chances.index)
    texts = {"Title": {t: chance(chances.loc[t, "Title"], title_percent[t]) for t in chances.index},
             "Upper": {t: chance(p) for t, p in chances["Upper"].items()}, "Down": {t: chance(p) for t, p in chances["Down"].items()}}

    favourite, endangered = chances["Title"].idxmax(), chances["Down"].idxmax()
    figure_cards([
        ("Titelfavorit", texts["Title"][favourite], team_name(favourite)),
        ("Größte Abstiegssorgen", texts["Down"][endangered], team_name(endangered)),
        ("Punkte am Ende", f"{forecast.loc[favourite, 'Points']:.0f}", f"im Schnitt für {team_name(favourite)}"),
        ("Noch offen", f"{len(simulation.remaining_fixtures(matches[matches['Season'] == matches['Season'].max()]))}", "Spiele"),
    ])

    show_chart, show_table = section("Wer holt was?", "chances")
    if show_chart:
        groups = [("Title", "Meisterschaft"), ("Upper", "Direkter Aufstieg" if league.promotion else "Top 4"), ("Down", "Abstiegszone")]
        left, right = st.columns(2, gap="medium")
        # The upper end of the table on the left, the lower end on the right
        for (key, label), column in zip(groups, (left, left, right)):
            likely = chances[chances[key] >= 0.01].sort_values(key, ascending=False)
            with column:
                if key == "Upper":
                    st.space("small")
                column_title(label)
                bar_rows([(crest(t, 26), team_name(t), None, p * 100, theme().visible(clubs.get(t).primary), texts[key][t])
                          for t, p in likely[key].items()], narrow=True)
    if show_table:
        data_table(["Verein", "Meister", upper_name, "Abstieg"], [
            [club_cell(t), texts["Title"][t], texts["Upper"][t], texts["Down"][t]] for t in forecast.index])
    st.caption(f"Das Modell spielt alle restlichen Spiele {f'{simulation.RUNS:,}'.replace(',', '.')}-mal durch, auf Basis von Elo-Rating und Heimvorteil. "
               + ("Aufgeführt sind Vereine ab 1 %. " if show_chart else "")
               + f"Die Abstiegszone beginnt bei Platz {relegation}. {league.relegation_note} "
               + ("Aufstieg über Play-offs oder Relegation ist nicht enthalten. " if league.promotion else "")
               + "Im Test mit 202 früheren Saisons aller Ligen wurden Vereine mit 70 bis 80 % Titelchance in 75 % der Fälle Meister. "
               "Verletzungen, Sperren und Transfers kennt das Modell nicht.")

    show_chart, show_table = section("Wo landet wer?", "places")
    if show_chart:
        places_grid(league, places, relegation)
    if show_table:
        cumulated = places.cumsum(axis=1)
        low, high = (cumulated >= 0.1).idxmax(axis=1), (cumulated >= 0.9).idxmax(axis=1)
        data_table(["Verein", "Jetzt", "Am Ende", "Platz"], [
            [club_cell(t), table.loc[t, "Pts"], f"{forecast.loc[t, 'Points']:.0f}",
             f"{low[t]}." if low[t] == high[t] else f"{low[t]}–{high[t]}"] for t in forecast.index])
    st.caption("Sortiert nach den erwarteten Punkten am Saisonende. "
               + ("Je kräftiger ein Feld, desto wahrscheinlicher dieser Endplatz; die Zahlen (auf breiten Bildschirmen) sind Prozent, unter 1 % bleibt das Feld leer. "
                  "Gepunktete Linie: Beginn der Abstiegszone. " if show_chart else "")
               + ("Jetzt und am Ende: Punkte. Platz: In mindestens acht von zehn Durchläufen landet der Verein in diesem Bereich." if show_table else ""))


def places_grid(league, places, relegation):
    """Heat map of the chances for every final position."""
    color = theme().visible(league.color)
    count = places.shape[1]
    highest = places.to_numpy().max()
    cells = '<div></div>' + "".join(f'<div class="head">{place}</div>' for place in places.columns)
    for team, row in places.iterrows():
        cells += f'<div class="name">{crest(team, 22)}<span>{escape(team_name(team))}</span></div>'
        for place, value, rounded in zip(places.columns, row, rounded_percentages(row)):
            # Square root, so that small chances remain visible next to near certainties
            strength = 100 * (value / highest) ** 0.5
            ink = charts.ink_on(color) if strength > 60 else "var(--text)"
            css = "cell zone" if place == relegation else "cell"
            fill = f"background:color-mix(in srgb,{color} {strength:.0f}%,var(--control));color:{ink}"
            cells += (f'<div class="{css}" title="{escape(team_name(team))}, Platz {place}: {chance(value, rounded)}" style="{fill}">'
                      f'<b>{f"{rounded:.0f}" if rounded else ""}</b></div>')
    st.html(f'<div class="places" style="grid-template-columns:minmax(26px,max-content) repeat({count},minmax(0,1fr))">{cells}</div>')


def league_records_tab(league, team_view, tables):
    show_chart, show_table = section("Ewige Tabelle", "alltime")
    total = standings.all_time_table(tables)
    if show_chart:
        top = total.head(MAX_BARS)
        bar_rows([(crest(t, 26), team_name(t), None, r["Pts"] / top["Pts"].max() * 100, theme().visible(clubs.get(t).primary),
                   f"{r['Pts']:.0f}") for t, r in top.iterrows()])
    if show_table:
        data_table(["Verein", "Platz 1", "Punkte", "Pkt./Spiel"], [
            [club_cell(r.Index, f"{r.Seasons} {'Saison' if r.Seasons == 1 else 'Saisons'}"), f"{r.Titles}×", r.Pts, number(r.PPG)] for r in total.itertuples()])
    champions = total[total["Titles"] > 0].sort_values("Titles", ascending=False)["Titles"]
    st.caption("Alle Punkte in dieser Liga seit 2005/06, nach der Drei-Punkte-Regel und mit Punktabzügen. "
               + (f"Gezeigt sind die ersten {MAX_BARS} von {len(total)} Vereinen, alle stehen in der Tabelle. " if show_chart and len(total) > MAX_BARS else "")
               + "Am häufigsten auf Platz 1: " + ", ".join(f"{team_name(t)} ({n})" for t, n in champions.head(3).items()) + ".")

    show_chart, show_table = section("Rekordspiele", "league_records")
    wins, goals = standings.biggest_matches(team_view)
    if show_chart:
        for column, label, group in zip(st.columns(2, gap="medium"), ("Höchste Siege", "Torreichste Spiele"), (wins, goals)):
            with column:
                column_title(label)
                match_cards([(r.Team, f"{team_name(r.Team)} {'gegen' if r.IsHome else 'bei'} {team_name(r.Opponent)}",
                              f"{r.Date:%d.%m.%Y}", f"{r.GoalsFor}:{r.GoalsAgainst}", "") for r in group.itertuples()])
    if show_table:
        data_table(["Spiel", "Datum", "Ergebnis"], [
            [club_cell(r.Team, f"{'gegen' if r.IsHome else 'bei'} {team_name(r.Opponent)}"), f"{r.Date:%d.%m.%Y}", f"{r.GoalsFor}:{r.GoalsAgainst}"]
            for group in (wins, goals) for r in group.itertuples()])
    st.caption("Die eigenen Tore des zuerst genannten Vereins stehen vorn. Bei gleichen Werten zählt das jüngere Spiel.")

    show_chart, show_table = section("Rekordserien", "league_streaks")
    runs = load_league_streaks(team_view, VERSION)
    if show_chart:
        rows = ""
        for r in runs.itertuples():
            rows += (f'<div class="streak"><div><div class="name">{escape(r.Label)}</div>'
                     f'<div class="note">{escape(team_name(r.Team))}, {r.From:%d.%m.%Y} bis {r.To:%d.%m.%Y}</div></div>'
                     f'<div class="progress"><div class="track"><div style="width:{r.Current / r.Record * 100:.1f}%;background:{WIN if r.Good else LOSS}"></div></div>'
                     f'<div class="note" style="margin-top:6px">{f"Aktuell: {escape(team_name(r.CurrentTeam))}, {r.Current}" if r.Current else "Aktuell keine Serie"}</div></div>'
                     f'<div class="value">{r.Record}</div></div>')
        st.html(f'<div style="padding:4px 20px;{CARD}">{rows}</div>')
    if show_table:
        data_table(["Serie", "Rekord", "Aktuell"], [
            [f"<div><span>{escape(r.Label)}<small>{escape(team_name(r.Team))}, {r.From:%d.%m.%y}–{r.To:%d.%m.%y}</small></span></div>", r.Record,
             f'{r.Current}<small>{escape(team_name(r.CurrentTeam)) if r.Current else ""}</small>'] for r in runs.itertuples()])
    st.caption("Spiele in Folge. " + ("Der Balken zeigt, wie nah die längste laufende Serie am Rekord ist. " if show_chart else "")
               + "Serien laufen über die Sommerpause weiter, aber nicht über Saisons in einer anderen Liga.")

    extremes = standings.record_seasons(tables)
    if extremes:
        show_chart, show_table = section("Rekordsaisons", "league_seasons")
        if show_chart:
            for side, column in enumerate(st.columns(2, gap="medium")):
                with column:
                    match_cards([(row["Team"], label, f"{team_name(row['Team'])}, {row['Season']}", value, unit)
                                 for label, row, value, unit in extremes[side::2]])
        if show_table:
            data_table(["Rekord", "Saison", "Wert"], [
                [f"<div>{crest(row['Team'], 28)}<span>{escape(label)}<small>{escape(team_name(row['Team']))}</small></span></div>",
                 row["Season"], value] for label, row, value, _ in extremes])
        st.caption("Nur vollständig gespielte Saisons seit 2005/06, Punktabzüge sind berücksichtigt. Bei gleichen Werten zählt die jüngste Saison.")

    wins, _ = dna.surprises(team_view)
    if not wins.empty:
        show_chart, show_table = section("Größte Sensationen", "league_surprises")
        if show_chart:
            match_cards([(r.Team, f"{team_name(r.Team)} {'gegen' if r.IsHome else 'bei'} {team_name(r.Opponent)}",
                          f"{r.Date:%d.%m.%Y}. Wahrscheinlichkeit: {number(r.Prob * 100, 1)} %", f"{r.GoalsFor}:{r.GoalsAgainst}", "")
                         for r in wins.itertuples()])
        if show_table:
            data_table(["Sieger", "Ergebnis", "Wahrsch."], [
                [club_cell(r.Team, f"{'gegen' if r.IsHome else 'bei'} {team_name(r.Opponent)}, {r.Date:%d.%m.%Y}"),
                 f"{r.GoalsFor}:{r.GoalsAgainst}", f"{number(r.Prob * 100, 1)} %"] for r in wins.itertuples()])
        st.caption("Siege, die nach den Wettquoten vor dem Spiel am unwahrscheinlichsten waren.")


def trends_tab(league, matches):
    """How the league has changed since the first season."""
    with st.container(width=320):
        name = st.selectbox("Kennzahl", list(standings.TRENDS), key="trend", filter_mode=None, bind="query-params", persist_state="session")
    values = standings.trend(matches, name).dropna()
    if len(values) < 2:
        st.info("Dafür gibt es in dieser Liga zu wenige Daten.")
        return
    _, is_share, note = standings.TRENDS[name]
    unit, digits = (" %", 1) if is_share else ("", 2)
    highest, lowest = values.idxmax(), values.idxmin()
    figure_cards([
        ("Aktuell", number(values.iloc[-1], digits) + unit, f"Saison {values.index[-1]}"),
        ("Durchschnitt", number(values.mean(), digits) + unit, f"{len(values)} Saisons"),
        ("Höchstwert", number(values[highest], digits) + unit, highest),
        ("Tiefstwert", number(values[lowest], digits) + unit, lowest),
    ])
    show_chart, show_table = section("Entwicklung", "trend")
    if show_chart:
        show(charts.trend_chart(values, theme().visible(league.color), unit, theme()), height=360)
    if show_table:
        data_table(["Saison", name], [[season, number(value, digits) + unit] for season, value in values[::-1].items()])
    notes = [f"{note}."]
    if show_chart:
        notes.append("Gepunktete Linie: Durchschnitt aller Saisons. Die Achse beginnt nicht bei null.")
    if values.index[0] != matches["Season"].min():
        notes.append(f"Daten gibt es erst ab {values.index[0]}.")
    notes.append("Die letzte Saison läuft eventuell noch.")
    st.caption(" ".join(notes))


def comparison_tab(league):
    """The league next to all others."""
    profiles = load_comparison(VERSION)
    if league.code not in profiles.index or len(profiles) < 2:
        st.info("Für den Vergleich fehlen Daten. Versuche es später noch einmal.")
        return
    color = theme().visible(league.color)
    last = data.current_season_start() - 1
    period = f"Abgeschlossene Saisons {data.season_label(last - COMPARED_SEASONS + 1)} bis {data.season_label(last)}"
    show_chart, show_table = section("Liga-DNA", "league_dna")
    rows, cells = "", []
    for name, note, unit, digits in standings.COMPARISON:
        values = profiles[name].dropna()
        if league.code not in values.index or values.min() == values.max():
            continue
        own = values[league.code]
        shares = (values - values.min()) / (values.max() - values.min()) * 100
        rank = int(values.rank(ascending=False, method="min")[league.code])
        text = number(own, digits) + unit
        dots = "".join(f'<i style="left:{share:.1f}%" title="{escape(LEAGUES[code].name)}: {number(values[code], digits)}{unit}"></i>'
                       for code, share in shares.drop(league.code).items())
        rows += (f'<div class="trait"><div><div class="name">{escape(name)}</div><div class="note">{escape(note)}</div></div>'
                 f'<div class="strip">{dots}<i class="club" style="left:{shares[league.code]:.1f}%;background:{color}"></i></div>'
                 f'<div class="value">{text}</div><div class="rank">Rang {rank} von {len(values)}</div></div>')
        cells.append([f"<div><span>{escape(name)}</span></div>", text, number(values.median(), digits) + unit, f"{rank}/{len(values)}"])
    if show_chart:
        st.html(f'<div style="padding:4px 20px;{CARD}">{rows}</div>')
    if show_table:
        data_table(["Merkmal", "Wert", "Mitte", "Rang"], cells)
    st.caption(f"{period}. Jeder Punkt ist eine der {len(profiles)} Ligen; je weiter rechts, desto höher der Wert. Rang 1 heißt höchster Wert.")

    show_chart, show_table = section("Rangliste der Ligen", "league_ranking")
    details = {name: (note, unit, digits) for name, note, unit, digits in standings.COMPARISON}
    with st.container(width=320):
        name = st.selectbox("Kennzahl", list(details), key="compare", filter_mode=None, bind="query-params", persist_state="session")
    note, unit, digits = details[name]
    values = profiles[name].dropna().sort_values(ascending=False)
    if show_chart:
        bar_rows([(f'<img src="{escape(theme().logo(LEAGUES[code]))}" alt="" style="width:28px;height:28px;object-fit:contain;flex:none">',
                   LEAGUES[code].name, None, value / values.max() * 100, color if code == league.code else "color-mix(in srgb,var(--text-faint) 45%,var(--card))",
                   number(value, digits) + unit) for code, value in values.items()])
    if show_table:
        data_table(["Liga", name], [[f"<div><span>{escape(LEAGUES[code].name)}<small>{LEAGUES[code].country}</small></span></div>",
                                     number(value, digits) + unit] for code, value in values.items()])
    missing = [other.name for code, other in LEAGUES.items() if code not in values.index]
    st.caption(f"{note}. {period}." + (f" Ohne Daten: {', '.join(missing)}." if missing else ""))


def league_home_advantage_tab(league, matches):
    names = {"H": "Heimsieg", "D": "Remis", "A": "Auswärtssieg"}
    counts = matches.groupby("Season")["FTR"].value_counts().unstack()[list(names)].rename(columns=names)
    shares = counts.astype(float).apply(rounded_percentages, axis=1, result_type="broadcast", digits=1)
    overall = matches["FTR"].value_counts(normalize=True)

    probability_bar([(name, overall[key], RESULT_COLORS[key]) for key, name in names.items()])
    st.caption(f"Alle Spiele seit 2005/06: {league.name}.")

    show_chart, show_table = section("Spielausgänge je Saison", "results")
    if show_chart:
        long = counts.reset_index().melt("Season", var_name="Result", value_name="Count")
        long["Share"] = shares.reset_index().melt("Season")["value"]
        long["Order"] = long["Result"].map(list(names.values()).index)
        show(charts.season_result_bars(long, {name: RESULT_COLORS[key] for key, name in names.items()}, theme()), height=380)
    if show_table:
        data_table(["Saison", *names.values()], [
            [season, *(f"{number(share, 1)} %" for share in row)] for season, row in shares[::-1].iterrows()])
    st.caption("2020/21 wurde fast komplett ohne Zuschauer gespielt. Die letzte Saison läuft eventuell noch.")


def club_item(team, note=""):
    # The name from the data is searchable too, e.g. "Milan" for AC Mailand
    return {"id": team, "name": team_name(team), "note": note, "image": crest_url(team), "search": team}


def club_options(teams, tables):
    """Picker content for clubs: the league's current clubs first, former ones below."""
    latest = tables["Season"].max()
    position = tables[tables["Season"] == latest].set_index("Team")["Pos"]
    last_season = tables.groupby("Team")["Season"].max()
    seasons = tables.groupby("Team").size()
    by_name = sorted(teams, key=team_name)
    current = [team for team in by_name if team in position.index]
    former = [team for team in by_name if team not in position.index]

    def groups(order):
        return [{"title": f"Saison {latest}", "ids": sorted(current, key=order)},
                {"title": "Früher in dieser Liga", "ids": sorted(former, key=order)}]

    return {
        "kind": "clubs", "placeholder": "Verein suchen",
        "items": [club_item(team, f"Platz {position[team]}" if team in position.index else f"zuletzt {last_season[team]}")
                  for team in teams],
        "sorts": [
            {"key": "position", "label": "Tabelle", "groups": groups(lambda t: position.get(t, 0))},
            {"key": "name", "label": "A–Z", "groups": [{"title": "", "ids": by_name}]},
            {"key": "seasons", "label": "Meiste Saisons", "groups": [
                {"title": "Saisons in dieser Liga seit 2005/06", "ids": sorted(by_name, key=lambda t: -seasons[t])}]},
        ],
    }


def league_item(league):
    tier = [code for code, other in LEAGUES.items() if other.country == league.country].index(league.code) + 1
    return {"id": league.code, "name": league.name, "note": f"{league.country}, {tier}. Liga", "image": theme().logo(league), "search": league.country}


def league_options():
    countries = dict.fromkeys(league.country for league in LEAGUES.values())
    return {
        "kind": "leagues", "placeholder": "Wettbewerb oder Land suchen",
        "items": [league_item(league) for league in LEAGUES.values()],
        "sorts": [
            {"key": "country", "label": "Nach Land", "groups": [
                {"title": country, "ids": [code for code, league in LEAGUES.items() if league.country == country]}
                for country in countries]},
            {"key": "name", "label": "A–Z", "groups": [
                {"title": "", "ids": sorted(LEAGUES, key=lambda code: LEAGUES[code].name)}]},
        ],
    }


def season_item(season, winner):
    """`winner` is the first row of the season's table: the final winner or the current leader."""
    name = team_name(winner["Team"])
    return {"id": season, "name": season, "note": f"1. Platz: {name}" if winner["Finished"] else f"Aktuell vorn: {name}",
            "image": crest_url(winner["Team"]), "search": f"{name} {winner['Team']}"}


def season_options(seasons, winners):
    return {
        "kind": "seasons", "placeholder": "Saison oder Verein suchen",
        "items": [season_item(season, winners.loc[season]) for season in seasons],
        "sorts": [{"key": "newest", "label": "Neueste zuerst", "groups": [{"title": "", "ids": seasons[::-1]}]},
                  {"key": "oldest", "label": "Älteste zuerst", "groups": [{"title": "", "ids": seasons}]}],
    }


def preselected_club(code, teams, tables):
    """The club to show first: the one last viewed if it has played in this league, otherwise the
    last one viewed in this league, the default club or the current leader."""
    last_viewed = st.session_state.setdefault("clubs", {})
    leader = tables.loc[(tables["Season"] == tables["Season"].max()) & (tables["Pos"] == 1), "Team"].iloc[0]
    candidates = [st.session_state.get("club"), last_viewed.get(code), config.TEAM, leader]
    return next(team for team in candidates if team in teams)


def restore_from_url():
    """Take over league, club and opponent from a shared link. All other settings are bound to the URL by Streamlit."""
    if "league" in st.session_state:
        return
    code = st.query_params.get("league")
    if code in LEAGUES:
        st.session_state.update(league=code, club=st.query_params.get("club"),
                                against=st.query_params.get("against"), duel=st.query_params.get("duel"))


def share(**params):
    """Keep the URL in line with the choices made in picker dialogs."""
    for key, value in {"league": st.session_state["league"], **params}.items():
        if value:
            st.query_params[key] = value
        else:
            st.query_params.pop(key, None)


def main():
    st.set_page_config(page_title="anstoss", page_icon="⚽", layout="wide")
    st.html(f"<style>{theme().css_variables()}</style>{PAGE_STYLE}")
    with st.container(key="theme_watcher"):
        theme_watcher(key="theme", on_changed_change=lambda: None)
    restore_from_url()
    with st.sidebar:
        st.title("anstoss")
        code = st.session_state.setdefault("league", config.LEAGUE)
        league = LEAGUES[code]
        picker.field("Wettbewerb", "league", league_item(league), "Wettbewerb wählen", league_options,
                     lambda picked: st.session_state.update(league=picked))
    try:
        matches, team_view, tables = load_data(code, VERSION)
    except FileNotFoundError:
        st.error("Keine Daten vorhanden und der Download ist fehlgeschlagen. Prüfe die Internetverbindung und lade neu.")
        st.stop()

    seasons = sorted(matches["Season"].unique())
    teams = sorted(data.list_teams(matches), key=team_name)
    with st.sidebar:
        view = st.segmented_control("Ansicht", ["Verein", "Liga"], default="Verein", required=True, width="stretch",
                                    key="view", bind="query-params")
        if view == "Verein":
            team = preselected_club(code, teams, tables)
            picker.field("Verein", "club", club_item(team), "Verein wählen", lambda: club_options(teams, tables),
                         lambda picked: st.session_state.update(club=picked))
            st.session_state["club"] = st.session_state["clubs"][code] = team
        if st.button("Daten aktualisieren", width="stretch"):
            load_data.clear(code, VERSION)
            st.rerun()
        st.caption(f"Letztes Spiel in den Daten: {matches['Date'].max():%d.%m.%Y}  \nQuelle: football-data.co.uk")

    if view == "Liga":
        page_header(league.name, league_logo(league), league.color)
        pages = {
            "Tabelle": lambda: standings_tab(league, matches, team_view, tables, seasons),
            "Prognose": lambda: season_forecast_tab(league, matches, tables),
            "Rekorde": lambda: league_records_tab(league, team_view, tables),
            "Heimvorteil": lambda: league_home_advantage_tab(league, matches),
            "Entwicklung": lambda: trends_tab(league, matches),
            "Ligavergleich": lambda: comparison_tab(league),
        }
        # Only the open tab is computed; the comparison alone needs the data of all leagues
        for tab, page in zip(st.tabs(list(pages), key="page", bind="query-params"), pages.values()):
            if tab.open:
                with tab:
                    page()
        share(club=None, against=None, duel=None)
        return

    page_header(team_name(team), crest(team, 80), clubs.get(team).primary)
    overview, venues, versus, course, traits, record, forecast, custom = st.tabs(
        ["Übersicht", "Heim & auswärts", "Gegner", "Spielverlauf", "DNA", "Rekorde", "Prognose", "Baukasten"], key="tab", bind="query-params")
    with overview:
        overview_tab(league, matches, team_view, tables, team)
    with venues:
        venue_tab(team_view, team, seasons)
    with versus:
        opponents_tab(team_view, tables, team)
    with course:
        course_tab(team_view, team)
    with traits:
        dna_tab(league, team_view, tables, team, seasons)
    with record:
        records_tab(team_view, team)
    with forecast:
        forecast_tab(league, matches, team_view, tables, team)
    with custom:
        builder_tab(league, team_view, tables, team, seasons)
    share(club=team, against=st.session_state.get("against"), duel=st.session_state.get("duel"))


main()
