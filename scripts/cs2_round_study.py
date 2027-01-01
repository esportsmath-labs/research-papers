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
    cs2_round_summary.json      sample description and headline numbers
"""
import json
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
                         "win": a > len(won) - a, "half": sum(won[:12]), "p1": won[0], "p2": won[12], "r2": won[1]})
    return pd.DataFrame(maps)


def share(top, bottom, cluster, seed=1, draws=2000):
    """Share in percent with a 95% bootstrap interval that resamples whole matches."""
    _, group = np.unique(np.asarray(cluster), return_inverse=True)
    x, n = np.bincount(group, weights=np.asarray(top, float)), np.bincount(group, weights=np.asarray(bottom, float))
    rng = np.random.default_rng(seed)
    rates = [x[pick].sum() / n[pick].sum() for pick in (rng.integers(0, len(n), len(n)) for _ in range(draws))]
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

    reverse = rebuild(rounds, reverse_overtime=True)
    change = {name: round(max(abs(a["share_pct"] - b["share_pct"]) for a, b in zip(table, again)), 1)
              for name, table, again in (("pistol table", pistol, pistol_table(reverse)), ("halftime table", half, halftime_table(reverse)))}
    summary = {"source": "CS2RB by William Bishop, CC BY 4.0, https://doi.org/10.5281/zenodo.22970588", "period": ["2026-01-22", "2026-09-25"],
               "recordings_in_source": int(recordings), "maps_kept": len(maps), "matches": int(maps.match_id.nunique()), "rounds": int(maps.rounds.sum()),
               "overtime_share_pct": round(100 * float((maps.rounds > 24).mean()), 1), "ct_starter_wins_map": share(maps.win, np.ones(len(maps)), maps.match_id),
               "largest_change_if_overtime_sides_were_reversed_points": change}
    (HERE / "cs2_round_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(summary, indent=1) + "\n")


if __name__ == "__main__":
    main()
