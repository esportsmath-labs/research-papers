# EsportsMath Research Papers

[![License: CC-BY-4.0](https://img.shields.io/badge/License-CC--BY--4.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Open data](https://img.shields.io/badge/Data-Open%20Access-purple.svg)](https://esportsmath.org/en/research/)
[![Portal](https://img.shields.io/badge/Portal-esportsmath.org-00E5FF.svg)](https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/)

Data, scripts and text of the EsportsMath Labs study **Pistol Rounds, Comebacks and Gold Leads: 15,602 CS2 Maps and 53,118 Dota 2 Matches**. The full version with all tables is on [esportsmath.org](https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/).

## Update of 1 January 2027

The first version of this repository described a study of 10,000 maps, with bookmaker prices, ratings and map win rates of 30 named teams, and called it peer-reviewed. It was not peer-reviewed, and we had no match data behind the numbers. We removed those files and counted the same questions again on open match data. **Please do not use or cite the files from earlier commits.**

## Main results

| Question | Result | 95% range |
|---|---|---|
| CS2: rounds won by the CT side | 52.3% | 52.1 to 52.5 |
| CS2: map won after 6-6 at halftime, moving to CT | 58.6% | 56.5 to 60.6 |
| CS2: map won by the team that began as T | 52.8% | 52.1 to 53.6 |
| CS2: map won after winning both pistol rounds | 69.8% | 68.8 to 70.8 |
| CS2: map won by the winner of the first pistol round | 60.0% | 59.2 to 60.8 |
| CS2: round 2 won by the winner of the first pistol round | 81.5% | 81.0 to 82.2 |
| CS2: map won after 6-6 at halftime by the winner of round 13, playing CT | 71.0% | 68.4 to 73.6 |
| CS2: the same, playing T | 53.9% | 51.1 to 56.8 |
| CS2: map won after 4-8 at halftime, moving to CT | 23.6% | 21.7 to 25.6 |
| CS2: map won by the trailing team from 11-8 | 15.6% | 14.4 to 16.9 |
| CS2: overtime won by a team that had been at least four rounds behind, when the other had not | 49.2% | 46.6 to 52.0 |
| Dota 2: won by Radiant | 51.9% | 51.5 to 52.3 |
| Dota 2: won by Radiant at the top events | 50.1% | 48.8 to 51.3 |
| Dota 2: won with a lead of 7,500 to 10,000 gold at minute 20 | 90.7% | 89.9 to 91.4 |
| Dota 2: the same lead at minute 50 | 72.1% | 68.0 to 76.1 |
| Dota 2: won with a growing lead of 5,000 to 7,500 gold at minute 40 | 75.5% | 73.1 to 77.9 |
| Dota 2: the same lead at minute 40, but shrinking | 63.1% | 59.4 to 66.9 |
| Dota 2: won with a lead of 5,000 to 7,500 gold at minute 20, matches of 2024 | 79.6% | 78.4 to 80.8 |
| Dota 2: the same lead at minute 20, matches of 2026 | 86.0% | 84.0 to 88.0 |

The data contain no betting odds, so nothing here shows that a bet is profitable. Most of the CS2 matches are below the top level. The limits are listed in the [study](papers/cs2-dota2-tier1-telemetry-study.md). The tables on growing leads, single years, the win curve and the share of all gold are explained in the [article on gold leads](https://esportsmath.org/en/learn/dota2-networth-lead-decay/). The CS2 tables on comebacks, scores and overtime are explained in the [article on comebacks](https://esportsmath.org/en/learn/comeback-probability-model/), the tables on pistol rounds in the [article on pistol rounds](https://esportsmath.org/en/learn/pistol-round-impact-model/), and the tables on CT and T, Radiant and Dire in the [article on sides](https://esportsmath.org/en/learn/half-side-advantage-quantification/).

## Contents

| File | What it is |
|---|---|
| `papers/cs2-dota2-tier1-telemetry-study.md` | Short text of the study: data, results, limits |
| `data/cs2_side_balance.csv` | Share of rounds won by the CT side, by map |
| `data/cs2_sides_by_map.csv` | CT rounds in each half, halftime leads, earlier and later maps, and map wins of the team that began as T, by map |
| `data/cs2_halftime_tie_by_map.csv` | Map wins from 6-6 at halftime of the team that moves to CT, by map, and what the side alone would give |
| `data/cs2_side_by_round.csv` | Share of each round won by CT |
| `data/cs2_pistol_rounds.csv` | Map wins by pistol rounds won |
| `data/cs2_pistol_effect_by_round.csv` | Rounds 2 to 13 of the team that won round 1, and map wins of the winner of each round |
| `data/cs2_pistol_starts.csv` | Map wins of the team that won round 1, by the score after the first rounds and by its side |
| `data/cs2_pistol_losers.csv` | Next rounds and map wins of the team that lost round 1, with and without a bomb plant |
| `data/cs2_pistol_by_map.csv` | First pistol rounds, round 2 and 3-0 starts, by map and side |
| `data/cs2_second_pistol_by_score.csv` | Map wins by halftime score, second-half side and result of round 13 |
| `data/cs2_halftime_scores.csv` | Map wins by halftime score and second-half side |
| `data/cs2_comeback_by_map.csv` | Map wins after 5-7, 4-8 and 3-9 at halftime, by map and second-half side |
| `data/cs2_score_win_rates.csv` | Map wins of the trailing team from each score, by side and by the last three rounds |
| `data/cs2_comebacks.csv` | How many rounds behind the winners had been |
| `data/cs2_overtime.csv` | Overtime wins of teams that had come back, and of the winner of round 24 |
| `data/cs2_comeback_models.csv` | Halftime comebacks compared with two simple models |
| `data/cs2_round_summary.json` | Size of the CS2 sample, the gain after three rounds in a row, the gain after a bomb plant, map length by pistol rounds, map wins of teams that began as CT with and without a knife round, and the effect of the overtime rule |
| `data/dota2_gold_lead_win_rates.csv` | Wins of the leading team by size of the lead and minute |
| `data/dota2_gold_lead_curve.csv` | Win curve for each minute and the lead it gives for a 75% and a 90% chance |
| `data/dota2_gold_lead_by_year.csv` | The same counts for 2024, 2025 and 2026 separately |
| `data/dota2_gold_lead_trend.csv` | Growing leads against shrinking leads of the same size |
| `data/dota2_gold_share_win_rates.csv` | Wins by the lead as a share of the gold of both teams |
| `data/dota2_comebacks.csv` | How far behind the winners had been |
| `data/dota2_kill_dispersion.csv` | Kills per match compared with two models |
| `data/dota2_radiant_win_rates.csv` | Wins of Radiant by year, at top events and by match length |
| `data/dota2_gold_lead_summary.json` | Size of the Dota 2 sample and the list of large events |
| `scripts/cs2_round_study.py` | Downloads the CS2 source data and writes the CS2 tables |
| `scripts/dota2_gold_lead_study.py` | Downloads the Dota 2 source data and writes the Dota 2 tables |
| `scripts/verify_datasets.py` | Checks that the tables agree with each other |

## Repeat the calculation

Check the published tables (Python standard library only):

```bash
python scripts/verify_datasets.py
```

```text
OK: 472 CS2 rows and 483 Dota 2 rows agree
```

Count everything again from the source data:

```bash
pip install numpy pandas pyarrow
python scripts/cs2_round_study.py
python scripts/dota2_gold_lead_study.py
```

The scripts write their tables to `scripts/`, so you can compare them with the published ones in `data/`. OpenDota keeps adding matches, so a later Dota 2 run can differ slightly.

## Sources and license

- CS2: [CS2RB, the Counter-Strike 2 Round Benchmark](https://doi.org/10.5281/zenodo.22970588) by William Bishop, CC BY 4.0. We rebuilt the map scores from it and counted our own tables.
- Dota 2: [OpenDota](https://www.opendota.com/). Only summary tables are published here, not the matches themselves.
- Our text, tables and scripts: [CC BY 4.0](LICENSE).

EsportsMath Labs is not affiliated with Valve, OpenDota or the author of CS2RB.

## Citation

```bibtex
@misc{esportsmath2027rounds,
  author = {{EsportsMath Labs}},
  title  = {Pistol Rounds, Comebacks and Gold Leads: 15,602 CS2 Maps and 53,118 Dota 2 Matches},
  year   = {2027},
  url    = {https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/},
  note   = {Data: CS2RB by William Bishop (doi:10.5281/zenodo.22970588) and OpenDota}
}
```
