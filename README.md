# anstoss

Club-agnostic football data analysis and match predictions for 13 European leagues:

| Country | Leagues |
|---|---|
| Germany | Bundesliga, 2. Bundesliga |
| England | Premier League, Championship, League One, League Two |
| Spain | La Liga, Segunda División |
| Italy | Serie A, Serie B |
| France | Ligue 1, Ligue 2 |
| Portugal | Liga Portugal |

The dashboard covers all of them since 2005/06. The notebooks look at one club, which is a setting (default: Mainz 05).

Guiding questions:

1. **Exploration:** How big is home advantage really, and how has the chosen club developed season by season?
2. **Prediction:** Can the outcome of a match (home win / draw / away win) be predicted better than "always home win",
   and how close can we get to the bookmakers?

## Changing the club

In `src/anstoss/config.py`:

```python
TEAM = "Mainz"                    # name as it appears in the data
TEAM_DISPLAY = "1. FSV Mainz 05"  # name used in charts
LEAGUE = "D1"              # all codes are listed in src/anstoss/leagues.py
FIRST_SEASON = 2005
```

For a one-off comparison, `TEAM` can also be overridden in the first code cell of a notebook.
`data.list_teams(matches)` returns the valid team names (e.g. `"Ein Frankfurt"`, `"M'gladbach"`, `"Bayern Munich"`).

## Data source

[football-data.co.uk](https://www.football-data.co.uk/data.php): one CSV per season and league with results,
shots, cards and betting odds. `data.download_seasons()` downloads them into `data/raw/` (`D1_2425.csv`, `E0_2425.csv`, …).
They are **not** checked into the Git repo.

Match results alone do not give the right final table in every season: associations deduct points, award matches
afterwards, and some seasons were cut short. `src/anstoss/reference/tables.json` therefore holds the official final
table wherever it differs from the computed one. Sources are ESPN's public API and, for deductions missing there,
Wikipedia.

**Once a season**, after all leagues have finished:

1. `uv run python scripts/build_tables.py` to rebuild the official tables
2. In `src/anstoss/leagues.py`: check the relegation and promotion places and update `deductions` for the running season.
   Deductions are not part of the match data, so new ones have to be added there by hand.
3. Add promoted clubs that are new to the data to `src/anstoss/reference/clubs.csv`
   (`crest_dark` is only needed if the crest is hard to see on a dark page).
   Names in other languages go into `club_names.csv`, where they differ from the German one; English is the fallback.

## Setup (macOS)

```bash
brew install uv              # once
cd anstoss
uv sync                      # creates .venv and installs all packages
uv run streamlit run app.py  # open the dashboard
uv run jupyter lab           # open the notebooks
```

Run the tests: `uv run pytest`

If downloads fail with `CERTIFICATE_VERIFY_FAILED`, the python.org installer's certificates are missing.
Run `/Applications/Python 3.13/Install Certificates.command` once.

## Working on several things at once

Every Claude Code session works in its own worktree: a separate folder under `.claude/worktrees/` with its own branch,
environment and copy of the match data. `CLAUDE.md` tells the sessions to do so, nothing has to be set up by hand.

- `scripts/ship.sh` puts finished commits live: rebase onto the latest main, tests, push. It can run in several worktrees
  at the same time.
- The main folder only follows: it is updated when a Claude session starts, or with `git pull`.
- `git worktree list` shows all worktrees, `git worktree remove <path>` deletes one. Git refuses if it has uncommitted changes.

## Structure

```
app.py             Streamlit dashboard: questions (start page: a sentence with gaps that ranks anything under any
                   chain of conditions),
                   club view (overview, home/away, opponents, course of matches, DNA,
                   records, forecast, builder) and
                   league view (table, season forecast, records, awards, home advantage, trends, comparison of all leagues)
static/            fonts: Poppins (headings), Barlow Semi Condensed (text), Barlow Condensed (key figures),
                   Iosevka Charon Mono (numbers in tables), all SIL OFL
data/raw/          original CSVs (never edit by hand)
data/processed/    cleaned intermediate data
notebooks/
  01_exploration.ipynb     home advantage, club seasons, opponents, finishing
  02_baseline_model.ipynb  Elo + rolling form → predict H/D/A, compare with bookmakers
src/anstoss/
  builder.py       user-defined statistics: one metric, any filters, one grouping
  charts.py        dashboard charts
  cloze.py         the question as a sentence with gaps that open a list of choices
  clubs.py         name, crest and chart colours per club (reads reference/clubs.csv)
  config.py        club, league, time range
  data.py          downloading and loading the data
  dna.py           what sets a club apart: traits, betting market, surprises, similar seasons
  features.py      team view, league tables, rolling form, Elo rating (for all teams)
  i18n.py          languages of the dashboard: translation, number and date formats
  labels.py        team names, and German table headers for the notebooks
  leagues.py       supported leagues: logos, relegation places, tie-breakers, points deductions
  model.py         outcome model and fixture predictions
  picker.py        searchable dialog for choosing clubs, leagues and seasons
  plotting.py      consistent plot style
  questions.py     free questions across all leagues: subject, measure and conditions, computed on demand
  records.py       record matches, streaks and scorelines of a club
  simulation.py    season forecast: plays the remaining matches many times
  situations.py    a club's results by half-time score, previous result, opponent strength and in single fixtures
  standings.py     partial tables, course of a season, all-time table, league records, trends, league comparison
  theme.py         light and dark colours of the dashboard
  titles.py        titles of a club in its league (Aufbaugegner, Robin Hood, …), shown as tiles in the club view and listed in the league view
  locales/         translations, one JSON file per language
  reference/       clubs.csv, club_names.csv (other languages) and the official final tables
scripts/           build_tables.py: compares computed tables with the official ones
                   backtest_simulation.py: checks the season forecast against past seasons
                   build_number_font.py: builds the small number font for tables
                   ship.sh: rebase, test and push to main; update_main.sh: updates the main folder
tests/             small tests for the feature logic
reports/figures/   exported charts (club charts carry the team name in the file name)
```

## Decisions & notes

- **Club-agnostic core:** `data.py` and `features.py` know nothing about a specific club. Every function takes the team as a parameter.
- **Time-based train/test split** instead of a random split: the model must never train on matches from the "future".
- **Features only from past matches** (rolling form with `shift(1)`, Elo rating *before* the match) to avoid data leakage.
- Promoted teams start at an Elo of 1450 instead of 1500.
- Seasons in which the club did not play in the chosen league are missing from the club charts.
- **Expected points** come from the Bet365 odds before the match, scaled so that the three outcomes add up to 100 %.
- **Season forecast:** 10,000 runs of all remaining matches. Goals are Poisson distributed and depend on Elo and venue;
  every run shifts the ratings at random, because Elo is only an estimate and strength changes during a season.
  Recent form is left out, it says little about matches months away. Backtest on 202 seasons from 2010/11 on
  (`scripts/backtest_simulation.py`): clubs given a 70 to 80 % chance of the title won it in 75 % of the cases. After
  40 % of the matches the final points are off by 5.9 on average, simple extrapolation by 7.4. The 75 % is also quoted
  in the app, so update it there when the model changes.
- **Strong and weak opponents** are split by their final position in the season of the match (current one in the running
  season), in thirds of the table. This looks back on purpose and must not be used as a model feature.
- **League tabs are lazy:** only the open tab is computed, because the comparison needs the data of all leagues.
- **Questions are never stored with answers.** A question is a subject, a measure and a chain of conditions, and
  `questions.evaluate` computes the answer from the matches of all chosen leagues. There are no ready-made questions.
- **The question is a sentence with gaps** (`cloze.py`). Each language has its own sentence per subject (`SUBJECT_SENTENCES`
  in app.py), so word order and grammar can differ. The sentence reports the question as URL parameters, which Python
  checks like a shared link.
  To support more, add entries to `MEASURES`, `CONDITIONS` or `SUBJECTS`. Unlike in the builder, the URL holds
  language-independent keys; renaming one breaks saved links. Matches without the data needed do not count, and the page
  says how many. Nothing is computed before the question is asked; afterwards
  it stays on top as an editable header and every change is computed at once. The URL holds the question only then.
- **Shareable URLs:** league, club, tab and all settings of the builder are part of the URL. Renaming a metric, filter
  or parameter breaks links that were saved before. The values are the labels shown, so the language is part of the URL
  too (`lang`); links without it are from before and open in German.
- **Titles** (`titles.py`) follow the ranking of the questions: a rate per match over all seasons of the league, at
  least `MIN_MATCHES` matches that count, and whoever is first holds the title. Among equal values the club where the
  thing happened more often comes first; only clubs equal in both share a place. A value
  of 0 is no title. Titles that weigh two things (e.g. Robin Hood) add or subtract the two rates. Each title has its own
  icon from Lucide (`src/anstoss/icons/`, ISC license); Streamlit drops inline SVG, so the page draws them as CSS masks. The club view shows after the form curve, under "Auszeichnungen", every title in which the club
  is among the first three, as a tile with its icon and border in gold, silver or bronze (gold first), up to three side by side and more as a
  slide show. Its settings choose the
  seasons and the minimum, as in the league tab "Auszeichnungen", which shows the first three of every title on a podium, for a chosen period and minimum.
- **Opponents link to their duel:** cards and table rows of a club's opponents are plain links (`duel_link`) to the
  club page in the tab "Gegner" with that duel, keeping the other URL parameters. Opening one reloads the page, which
  makes it shareable and lets it open in a new browser tab.
- **Language:** code, comments and documentation are in English. The dashboard is available in German, English, Spanish, French, Italian and European
  Portuguese; it
  starts in the browser's language (English if that is none of them) and has a selection in the sidebar. German is the source:
  new text is written as `tr("German text")` and translated in every file in `locales/`, `tests/test_i18n.py` fails if a
  translation is missing. For another language, add it to `LANGUAGES` in `i18n.py`, write its JSON file and add a
  column to `reference/club_names.csv`. The notebooks are German only.

## Roadmap

Proposals for what comes next are collected in [ROADMAP.md](ROADMAP.md).
