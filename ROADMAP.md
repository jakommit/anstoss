# Roadmap

Proposals that are not built yet. The order within a section is a suggestion, not a commitment.
Remove an entry once it is live; the README describes what exists.

## Next: small steps with the data we have

- [ ] **Open a duel from anywhere:** clicking an opponent, e.g. in "Lieblings- und Angstgegner", opens its page in the
      tab "Gegner".
- [ ] **Exact scores in the match forecast:** most likely results and goals per team. The goal model already exists in
      `simulation.py`.
- [ ] **Luck or skill:** goals compared with shots on target, per season. In the 2. Bundesliga and four other leagues
      shot data only starts around 2017.
- [ ] **Best season with a tie-breaker:** if a club finished equally high several times, the overview marks the first of
      these seasons. The one with the most points would say more.
- [ ] **Compute club tabs only when opened**, as in the league view. Currently every club page computes all eight tabs.
      The settings of the builder have to survive in the URL.

## Later: larger features

- [ ] **Compare clubs directly:** league position, Elo and points of two or three clubs in one chart.
- [ ] **Connect the divisions of a country:** club histories without gaps after promotion or relegation.
- [ ] **Season forecast with more detail:** European places instead of "Top 4", and promotion and relegation play-offs.
      The rules differ by country and season and have to be maintained.
- [ ] **Kick-off times:** results by time of day. Data from 2019/20 on.
- [ ] **Referees:** a club's record per referee. Practically only possible for the English leagues.

## Needs another data source

- [ ] **Detailed and player statistics for the questions:** passes in the final third, goal involvements by full-backs, goals
      after corners. Candidate: Sportmonks (paid). Check first: exact positions, seasons available, lower leagues, and
      whether goals after set pieces are marked. FBref deleted its advanced data in January 2026.
- [ ] **3. Liga** from OpenLigaDB (free, since 2008/09): needs its own import, matching club names and some cleaning.
      No shots or odds, so parts of the DNA tab and the luck table would be missing.
- [ ] **Faster results:** football-data.co.uk is usually a few days behind. OpenLigaDB could fill the gap for the
      German leagues.
- [ ] **Expected goals (xG)** as a statistic and as a model feature. Our source only has them for the running season;
      Understat or FBref are candidates, their terms of use have to be checked first.
- [ ] **Scorers, line-ups, goals by minute, attendances, transfers:** not in our data at all, no source chosen.

## Needs a decision

- [ ] **Questions in plain language**, e.g. "How often did Mainz win in Dortmund?". A language model would translate them
      into a question (`questions.Question`). Costs money per question.
- [ ] **Making the app public:** it stays private for now. Club crests are usually protected trademarks, so clear this
      or remove the crests first.
