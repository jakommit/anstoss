"""Download and load league data from football-data.co.uk.

There is one CSV file per season, e.g.
https://www.football-data.co.uk/mmz4281/2425/D1.csv  (Bundesliga, season 2024/25)
https://www.football-data.co.uk/mmz4281/2425/E0.csv  (Premier League)

The codes of all supported leagues are listed in leagues.py.

Key columns in the source files:
    Date, HomeTeam, AwayTeam   date and teams
    FTHG, FTAG, FTR            full-time goals home/away, result (H/D/A)
    HTHG, HTAG                 half-time score
    HS, AS, HST, AST           shots / shots on target
    HC, AC, HY, AY, HR, AR     corners, yellow cards, red cards
    B365H, B365D, B365A        Bet365 odds (home/draw/away)
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from . import config

BASE_URL = "https://www.football-data.co.uk/mmz4281/{code}/{league}.csv"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

KEEP_COLUMNS = [
    "Date", "HomeTeam", "AwayTeam",
    "FTHG", "FTAG", "FTR", "HTHG", "HTAG",
    "HS", "AS", "HST", "AST", "HC", "AC", "HY", "AY", "HR", "AR",
    "B365H", "B365D", "B365A",
]


# Clubs that the source spells differently from season to season
TEAM_ALIASES = {
    "Leonesa": "Cultural Leonesa",
    "Est Amadora": "Estrela",
}


def season_code(start_year: int) -> str:
    """2024 -> '2425'"""
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


def season_label(start_year: int) -> str:
    """2024 -> '2024/25'"""
    return f"{start_year}/{(start_year + 1) % 100:02d}"


def current_season_start(today: dt.date | None = None) -> int:
    """Start year of the current season (a new season starts in July)."""
    today = today or dt.date.today()
    return today.year if today.month >= 7 else today.year - 1


def download_seasons(
    league: str = config.LEAGUE,
    first: int = config.FIRST_SEASON,
    last: int | None = None,
    force: bool = False,
) -> list[Path]:
    """Download a league's CSVs into data/raw/.

    Existing files are skipped, except for the current season (which changes
    every week) or when force=True.
    """
    last = last if last is not None else current_season_start()
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    def download(year: int) -> Path | None:
        code = season_code(year)
        target = RAW_DIR / f"{league}_{code}.csv"
        if target.exists() and not force and year != current_season_start():
            return target
        url = BASE_URL.format(code=code, league=league)
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                target.write_bytes(response.read())
        except (urllib.error.URLError, TimeoutError) as err:
            print(f"✗ {league} {season_label(year)} nicht verfügbar ({err})")
            return None
        print(f"✓ {league} {season_label(year)} geladen")
        return target

    with ThreadPoolExecutor(max_workers=6) as pool:
        return [path for path in pool.map(download, range(first, last + 1)) if path]


def _read_csv(path: Path) -> pd.DataFrame:
    """Read one source file.

    Some rows of 2007/08 have more fields than the header. pandas would drop
    them, which silently loses matches, so the csv module does the parsing.
    """
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    rows = [{column: row.get(column) for column in KEEP_COLUMNS if column in row}
            for row in csv.DictReader(io.StringIO(text))]
    df = pd.DataFrame(rows).replace("", pd.NA)
    for column in df.columns.difference(["Date", "HomeTeam", "AwayTeam", "FTR"]):
        df[column] = pd.to_numeric(df[column], errors="coerce")
    for column in ["HomeTeam", "AwayTeam"]:
        df[column] = df[column].str.strip().replace(TEAM_ALIASES)
    return df


def load_matches(league: str = config.LEAGUE, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Combine all downloaded seasons of a league into one DataFrame.

    Result: one row per match, sorted by date, with columns 'Season'
    (e.g. '2024/25') and 'SeasonStart' (e.g. 2024).
    """
    frames = []
    for path in sorted(raw_dir.glob(f"{league}_*.csv")):
        code = path.stem.split("_")[1]
        start = 2000 + int(code[:2]) if int(code[:2]) < 90 else 1900 + int(code[:2])
        df = _read_csv(path)
        df["League"] = league
        df["SeasonStart"] = start
        df["Season"] = season_label(start)
        frames.append(df)
    if not frames:
        raise FileNotFoundError(
            f"Keine {league}-Daten in {raw_dir}. Zuerst download_seasons() ausführen."
        )

    matches = pd.concat(frames, ignore_index=True)
    matches = matches.dropna(subset=["HomeTeam", "AwayTeam", "FTR"])
    matches["Date"] = pd.to_datetime(matches["Date"], dayfirst=True, format="mixed")
    for col in ["FTHG", "FTAG"]:
        matches[col] = matches[col].astype(int)
    matches = matches.sort_values(["Date", "HomeTeam"]).reset_index(drop=True)
    matches["MatchId"] = matches.index
    return matches


def list_teams(matches: pd.DataFrame, season_start: int | None = None) -> list[str]:
    """All team names (optionally for one season only), spelled as config.TEAM expects them."""
    if season_start is not None:
        matches = matches[matches["SeasonStart"] == season_start]
    return sorted(set(matches["HomeTeam"]) | set(matches["AwayTeam"]))
