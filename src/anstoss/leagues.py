"""Supported leagues: names, logos, relegation places, tie-breakers and official final tables."""

from __future__ import annotations

import functools
import json
from dataclasses import dataclass, field
from pathlib import Path

WIKIMEDIA = "https://upload.wikimedia.org/wikipedia/"
ESPN = "https://a.espncdn.com/i/leaguelogos/soccer/500/"
# Marks an all-black logo that the app inverts to white; see the CSS rules for [src$="#invert"]
INVERT = "#invert"
TABLES_FILE = Path(__file__).parent / "reference" / "tables.json"


@dataclass(frozen=True)
class League:
    """`code` is the file name at football-data.co.uk.

    `relegation` maps a start year to the first place of the relegation zone,
    including play-off places; a value holds until the next listed year.
    """

    code: str
    name: str
    country: str
    color: str
    logo: str
    relegation: dict[int, int]
    relegation_note: str = ""
    promotion: int = 0  # places with direct promotion, without play-offs; 0 in a first division
    head_to_head: bool = False  # tie-breaker before goal difference
    deductions: dict[tuple[int, str], int] = field(default_factory=dict)  # points, for the running season
    season_notes: dict[int, str] = field(default_factory=dict)  # shown below the table of that season
    logo_dark: str | None = None  # variant for dark mode, only where the normal logo is too dark

    def __str__(self) -> str:
        return f"{self.country} · {self.name}"

    def relegation_from(self, season_start: int) -> int:
        return self.relegation[max(year for year in self.relegation if year <= season_start)]


LEAGUES = {league.code: league for league in [
    League("D1", "Bundesliga", "Deutschland", "#d10214", WIKIMEDIA + "en/d/df/Bundesliga_logo_%282017%29.svg",
           {2005: 16}, "Platz 16 spielt seit 2008/09 Relegation."),
    League("D2", "2. Bundesliga", "Deutschland", "#d10214", WIKIMEDIA + "en/7/7b/2._Bundesliga_logo.svg",
           {2005: 15, 2008: 16}, "Platz 16 spielt seit 2008/09 Relegation.", promotion=2),
    League("E0", "Premier League", "England", "#3d195b", ESPN + "23.png", {2005: 18},
           logo_dark=ESPN.replace("/500/", "/500-dark/") + "23.png"),
    League("E1", "Championship", "England", "#b08d3c", WIKIMEDIA + "en/0/0f/EFL_Championship_Logo.svg",
           {2005: 22}, deductions={(2026, "Southampton"): 4}, promotion=2),
    League("E2", "League One", "England", "#8c8f94", WIKIMEDIA + "en/5/53/EFL_League_One_Logo.svg", {2005: 21}, promotion=2),
    League("E3", "League Two", "England", "#b8122f", WIKIMEDIA + "en/9/93/EFL_League_Two_Logo.svg",
           {2005: 23, 2019: 24, 2020: 23}, promotion=3),
    League("SP1", "La Liga", "Spanien", "#ff4b44", ESPN + "15.png", {2005: 18}, head_to_head=True),
    League("SP2", "Segunda División", "Spanien", "#00c8c8",
           WIKIMEDIA + "commons/d/d9/LaLiga_Hypermotion_2023_Vertical_Logo.svg", {2005: 19}, head_to_head=True, promotion=2),
    League("I1", "Serie A", "Italien", "#0b56d0", WIKIMEDIA + "en/a/ab/Serie_A_ENILIVE_logo.svg",
           {2005: 18}, head_to_head=True,
           season_notes={2005: "Juventus Turin wurde nachträglich auf den letzten Platz gesetzt."}),
    League("I2", "Serie B", "Italien", "#0b8f4d", WIKIMEDIA + "en/9/90/Serie_BKT_logo.svg",
           {2005: 18, 2018: 15, 2019: 16}, "Die ersten beiden Plätze der Zone können in die Play-outs führen.",
           head_to_head=True, deductions={(2026, "Juve Stabia"): 4}, promotion=2),
    League("F1", "Ligue 1", "Frankreich", "#1f1f1f", WIKIMEDIA + "commons/7/7b/Logo_Ligue_1_McDonald%27s_2024.svg",
           {2005: 18, 2019: 19, 2020: 18, 2022: 17, 2023: 16},
           "Der erste Platz der Zone spielt seit 2016/17 in der Regel Relegation.",
           logo_dark=WIKIMEDIA + "fr/d/d9/Logo_Ligue_1_2024.svg" + INVERT),
    League("F2", "Ligue 2", "Frankreich", "#1f1f1f", WIKIMEDIA + "commons/3/38/Logo_Ligue_2_BKT_2024.svg",
           {2005: 18, 2019: 19, 2020: 18, 2022: 17, 2024: 16},
           "Der erste Platz der Zone spielt seit 2016/17 in der Regel Relegation.",
           logo_dark=WIKIMEDIA + "fr/a/a4/Logo_Ligue_2_2024.png" + INVERT, promotion=2),
    League("P1", "Liga Portugal", "Portugal", "#12284c", WIKIMEDIA + "commons/d/d5/Liga_Portugal_Betclic_logo.svg",
           {2005: 15, 2014: 17, 2018: 16, 2019: 17, 2020: 16}, "Platz 16 spielt seit 2020/21 Relegation.",
           head_to_head=True),
]}


@functools.cache
def _tables() -> dict:
    return json.loads(TABLES_FILE.read_text(encoding="utf-8")) if TABLES_FILE.exists() else {}


def official_table(code: str, season_start: int) -> list[list] | None:
    """Official final table as rows of (team, W, D, L, GF, GA, points), best team first.

    Only available where it differs from the table computed from the match
    results: points deductions, awarded matches, special tie-breakers. The file
    is written by scripts/build_tables.py.
    """
    return _tables().get(code, {}).get(str(season_start))
