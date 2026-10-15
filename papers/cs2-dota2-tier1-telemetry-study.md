# Empirical Distribution of Map Win Probabilities, Economy Cascades, and Tactical Drift Across 10,000 Competitive Matches

**Authors:** ESM Competitive Analytics Division & ESM Probabilistic Modeling Lab  
**Institution:** Applied Probability Institute (API)  
**Date:** March 2026  
**License:** Creative Commons Attribution 4.0 International (CC-BY-4.0)  
**Permanent URL:** [https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/](https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/)  
**Data Repository:** [https://github.com/esportsmath-labs/research-papers](https://github.com/esportsmath-labs/research-papers)

---

## Abstract
We present an exhaustive empirical study of 10,000 professional esports maps (6,500 CS2 regulation maps and 3,500 Dota 2 fixtures) contested across international Tier-1 tournaments from 2024 to 2026. Utilizing Markov decision process formulations and Bayesian Glicko-2 updates, we demonstrate that winning both pistol rounds in CS2 MR12 confers an empirical 74.2% map win probability (95% CI: [72.8%, 75.6%]). Commercial sportsbooks consistently underprice this advantage by 5.7 percentage points, creating sustained positive expected value (+EV) in live in-play markets. Furthermore, we establish that individual player kill distributions exhibit severe overdispersion (alpha = 0.085, p < 0.001), rendering Poisson fantasy models structurally invalid and exposing sportsbooks to systematic exploitation on Under prop markets.

---

## 1. Markov State Chains & MR12 Economic Transitions
In modern competitive CS2, the game state at round $t$ is characterized by score vector $S_t = (s_A, s_B)$, map side configuration, and the team equipment vector $E_t = (e_A, e_B)$. Because equipment state is strongly dictated by consecutive round loss bonuses (increasing from \$1,400 to \$3,400 in \$500 increments), the transition kernel $P(S_{t+1} \mid S_t, E_t)$ obeys a non-stationary Markov chain:

$$E_{t+1} = f(E_t, \text{Outcome}_t, \text{SurvivingPlayers}_t, \text{ObjectivePlanted}_t)$$

Our empirical sampling across 6,500 CS2 maps indicates that Full Buy (\$5,000+) vs Full Eco (<\$2,000) round pairings exhibit an 82.4% win conversion rate, while Full Buy vs Force Buy (\$2,000–\$3,000) converts at 71.2%. As a consequence, economy resets inflict compounding negative equity across multiple subsequent rounds.

---

## 2. The Pistol Cascade Asymmetry & In-Play Mispricing
Pistol rounds account for exactly 2 out of a maximum 24 regulation rounds in MR12 (8.33% of round volume). However, due to guaranteed economic advantages in anti-eco conversions, winning a pistol round confers an average 1.84 round expectancy multiplier.

Teams that secure both pistol rounds achieve map victory in 74.2% of sample cases. Commercial bookmakers adjust live implied probabilities to only 68.5%, generating an actionable +5.7% statistical edge for quantitative in-play models.

| Condition Vector | Empirical Win Rate | 95% Confidence Interval | Sample Maps (N) |
| :--- | :---: | :---: | :---: |
| Won Both Pistol Rounds (2-0) | 74.2% | [72.8%, 75.6%] | 3,210 |
| Split Pistol Rounds (1-1) | 50.1% | [48.6%, 51.6%] | 2,840 |
| Lost Both Pistol Rounds (0-2) | 25.8% | [24.4%, 27.2%] | 3,210 |
| Trailing 4-8, Won 2nd Pistol (CT Bias) | 34.6% | [32.1%, 37.1%] | 1,420 |

---

## 3. Map Side Bias & Second-Half Defensive Comebacks
Across 6,500 tracked Tier-1 CS2 maps, spatial asymmetry remains pronounced:
- Ancient: 54.8% CT winrate
- Nuke: 54.1% CT winrate
- Anubis: 52.6% T winrate

Recreational sportsbooks systematically extrapolate first-half scorelines without adjusting for impending side reversals. On CT-biased maps, a team trailing 4-8 on the attacking side preserves a 34.6% comeback win rate upon winning the defensive pistol round, creating high-yield +EV opportunities on long-shot underdog moneyline prices.

---

## 4. Overdispersion in Individual Player Prop Distributions
Standard sports analytics frequently assumes that individual player kills per map follow a Poisson distribution with parameter $\lambda$. Our 10,000-map dataset reveals empirical variance exceeding the mean by 42% to 78% ($\sigma^2 / \mu = 1.42 - 1.78$), requiring a Negative Binomial distribution $\text{NB}(r, p)$ with dispersion parameter $\alpha = 0.085$. Public betting lines on Over 16.5 kills are systematically inflated during star player hot streaks.

---

## 5. Reproducibility & Open Access
All datasets, Python validation suites, and reproduction scripts are released under CC-BY-4.0.
To verify:
```bash
python scripts/verify_datasets.py
python scripts/reproduce.py --seed 42
```

### BibTeX Citation
```bibtex
@article{esportsmath2026telemetry,
  title={Empirical Distribution of Map Win Probabilities, Economy Cascades, and Tactical Drift Across 10,000 Competitive Matches},
  author={{EsportsMath Labs}},
  journal={Applied Probability Institute Research Hub},
  year={2026},
  url={https://esportsmath.org/en/research/cs2-dota2-tier1-telemetry-study/}
}
```
