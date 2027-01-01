# Pistol Rounds, Comebacks and Gold Leads: 15,602 CS2 Maps and 53,118 Dota 2 Matches

EsportsMath Labs. Updated 1 January 2027. License: CC BY 4.0.
Full text with all tables: https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/

## This text replaces an earlier version

The earlier version described a study of 10,000 maps, bookmaker prices and ratings of named teams. We had no match data behind those numbers, so we removed them. Please do not cite them.

## Data

- CS2: [CS2RB](https://doi.org/10.5281/zenodo.22970588) by William Bishop, CC BY 4.0. Professional maps from 22 January to 25 September 2026. We rebuilt the score of every map and kept 15,602 of 15,924 recordings (7,222 matches, 334,029 rounds). Most matches are below the top level: both teams are in the world top 100 in only about a quarter of them, and matches between top-30 teams are almost absent before 11 June 2026.
- Dota 2: [OpenDota](https://www.opendota.com/), leagues marked premium or professional, 1 January 2024 to 30 November 2026: 53,118 matches with gold recorded every minute. Gold means all gold earned, not net worth. Many of the leagues are small and played online; 5,698 matches of large events are also counted separately.

## Results

| Question | Result | 95% range |
|---|---|---|
| CS2: rounds won by the CT side | 52.3% | 52.1 to 52.5 |
| CS2: map won after winning both pistol rounds | 69.8% | 68.8 to 70.8 |
| CS2: map won after 4-8 at halftime, moving to CT | 23.6% | 21.7 to 25.6 |
| CS2: the same, second pistol round won | 34.6% | 31.7 to 37.6 |
| CS2: the same, second pistol round lost | 12.5% | 10.4 to 14.7 |
| Dota 2: won with a lead of 7,500 to 10,000 gold at minute 20 | 90.7% | 89.9 to 91.4 |
| Dota 2: the same lead at minute 50 | 72.1% | 68.0 to 76.1 |
| Dota 2: winner had been at least 10,000 gold behind | 5.1% | 4.9 to 5.3 |

For 904 Dota 2 players with at least 100 matches each, the variance of kills was on average 2.54 times the mean, so a Poisson model makes high-kill games look rarer than they are.

## Limits

The data contain no betting odds, so nothing here shows that a bet is profitable. Team strength is not taken into account. The CS2 source does not state the sides in overtime; the opposite rule would change the halftime figures by at most 1.7 points and the pistol figures by at most 0.1. The Dota 2 sample leans towards 2024 and 2025. OpenDota keeps adding matches, so a later run can differ slightly.

## Files

- `cs2_round_study.py`, `dota2_gold_lead_study.py`: download the source data and write the tables.
- `cs2_side_balance.csv`, `cs2_pistol_rounds.csv`, `cs2_halftime_scores.csv`, `cs2_round_summary.json`
- `dota2_gold_lead_win_rates.csv`, `dota2_comebacks.csv`, `dota2_kill_dispersion.csv`, `dota2_gold_lead_summary.json`
- `verify_datasets.py`: checks that the tables agree with each other.
