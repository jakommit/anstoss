"""Download und Laden der Bundesliga-Daten von football-data.co.uk.

Pro Saison gibt es eine CSV-Datei, z. B.
https://www.football-data.co.uk/mmz4281/2425/D1.csv  (1. Bundesliga, Saison 2024/25)
https://www.football-data.co.uk/mmz4281/2425/D2.csv  (2. Bundesliga)

Wichtige Spalten im Original:
    Date, HomeTeam, AwayTeam   Datum und Mannschaften
    FTHG, FTAG, FTR            Tore Heim/Auswärts, Ergebnis (H/D/A)
    HTHG, HTAG                 Halbzeitstand
    HS, AS, HST, AST           Schüsse / Schüsse aufs Tor
    HC, AC, HY, AY, HR, AR     Ecken, Gelbe, Rote Karten
    B365H, B365D, B365A        Quoten von Bet365 (Heim/Remis/Auswärts)
"""

from __future__ import annotations

import datetime as dt
import urllib.error
import urllib.request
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


def season_code(start_year: int) -> str:
    """2024 -> '2425'"""
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


def season_label(start_year: int) -> str:
    """2024 -> '2024/25'"""
    return f"{start_year}/{(start_year + 1) % 100:02d}"


def current_season_start(today: dt.date | None = None) -> int:
    """Startjahr der laufenden Saison (neue Saison ab Juli)."""
    today = today or dt.date.today()
    return today.year if today.month >= 7 else today.year - 1


def download_seasons(
    league: str = config.LEAGUE,
    first: int = config.FIRST_SEASON,
    last: int | None = None,
    force: bool = False,
) -> list[Path]:
    """Lädt die CSVs einer Liga (D1/D2) nach data/raw/.

    Bereits vorhandene Dateien werden übersprungen, außer der laufenden Saison
    (die ändert sich jede Woche) oder wenn force=True.
    """
    last = last if last is not None else current_season_start()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for year in range(first, last + 1):
        code = season_code(year)
        target = RAW_DIR / f"{league}_{code}.csv"
        is_current = year == current_season_start()
        if target.exists() and not force and not is_current:
            paths.append(target)
            continue
        url = BASE_URL.format(code=code, league=league)
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                target.write_bytes(response.read())
            print(f"✓ {league} {season_label(year)} geladen")
            paths.append(target)
        except urllib.error.URLError as err:
            print(f"✗ {league} {season_label(year)} nicht verfügbar ({err})")
    return paths


def _read_csv(path: Path) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, encoding=encoding, on_bad_lines="skip")
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Konnte {path} nicht lesen")


def load_matches(league: str = config.LEAGUE, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Alle heruntergeladenen Saisons einer Liga zu einem DataFrame zusammenführen.

    Ergebnis: eine Zeile pro Spiel, sortiert nach Datum, mit Spalte 'Season'
    (z. B. '2024/25') und 'SeasonStart' (z. B. 2024).
    """
    frames = []
    for path in sorted(raw_dir.glob(f"{league}_*.csv")):
        code = path.stem.split("_")[1]
        start = 2000 + int(code[:2]) if int(code[:2]) < 90 else 1900 + int(code[:2])
        df = _read_csv(path)
        df = df[[c for c in KEEP_COLUMNS if c in df.columns]].copy()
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
    """Alle Teamnamen (optional nur einer Saison) – so wie sie in config.TEAM stehen müssen."""
    if season_start is not None:
        matches = matches[matches["SeasonStart"] == season_start]
    return sorted(set(matches["HomeTeam"]) | set(matches["AwayTeam"]))
