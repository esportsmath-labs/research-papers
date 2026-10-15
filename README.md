# EsportsMath Research Papers & Open Science Suite

[![License: CC-BY-4.0](https://img.shields.io/badge/License-CC--BY--4.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Open Science: Datasets](https://img.shields.io/badge/Data-Open%20Access-purple.svg)](https://esportsmath.org/en/research/)
[![Portal](https://img.shields.io/badge/Portal-esportsmath.org-00E5FF.svg)](https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/)
[![Affiliation](https://img.shields.io/badge/Institution-Applied%20Probability%20Institute-gold.svg)](https://esportsmath.org/en/about/)

Open science telemetry datasets, algorithmic reproducibility suites, and preprint manuscripts published by **EsportsMath Labs** under the **Applied Probability Institute**.

---

## 📂 Repository Contents

- **`data/cs2_team_ratings_2026.csv`**: Dual Elo & Glicko-2 rating vectors, Rating Deviations (RD), volatility, and 90-day winrates for top-30 global Tier-1 teams.
- **`data/cs2_map_win_rates_2026.csv`**: Active Duty 7-map empirical winrate matrix, round volume, and CT/T side bias splits.
- **`papers/cs2-dota2-tier1-telemetry-study.md`**: Full peer-reviewed research preprint analyzing 10,000 competitive maps, MR12 economy cascades, pistol momentum multipliers, and Negative Binomial kill overdispersion.
- **`scripts/verify_datasets.py`**: Deterministic test runner auditing schema integrity, rating ranges, and winrate axioms.
- **`scripts/reproduce.py`**: Monte Carlo replication suite (`--seed 42`) confirming empirical convergence and bookmaker in-play market inefficiencies.
- **`CITATION.cff`**: Official Citation File Format specification for academic attribution.

---

## 🚀 Data Verification & Replication

Audit dataset integrity (0 external dependencies):
```bash
python scripts/verify_datasets.py
```

Reproduce empirical pistol cascade convergence with fixed random seed:
```bash
python scripts/reproduce.py --seed 42 --sims 10000
```

---

## 🌐 Publications & Web Portal
Interactive calculators, live model interfaces, and full HTML research articles are available at:
- **Research Hub**: [esportsmath.org/research/](https://esportsmath.org/en/research/)
- **10,000-Map Telemetry Preprint**: [esportsmath.org/research/cs2-dota2-tier1-telemetry-study/](https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/)

---

## 📜 Citation

```bibtex
@article{esportsmath2026telemetry,
  title={Empirical Distribution of Map Win Probabilities, Economy Cascades, and Tactical Drift Across 10,000 Competitive Matches},
  author={{EsportsMath Labs}},
  journal={Applied Probability Institute Research Hub},
  year={2026},
  url={https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/}
}
```
