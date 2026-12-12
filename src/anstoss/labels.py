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
