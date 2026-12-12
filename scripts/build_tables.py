"""Write src/anstoss/reference/tables.json: official final tables that differ from the computed ones.

Match results alone do not reproduce every table: associations deduct points, award
matches afterwards, and some seasons were cut short. This script compares each computed
table with the official one from ESPN's public API and stores the official version
wherever the two differ. Deductions that ESPN lacks are listed in DEDUCTIONS and come
from the season articles on Wikipedia.

Run once after a season has ended: uv run python scripts/build_tables.py
"""

import json
import sys
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from anstoss import data, features, leagues

URL = "https://site.api.espn.com/apis/v2/sports/soccer/{league}/standings?season={year}"
ESPN_CODES = {"D1": "ger.1", "D2": "ger.2", "E0": "eng.1", "E1": "eng.2", "E2": "eng.3", "E3": "eng.4", "SP1": "esp.1",
              "SP2": "esp.2", "I1": "ita.1", "I2": "ita.2", "F1": "fra.1", "F2": "fra.2", "P1": "por.1"}
# Total deduction per team where ESPN shows none or only a part of it
DEDUCTIONS = {
    ("D2", 2007): {"Koblenz": 6},
    ("E1", 2008): {"Crystal Palace": 1},
    ("E1", 2022): {"Wigan": 6, "Reading": 6},
    ("E2", 2015): {"Bury": 3},
    ("E3", 2019): {"Macclesfield": 17},
    ("F2", 2007): {"Bastia": 2},
    ("F2", 2012): {"Sedan": 3, "Ajaccio GFCO": 3},
    ("I2", 2010): {"Ascoli": 6},
    ("I2", 2013): {"Reggina": 3, "Siena": 8, "Bari": 4},
    ("P1", 2007): {"Belenenses": 3},
}
# Seasons in which ESPN's records contradict both the match results and Wikipedia
UNRELIABLE = {("F2", 2014)}
# Matches that were awarded differently afterwards, which ESPN's incomplete table does not show
RECORDS = {("F2", 2008): {"Reims": [7, 15, 16, 40, 51], "Brest": [13, 6, 19, 45, 50]}}
RECORD = ["W", "D", "L", "GF", "GA"]


def fetch(code, year):
    """Official table as {team id: {W, D, L, GF, GA, Pts, Rank}}; empty if ESPN has none."""
    request = urllib.request.Request(URL.format(league=ESPN_CODES[code], year=year), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        children = json.load(response).get("children")
    if not children:
        return {}
    names = {"wins": "W", "ties": "D", "losses": "L", "pointsFor": "GF", "pointsAgainst": "GA", "points": "Pts", "rank": "Rank"}
    return {entry["team"]["id"]: {names[s["name"]]: int(s["value"]) for s in entry["stats"] if s["name"] in names}
            for entry in children[0]["standings"]["entries"]}


def match_teams(computed, official):
    """Map our team names to ESPN ids: teams share an id if their season records agree most often."""
    votes = defaultdict(Counter)
    for key, table in computed.items():
        by_record = defaultdict(list)
        for team_id, row in official[key].items():
            by_record[tuple(row[c] for c in RECORD)].append(team_id)
        for team, row in table.iterrows():
            candidates = by_record[tuple(row[c] for c in RECORD)]
            if len(candidates) == 1:
                votes[team][candidates[0]] += 1
    return votes


def final_table(key, table, official, votes):
    """Official version of a computed table, or None if there is nothing to correct."""
    rows = {}
    for team in table.index:
        team_id = next((i for i, _ in votes[team].most_common() if i in official), None)
        if team_id:
            rows[team] = official[team_id]
    games = {team: row["W"] + row["D"] + row["L"] for team, row in rows.items()}
    # A full season counts even if one of our matches is missing, e.g. because it was abandoned and awarded later
    full = 2 * (len(table) - 1)
    complete = (key not in UNRELIABLE and len(rows) == len(table)
                and all(games[t] in (table.loc[t, "Played"], full) for t in table.index))
    ranks_valid = len({row["Rank"] for row in rows.values()}) == len(table)

    result = []
    for team, own in table.iterrows():
        source = rows[team] if complete else own
        record = RECORDS.get(key, {}).get(team) or [int(source[c]) for c in RECORD]
        points = 3 * record[0] + record[1]
        if team in DEDUCTIONS.get(key, {}):
            points -= DEDUCTIONS[key][team]
        elif team in rows:
            # ESPN includes deductions in the points, so they show as a gap to its own record
            points -= 3 * rows[team]["W"] + rows[team]["D"] - rows[team]["Pts"]
        rank = rows[team]["Rank"] if ranks_valid else own["Pos"]
        result.append((rank, [team, *record, points]))
    if key in DEDUCTIONS or not complete:
        # ESPN's order is unreliable here; points per match also covers seasons that were cut short
        result.sort(key=lambda r: (-r[1][6] / sum(r[1][1:4]), r[0]))
    else:
        result.sort(key=lambda r: r[0])
    final = [row for _, row in result]
    own = [[team, *(int(row[c]) for c in [*RECORD, "Pts"])] for team, row in table.iterrows()]
    return None if final == own else final


def main():
    computed = {}
    for code in leagues.LEAGUES:
        data.download_seasons(code)
        team_view = features.to_team_view(data.load_matches(code))
        rules = leagues.League(code, "", "", "", "", {}, head_to_head=leagues.LEAGUES[code].head_to_head)
        leagues._tables.cache_clear()
        for season in sorted(team_view["Season"].unique()):
            year = int(season[:4])
            if features.is_finished(team_view, season):
                computed[code, year] = features.league_table(team_view, season, rules)
    with ThreadPoolExecutor(8) as pool:
        official = dict(zip(computed, pool.map(lambda key: fetch(*key), computed)))
    votes = match_teams(computed, official)

    tables = defaultdict(dict)
    for (code, year), table in computed.items():
        final = final_table((code, year), table, official[code, year], votes)
        if final:
            tables[code][str(year)] = final
    body = ",\n".join(
        f' "{code}": {{\n' + ",\n".join(
            f'  "{year}": [\n' + ",\n".join("   " + json.dumps(row, ensure_ascii=False) for row in rows) + "\n  ]"
            for year, rows in seasons.items()) + "\n }" for code, seasons in tables.items())
    leagues.TABLES_FILE.write_text("{\n" + body + "\n}\n", encoding="utf-8")
    print(f"{sum(map(len, tables.values()))} of {len(computed)} tables corrected")


if __name__ == "__main__":
    # Compare against tables computed from the results only, not against an earlier version of the file
    leagues.TABLES_FILE.unlink(missing_ok=True)
    main()
