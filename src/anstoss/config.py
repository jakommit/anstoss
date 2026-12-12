"""Central settings – this is where you choose the club in focus.

Every analysis works for any club. Spell the team name exactly as it appears
in the football-data files (list them with data.list_teams(matches)),
e.g. "Mainz", "Bayern Munich", "Ein Frankfurt", "M'gladbach", "Dortmund".
"""

# Club in focus
TEAM = "Mainz"                    # name as it appears in the data
TEAM_DISPLAY = "1. FSV Mainz 05"  # name used in charts and output

# Data scope
LEAGUE = "D1"         # see leagues.py for all codes, e.g. D2 = 2. Bundesliga, E0 = Premier League
FIRST_SEASON = 2005   # first season (start year) to load
