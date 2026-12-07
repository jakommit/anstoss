# anstoss

Vereinsunabhängige Fußball-Datenanalyse und Spielprognosen – aktuell mit Daten der Bundesliga.
Der Verein im Fokus ist eine Einstellung. Standard ist Mainz 05, er lässt sich an einer Stelle ändern.

Leitfragen:

1. **Exploration:** Wie groß ist der Heimvorteil wirklich, und wie hat sich der gewählte Verein Saison für Saison entwickelt?
2. **Vorhersage:** Lässt sich der Ausgang eines Spiels (Heimsieg / Remis / Auswärtssieg) besser vorhersagen als mit „immer Heimsieg“, und wie nah kommt man an die Buchmacher heran?

## Verein wechseln

In `src/anstoss/config.py`:

```python
TEAM = "Mainz"             # Name wie in den Daten
TEAM_DISPLAY = "Mainz 05"  # Name für Grafiken
LEAGUE = "D1"              # D1 = 1. Bundesliga, D2 = 2. Bundesliga
FIRST_SEASON = 2005
```

Für einen einzelnen Vergleich kann `TEAM` auch direkt in der ersten Code-Zelle eines Notebooks überschrieben werden.
Gültige Teamnamen liefert `data.list_teams(matches)` (z. B. `"Ein Frankfurt"`, `"M'gladbach"`, `"Bayern Munich"`).

## Datenquelle

[football-data.co.uk](https://www.football-data.co.uk/germanym.php): eine CSV pro Saison und Liga mit Ergebnissen,
Schüssen, Karten und Wettquoten. Die Daten werden per Skript nach `data/raw/` geladen (`D1_2425.csv`, `D2_2425.csv`, …)
und **nicht** ins Git-Repo eingecheckt.

## Setup (macOS)

```bash
brew install uv              # einmalig
cd anstoss
uv sync                      # legt .venv an und installiert alle Pakete
uv run jupyter lab           # Notebooks öffnen
```

Tests ausführen: `uv run pytest`

## Struktur

```
data/raw/          Original-CSVs (nie von Hand ändern)
data/processed/    bereinigte Zwischenstände
notebooks/
  01_exploration.ipynb     Heimvorteil, Vereins-Saisons, Gegner, Chancenverwertung
  02_baseline_modell.ipynb Elo + Formkurve → Vorhersage H/D/A, Vergleich mit Buchmacher
src/anstoss/
  config.py        Verein, Liga, Zeitraum
  data.py          Download und Laden der Daten
  features.py      Team-Sicht, Tabellen, Formkurve, Elo-Rating (für alle Teams)
  plotting.py      einheitlicher Plot-Stil
tests/             kleine Tests für die Feature-Logik
reports/figures/   exportierte Grafiken (Vereinsgrafiken mit Teamnamen im Dateinamen)
```

## Entscheidungen & Notizen

- **Vereinsneutraler Kern:** `data.py` und `features.py` kennen keinen Verein. Alle Funktionen bekommen das Team als Parameter.
- **Zeitlicher Train/Test-Split** statt zufälligem Split: Das Modell darf nie mit Spielen aus der „Zukunft“ trainieren.
- **Features nur aus vergangenen Spielen** (Formkurve mit `shift(1)`, Elo-Stand *vor* dem Spiel), um Data Leakage zu vermeiden.
- Aufsteiger starten im Elo mit 1450 statt 1500.
- Saisons, in denen der Verein nicht in der gewählten Liga spielte, fehlen in den Vereinsgrafiken.

## Ideen für später

- 1. und 2. Liga kombinieren, damit Auf- und Abstiege lückenlos abgebildet werden
- Mehrere Vereine direkt vergleichen (z. B. Tabellenplatz-Verlauf von 2–3 Teams)
- Expected Goals (xG) als Feature, z. B. von Understat oder FBref
- Poisson-Modell für exakte Ergebnisse
- Kleines Streamlit-Dashboard mit Vereinsauswahl per Dropdown
