"""User-facing display labels: German table headers for the notebooks and team names.

Code uses English column names throughout; tables are relabelled only when they are shown.
The texts of the dashboard are translated in i18n.py.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from . import clubs, i18n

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


def team_name(team: str) -> str:
    """Display name of a team in the current language; unknown teams keep the spelling from the data."""
    club = clubs.get(team)
    return club.name_en or club.name if i18n.language() != i18n.SOURCE else club.name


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
