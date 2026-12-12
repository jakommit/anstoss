"""User-facing display labels (currently German).

Code uses English column names throughout. Tables are relabelled only when
they are shown, so switching the UI language later means editing this file.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

COLUMNS = {
    # league table / team positions
    "Pos": "Platz",
    "Played": "Spiele",
    "W": "S",
    "D": "U",
    "L": "N",
    "GF": "Tore",
    "GA": "Gegentore",
    "GD": "Diff",
    "Pts": "Punkte",
    "Season": "Saison",
    "Opponent": "Gegner",
    # head-to-head records
    "Wins": "Siege",
    "Draws": "Remis",
    "Losses": "Niederlagen",
    # finishing
    "Goals": "Tore",
    "ShotsOnTarget": "Schüsse aufs Tor",
    "ConversionPct": "Quote (%)",
    # data quality
    "Matches": "Spiele",
    "MissingPct": "% fehlend",
}


def localize(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of `df` with display labels for known columns.

    Only for tables that are shown as-is: short keys such as "D" would clash
    with result codes (H/D/A) in other tables.
    """
    out = df.rename(columns=COLUMNS)
    out.index.name = COLUMNS.get(out.index.name, out.index.name)
    return out


def localize_series(s: pd.Series) -> pd.Series:
    """Same as localize(), for a named Series."""
    out = s.rename(COLUMNS.get(s.name, s.name))
    out.index.name = COLUMNS.get(out.index.name, out.index.name)
    return out


# Full club names for every team, so that the naming style is the same everywhere
TEAM_NAMES = {
    "Aachen": "Alemannia Aachen",
    "Augsburg": "FC Augsburg",
    "Bayern Munich": "FC Bayern München",
    "Bielefeld": "Arminia Bielefeld",
    "Bochum": "VfL Bochum",
    "Braunschweig": "Eintracht Braunschweig",
    "Cottbus": "Energie Cottbus",
    "Darmstadt": "SV Darmstadt 98",
    "Dortmund": "Borussia Dortmund",
    "Duisburg": "MSV Duisburg",
    "Ein Frankfurt": "Eintracht Frankfurt",
    "Elversberg": "SV Elversberg",
    "FC Koln": "1. FC Köln",
    "Fortuna Dusseldorf": "Fortuna Düsseldorf",
    "Freiburg": "SC Freiburg",
    "Greuther Furth": "SpVgg Greuther Fürth",
    "Hamburg": "Hamburger SV",
    "Hannover": "Hannover 96",
    "Hansa Rostock": "Hansa Rostock",
    "Heidenheim": "1. FC Heidenheim",
    "Hertha": "Hertha BSC",
    "Hoffenheim": "TSG Hoffenheim",
    "Holstein Kiel": "Holstein Kiel",
    "Ingolstadt": "FC Ingolstadt 04",
    "Kaiserslautern": "1. FC Kaiserslautern",
    "Karlsruhe": "Karlsruher SC",
    "Leverkusen": "Bayer 04 Leverkusen",
    "M'gladbach": "Borussia Mönchengladbach",
    "Mainz": "1. FSV Mainz 05",
    "Nurnberg": "1. FC Nürnberg",
    "Paderborn": "SC Paderborn 07",
    "RB Leipzig": "RB Leipzig",
    "Schalke 04": "FC Schalke 04",
    "St Pauli": "FC St. Pauli",
    "Stuttgart": "VfB Stuttgart",
    "Union Berlin": "1. FC Union Berlin",
    "Werder Bremen": "SV Werder Bremen",
    "Wolfsburg": "VfL Wolfsburg",
}


def team_name(team: str) -> str:
    """Display name of a team; unknown teams keep the spelling from the data."""
    return TEAM_NAMES.get(team, team)


def rounded_percentages(shares: Iterable[float], digits: int = 0) -> list[float]:
    """Shares of one whole as percentages that add up to exactly 100 after rounding.

    Largest remainder method: round everything down, then hand the missing
    units to the values that lost the most. No value moves by a full unit.
    """
    shares = list(shares)
    total = sum(shares)
    if not total:
        return [0.0] * len(shares)
    units = [share / total * 100 * 10**digits for share in shares]
    rounded = [int(unit) for unit in units]
    missing = 100 * 10**digits - sum(rounded)
    by_remainder = sorted(range(len(units)), key=lambda i: units[i] - rounded[i], reverse=True)
    for i in by_remainder[:missing]:
        rounded[i] += 1
    return [value / 10**digits for value in rounded]
