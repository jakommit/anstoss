"""Names, crests and chart colours per club, keyed by the team name used in the data.

Everything is kept in reference/clubs.csv. Crests are loaded by the browser from
OpenLigaDB's sources, ESPN and Wikimedia; the images themselves are not part of
this repo. Colours are the club colours, adjusted where needed: white is replaced
by a partner colour, and bright tones are darkened to stay visible on a white page.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import NamedTuple

CLUBS_FILE = Path(__file__).parent / "reference" / "clubs.csv"


class Club(NamedTuple):
    name: str
    primary: str
    secondary: str
    crest: str | None
    crest_dark: str | None = None  # variant for dark mode, only where the normal crest is too dark
    name_en: str | None = None  # English name, only where it differs from the German one


def _load() -> dict[str, Club]:
    with CLUBS_FILE.open(encoding="utf-8", newline="") as file:
        return {row["team"]: Club(row["name"], row["primary"], row["secondary"], row["crest"] or None,
                                  row["crest_dark"] or None, row["name_en"] or None)
                for row in csv.DictReader(file)}


CLUBS = _load()


def get(team: str) -> Club:
    """Name, colours and crest of a team; unknown teams get neutral colours and no crest."""
    return CLUBS.get(team, Club(team, "#257de0", "#191919", None))
