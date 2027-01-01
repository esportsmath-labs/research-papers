"""Side balance, pistol rounds and halftime scores in professional Counter-Strike 2.

Usage:
    python cs2_round_study.py [FOLDER]

FOLDER is where the three source files are kept (default: cs2rb_data next to this script).
Missing files are downloaded (2 MB in total).
Requires Python 3.9+, numpy, pandas and pyarrow.

Source: CS2RB, the Counter-Strike 2 Round Benchmark, by William Bishop, CC BY 4.0,
https://doi.org/10.5281/zenodo.22970588 (code: https://github.com/williambishop-research/cs2rb).
It lists which side won each round of professional CS2 maps played from 22 January to
25 September 2026. It has no team names, so nothing here describes a particular team.

What this script adds: it rebuilds the score of every map. The team that starts as CT keeps
the CT side in rounds 1 to 12 and plays T in rounds 13 to 24; in overtime sides change after
every third round, and a new overtime starts on the sides of the last one (the usual tournament
rule; the source cannot confirm it, so the summary shows how much the opposite rule would change).
Knife rounds and second copies are dropped with the flags of the source. A map is kept only if
its rounds are numbered without gaps and lead to a legal final score exactly in the last round.

Output (next to this file):
    cs2_side_balance.csv        share of rounds won by CT, by map
    cs2_pistol_rounds.csv       map wins by pistol rounds won
    cs2_halftime_scores.csv     map wins by halftime score and by side in the second half
    cs2_comeback_by_map.csv     the same for 5-7, 4-8 and 3-9, on every map separately
    cs2_comeback_models.csv     halftime comebacks against two simple models of equal teams
    cs2_score_win_rates.csv     map wins of the trailing team by score, side and last three rounds
    cs2_comebacks.csv           how far behind the winners had been
    cs2_overtime.csv            overtime wins of the team that had come back
    cs2_round_summary.json      sample description and headline numbers
"""
import json
import math
import pathlib
import sys
import urllib.request

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
BASE = "https://raw.githubusercontent.com/williambishop-research/cs2rb/a9272dcd9ac27ea0e97a709b796ff2a575ea2f92/"
FILES = {"data_rounds.parquet": "data/rounds.parquet", "data_holdout_rounds.parquet": "data_holdout/rounds.parquet",
         "evidence_quality_flags.parquet": "evidence/quality_flags.parquet"}


def load(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, path in FILES.items():
        if not (folder / name).exists():
            urllib.request.urlretrieve(BASE + path, folder / name)
    key = ["demo_id", "round_num"]
    rounds = pd.concat([pd.read_parquet(folder / name) for name in list(FILES)[:2]], ignore_index=True)
    flags = pd.read_parquet(folder / "evidence_quality_flags.parquet")[key + ["knife_round", "duplicate_copy"]]
    rounds = rounds.merge(flags, on=key, how="left", validate="one_to_one")
    drop = rounds[["knife_round", "duplicate_copy"]].astype("boolean").fillna(False).any(axis=1)
    return rounds[~drop].sort_values(key), rounds.demo_id.nunique()


def starter_is_ct(n):
    """True where the team that began the map as CT plays CT in round n (counted from 1)."""
    if n <= 24:
        return n <= 12
    half = (n - 25) // 3          # overtime halves: 0, 1, 2, ...
    return half % 4 in (1, 2)     # T, CT, CT, T, T, CT, CT, T ...


def finished(a, b):
    if max(a, b) == 13 and min(a, b) <= 11:
        return True
    extra = max(a, b) - 13        # overtime is won at 16, 19, 22 ... with a lead of at least two
    return min(a, b) >= 12 and extra > 0 and extra % 3 == 0 and max(a, b) - min(a, b) >= 2


def rebuild(rounds, reverse_overtime=False):
    maps = []
    for demo, part in rounds.groupby("demo_id", sort=False):
        numbers, ct = part.round_num.to_numpy(), part.label_ct.to_numpy()
        if numbers[-1] - numbers[0] + 1 != len(numbers) or len(numbers) < 13:
            continue
        won = [bool(c) == (starter_is_ct(i + 1) != (reverse_overtime and i >= 24)) for i, c in enumerate(ct)]
        a, legal = 0, True
        for i, w in enumerate(won, 1):
            a += w
            if finished(a, i - a) != (i == len(won)):
                legal = False
                break
        if legal:
            maps.append({"demo_id": demo, "match_id": int(part.match_id.iloc[0]), "map": part.map_name.iloc[0][3:].capitalize(), "rounds": len(won), "ct_rounds": int(ct.sum()),
                         "win": a > len(won) - a, "half": sum(won[:12]), "p1": won[0], "p2": won[12], "r2": won[1], "won": np.array(won)})
    return pd.DataFrame(maps)


DRAWS = [2000]                    # bootstrap draws; cut before the overtime test, which needs no intervals


def share(top, bottom, cluster, seed=1):
    """Share in percent with a 95% bootstrap interval that resamples whole matches."""
    _, group = np.unique(np.asarray(cluster), return_inverse=True)
    x, n = np.bincount(group, weights=np.asarray(top, float)), np.bincount(group, weights=np.asarray(bottom, float))
    rng = np.random.default_rng(seed)
    rates = [x[pick].sum() / n[pick].sum() for pick in (rng.integers(0, len(n), len(n)) for _ in range(DRAWS[0]))]
    low, high = np.percentile(rates, [2.5, 97.5])
    if x.sum() == 0:              # resampling cannot show uncertainty at 0%, use the exact bound
        high = 1 - 0.025 ** (1 / n.sum())
    return {"share_pct": round(100 * x.sum() / n.sum(), 1), "ci95_low_pct": round(100 * low, 1), "ci95_high_pct": round(100 * high, 1)}


def rate(frame, column):
    return share(frame[column], np.ones(len(frame)), frame.match_id)


def both_teams(maps):
    """Every map twice, once from each team's point of view."""
    a = maps.assign(started="CT")
    b = maps.assign(started="T", win=~maps.win, half=12 - maps.half, p1=~maps.p1, p2=~maps.p2, r2=~maps.r2)
    return pd.concat([a, b], ignore_index=True)


def pistol_table(maps):
    both = both_teams(maps)
    table = [{"situation": label, "maps": len(part), **rate(part, "win")} for label, part in (
        ("won both pistol rounds", both[both.p1 & both.p2]), ("won only the first pistol round", both[both.p1 & ~both.p2]), ("won only the second pistol round", both[~both.p1 & both.p2]))]
    first = both[both.p1]
    return table + [{"situation": "won round 2 after winning round 1", "maps": len(first), **rate(first, "r2")}, {"situation": "won the map after winning round 1", "maps": len(first), **rate(first, "win")}]


def halftime_table(maps):
    both, table = both_teams(maps), []
    both["band"] = both.half.clip(lower=2)
    for score in range(6, 1, -1):
        for label, part in (("any", both), ("CT", both[both.started == "T"]), ("T", both[both.started == "CT"])):
            part = part[part.band == score]
            if not (score == 6 and label == "any"):
                table.append({"halftime_score": f"{score}-{12 - score}" + (" or worse" if score == 2 else ""), "second_half_side": label, "maps": len(part), **rate(part, "win")})
    behind = both[(both.half == 4) & (both.started == "T")]
    for label, part in (("CT and won the second pistol round", behind[behind.p2]), ("CT and lost the second pistol round", behind[~behind.p2])):
        table.append({"halftime_score": "4-8", "second_half_side": label, "maps": len(part), **rate(part, "win")})
    return table


def by_map_table(maps):
    both = both_teams(maps)
    return [{"map": name, "halftime_score": f"{score}-{12 - score}", "second_half_side": side, "maps": len(part), **rate(part, "win")}
            for name in sorted(maps["map"].unique()) for score in (5, 4, 3) for side, started in (("CT", "T"), ("T", "CT"))
            for part in [both[(both["map"] == name) & (both.half == score) & (both.started == started)]]]


def repeats(maps):
    """Chance that the winner of round n of a half also wins round n + 1, by the side that won round n."""
    won = np.array([list(w[:24]) + [None] * (24 - len(w[:24])) for w in maps.won], dtype=object)
    same, total = np.zeros((12, 2)), np.zeros((12, 2))
    for start in (0, 12):
        for n in range(1, 12):
            before, after = won[:, start + n - 1], won[:, start + n]
            played = np.array([x is not None for x in after])
            ct = before[played].astype(bool) == (start == 0)
            again = (before[played] == after[played]).astype(float)
            for side in (0, 1):
                same[n, side] += again[ct == side].sum()
                total[n, side] += (ct == side).sum()
    return same[1:] / total[1:], float(100 * same.sum() / total.sum())


def model_table(maps):
    """Two equal teams. Coin: every round is independent. Runs: a round depends on who won the one before. Overtime is 50/50."""
    both, (again, _) = both_teams(maps), repeats(maps)
    regulation = np.concatenate([w[:24] == (np.arange(len(w[:24])) < 12) for w in maps.won])
    pistol = np.concatenate([maps.p1, ~maps.p2]).mean()
    table = []
    for score in (5, 4, 3):
        for side, started in (("CT", "T"), ("T", "CT")):
            need, ours = 13 - score, int(side == "CT")
            p = regulation.mean() if ours else 1 - regulation.mean()
            coin = np.array([math.comb(12, k) * p ** k * (1 - p) ** (12 - k) for k in range(13)])
            first = pistol if ours else 1 - pistol
            state = np.zeros((13, 2))                      # rounds won so far, and whether we won the last one
            state[1, 1], state[0, 0] = first, 1 - first
            for n in range(11):
                keep, lose = again[n, ours], 1 - again[n, 1 - ours]   # we win again after a win, and after a loss
                new = np.zeros((13, 2))
                new[1:, 1] = state[:-1, 1] * keep + state[:-1, 0] * lose
                new[:, 0] = state[:, 1] * (1 - keep) + state[:, 0] * (1 - lose)
                state = new
            runs = state.sum(axis=1)
            part = both[(both.half == score) & (both.started == started)]
            table.append({"halftime_score": f"{score}-{12 - score}", "second_half_side": side, "maps": len(part), "counted_pct": round(100 * part.win.mean(), 1),
                          "coin_model_pct": round(100 * (coin[need:].sum() + coin[need - 1] / 2), 1), "run_model_pct": round(100 * (runs[need:].sum() + runs[need - 1] / 2), 1)})
    return table


def score_states(maps):
    """Every score after rounds 12 to 23 with the leader on 9 to 12 rounds. The split by last three rounds needs all three after halftime."""
    seen = []
    for match, won, win in zip(maps.match_id, maps.won, maps.win):
        for n in range(12, min(len(won), 24)):
            a = int(won[:n].sum())
            if a == n - a or max(a, n - a) < 9:
                continue
            ours = won if a < n - a else ~won              # from the point of view of the trailing team
            streak = "" if n < 15 else "won by the trailing team" if ours[n - 3:n].all() else "other"
            seen.append((match, max(a, n - a), min(a, n - a), "T" if a < n - a else "CT", streak, win == (a < n - a), ours[n]))
    return pd.DataFrame(seen, columns=["match_id", "leader", "trailing", "side", "last", "win", "next"])


def streak_gain(maps):
    """How many points more often a trailing team wins after three rounds in a row, at the same score and on the same side.
    Comparisons are weighted by the number of maps with three rounds in a row: all of them, then by the gap in rounds."""
    seen = score_states(maps)
    seen = seen[seen["last"] != ""]
    cell = seen.groupby(["leader", "trailing", "side"]).ngroup().to_numpy()
    streak, win = (seen["last"] != "other").to_numpy().astype(int), seen.win.to_numpy().astype(float)
    _, match = np.unique(seen.match_id, return_inverse=True)
    key, size = 2 * cell + streak, 2 * (cell.max() + 1)
    large = (np.bincount(key, minlength=size).reshape(-1, 2) >= 100).all(axis=1)
    gap = (seen.leader - seen.trailing).groupby(cell).first().to_numpy()[large]
    parts = {"all": gap > 0, "gap of 1 or 2 rounds": gap <= 2, "gap of 3 or more rounds": gap >= 3}

    def gain(weight):
        n = np.bincount(key, weights=weight, minlength=size).reshape(-1, 2)[large]
        won = np.bincount(key, weights=weight * win, minlength=size).reshape(-1, 2)[large]
        diff = won[:, 1] / n[:, 1] - won[:, 0] / n[:, 0]
        return [100 * np.average(diff[part], weights=n[part, 1]) for part in parts.values()]

    rng, matches = np.random.default_rng(1), match.max() + 1
    draws = [gain(np.bincount(rng.integers(0, matches, matches), minlength=matches)[match].astype(float)) for _ in range(DRAWS[0])]
    low, high = np.percentile(draws, [2.5, 97.5], axis=0)
    return {name: {"comparisons": int(part.sum()), "points": round(float(point), 1), "ci95_low": round(float(a), 1), "ci95_high": round(float(b), 1)}
            for (name, part), point, a, b in zip(parts.items(), gain(np.ones(len(seen))), low, high)}


def score_table(maps):
    seen = score_states(maps)
    table = []
    for (leader, trailing), part in seen.groupby(["leader", "trailing"]):
        for side in ("any", "CT", "T"):
            for last in ("any", "won by the trailing team", "other"):
                cell = part[((part.side == side) | (side == "any")) & ((part["last"] == last) | (last == "any"))]
                if len(cell) >= 100:
                    table.append({"leader_rounds": leader, "trailing_rounds": trailing, "trailing_side": side, "last_three_rounds": last, "maps": len(cell),
                                  "trailing_won": int(cell.win.sum()), **rate(cell, "win"), "won_next_round_pct": round(100 * cell.next.mean(), 1)})
    return table


def largest_deficits(maps):
    """Largest number of rounds each team was behind: the team that began as CT, and the other one."""
    margin = [np.cumsum(np.where(w, 1, -1)) for w in maps.won]
    return np.array([max(0, -m.min()) for m in margin]), np.array([max(0, m.max()) for m in margin])


def comeback_table(maps):
    a, b = largest_deficits(maps)
    table = []
    for k in range(1, 12):
        won = int(((a >= k) & maps.win).sum() + ((b >= k) & ~maps.win).sum())
        behind = int((a >= k).sum() + (b >= k).sum())
        table.append({"deficit_at_least": k, "maps_won_from_behind": won, "share_of_all_maps_pct": round(100 * won / len(maps), 2),
                      "teams_that_were_so_far_behind": behind, "won_by_them_pct": round(100 * won / behind, 1)})
    return table


def overtime_table(maps):
    a, b = largest_deficits(maps.assign(won=[w[:24] for w in maps.won]))
    extra, table = (maps.rounds > 24).to_numpy(), []
    for k in (2, 4, 6):
        one = extra & ((a >= k) != (b >= k))               # exactly one of the teams had been that far behind
        part = maps[one].assign(back=(maps.win.to_numpy() == (a >= k))[one])
        table.append({"situation": f"had been at least {k} rounds behind", "maps": len(part), **rate(part, "back")})
    part = maps[extra]
    part = part.assign(last=[w[23] for w in part.won] == part.win)
    return table + [{"situation": "won round 24", "maps": len(part), **rate(part, "last")}]


def main():
    rounds, recordings = load(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "cs2rb_data")
    maps = rebuild(rounds)

    side = [{"map": name, "maps": len(part), "rounds": int(part.rounds.sum()), **share(part.ct_rounds, part.rounds, part.match_id)} for name, part in maps.groupby("map")]
    side.sort(key=lambda r: -r["share_pct"])
    side.append({"map": "All", "maps": len(maps), "rounds": int(maps.rounds.sum()), **share(maps.ct_rounds, maps.rounds, maps.match_id)})
    pd.DataFrame(side).to_csv(HERE / "cs2_side_balance.csv", index=False, lineterminator="\n")

    pistol, half = pistol_table(maps), halftime_table(maps)
    pd.DataFrame(pistol).to_csv(HERE / "cs2_pistol_rounds.csv", index=False, lineterminator="\n")
    pd.DataFrame(half).to_csv(HERE / "cs2_halftime_scores.csv", index=False, lineterminator="\n")

    extra = {"cs2_comeback_by_map.csv": by_map_table, "cs2_comeback_models.csv": model_table, "cs2_score_win_rates.csv": score_table,
             "cs2_comebacks.csv": comeback_table, "cs2_overtime.csv": overtime_table}
    extra = {name: (build, build(maps)) for name, build in extra.items()}
    for name, (_, table) in extra.items():
        pd.DataFrame(table).to_csv(HERE / name, index=False, lineterminator="\n")

    starter, gain = rate(maps, "win"), streak_gain(maps)
    DRAWS[0] = 10
    reverse = rebuild(rounds, reverse_overtime=True)
    change = {name: round(max(abs(a["share_pct"] - b["share_pct"]) for a, b in zip(table, again)), 1)
              for name, table, again in (("pistol table", pistol, pistol_table(reverse)), ("halftime table", half, halftime_table(reverse)),
                                         *((key, extra[name][1], extra[name][0](reverse)) for key, name in (
                                             ("map table", "cs2_comeback_by_map.csv"), ("score table", "cs2_score_win_rates.csv"), ("overtime table", "cs2_overtime.csv"))))}
    summary = {"source": "CS2RB by William Bishop, CC BY 4.0, https://doi.org/10.5281/zenodo.22970588", "period": ["2026-01-22", "2026-09-25"],
               "recordings_in_source": int(recordings), "maps_kept": len(maps), "matches": int(maps.match_id.nunique()), "rounds": int(maps.rounds.sum()),
               "overtime_share_pct": round(100 * float((maps.rounds > 24).mean()), 1), "ct_starter_wins_map": starter,
               "rounds_won_by_the_winner_of_the_previous_round_of_the_half_pct": round(repeats(maps)[1], 1),
               "gain_of_a_trailing_team_after_three_rounds_in_a_row": gain,
               "largest_change_if_overtime_sides_were_reversed_points": change}
    (HERE / "cs2_round_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(summary, indent=1) + "\n")


if __name__ == "__main__":
    main()
