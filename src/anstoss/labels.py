"""User-facing display labels (currently German).

Code uses English column names throughout. Tables are relabelled only when
they are shown, so switching the UI language later means editing this file.
"""

from __future__ import annotations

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


# Only names that differ from the spelling in the data
TEAM_NAMES = {
    "Aachen": "Alemannia Aachen",
    "Bayern Munich": "Bayern München",
    "Bielefeld": "Arminia Bielefeld",
    "Braunschweig": "Eintracht Braunschweig",
    "Cottbus": "Energie Cottbus",
    "Ein Frankfurt": "Eintracht Frankfurt",
    "FC Koln": "1. FC Köln",
    "Fortuna Dusseldorf": "Fortuna Düsseldorf",
    "Greuther Furth": "Greuther Fürth",
    "Hamburg": "Hamburger SV",
    "Hannover": "Hannover 96",
    "Hertha": "Hertha BSC",
    "M'gladbach": "Borussia Mönchengladbach",
    "Mainz": "Mainz 05",
    "Nurnberg": "1. FC Nürnberg",
    "St Pauli": "FC St. Pauli",
}


def team_name(team: str) -> str:
    """Display name of a team; unknown teams keep the spelling from the data."""
    return TEAM_NAMES.get(team, team)
