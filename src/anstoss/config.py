"""Zentrale Einstellungen – hier legst du fest, welcher Verein im Fokus steht.

Alle Analysen funktionieren für jeden Verein. Den Teamnamen so schreiben,
wie er in den football-data-Dateien steht (Liste: data.list_teams(matches)),
z. B. "Mainz", "Bayern Munich", "Ein Frankfurt", "M'gladbach", "Dortmund".
"""

# Verein im Fokus
TEAM = "Mainz"            # Name wie in den Daten
TEAM_DISPLAY = "Mainz 05"  # Name für Grafiken und Ausgaben

# Datenumfang
LEAGUE = "D1"         # D1 = 1. Bundesliga, D2 = 2. Bundesliga
FIRST_SEASON = 2005   # erste Saison (Startjahr), die geladen wird
