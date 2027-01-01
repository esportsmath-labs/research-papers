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
    cs2_pistol_effect_by_round.csv   rounds 2 to 13 of the team that won round 1, and map wins of each round's winner
    cs2_pistol_starts.csv       the first three rounds and the map, for the team that won round 1, by its side
    cs2_pistol_losers.csv       next rounds of the team that lost round 1, with and without a bomb plant
    cs2_pistol_by_map.csv       pistol rounds, round 2 and 3-0 starts by map and side
    cs2_second_pistol_by_score.csv   map wins by halftime score, second-half side and second pistol round
    cs2_sides_by_map.csv        CT rounds of each half, halftime leads and map wins of the team that began as T, by map
    cs2_halftime_tie_by_map.csv map wins from 6-6 of the team that moves to CT, and what the side alone would give
    cs2_side_by_round.csv       share of each round won by CT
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
    rounds = pd.concat([pd.read_parquet(folder / name).assign(late=late) for late, name in enumerate(list(FILES)[:2])], ignore_index=True)
    flags = pd.read_parquet(folder / "evidence_quality_flags.parquet")[key + ["knife_round", "duplicate_copy"]]
    rounds = rounds.merge(flags, on=key, how="left", validate="one_to_one")
    drop = rounds[["knife_round", "duplicate_copy"]].astype("boolean").fillna(False).any(axis=1)
    rounds["knife"] = rounds.demo_id.isin(rounds.demo_id[rounds.knife_round.astype("boolean").fillna(False)])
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
                         "win": a > len(won) - a, "half": sum(won[:12]), "p1": won[0], "p2": won[12], "r2": won[1], "won": np.array(won),
                         "defused": part.win_reason.iloc[0] == "bomb_defused", "knife": bool(part.knife.iloc[0]), "late": bool(part.late.iloc[0])})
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


def pistol_winners(maps):
    """Every map from the point of view of the team that won round 1: did it win round n, how many of the first 12, and the map."""
    same = np.array([w[:13] == w[0] for w in maps.won])
    frame = pd.DataFrame(same, columns=[f"r{n}" for n in range(1, 14)])
    return frame.assign(match_id=maps.match_id, map=maps["map"], side=np.where(maps.p1, "CT", "T"), defused=maps.defused, half=same[:, :12].sum(axis=1), win=maps.win == maps.p1)


def round_table(maps):
    """Rounds 1 to 13 are played on every map, so no round is missing because the map was already over."""
    view, table = pistol_winners(maps), []
    for n in range(1, 14):
        again, final = rate(view, f"r{n}"), share(view[f"r{n}"] == view.win, np.ones(len(view)), view.match_id)
        table.append({"round": n, "maps": len(view), **{f"won_by_the_pistol_winner_{k}": v for k, v in again.items()}, **{f"map_won_by_the_round_winner_{k}": v for k, v in final.items()}})
    return table


def start_table(maps):
    """The first rounds of a map, from the point of view of the team that won the pistol round."""
    v = pistol_winners(maps)
    starts = (("1-0", "", v.r1), ("2-0", "", v.r2), ("1-1", "", ~v.r2), ("3-0", "", v.r2 & v.r3), ("2-1", "lost round 3", v.r2 & ~v.r3), ("2-1", "lost round 2", ~v.r2 & v.r3), ("1-2", "", ~v.r2 & ~v.r3))
    return [{"pistol_side": side, "score": score, "detail": detail, "maps": int((part & here).sum()), "share_of_maps_pct": round(100 * part[here].mean(), 1),
             "first_half_rounds": round(v[part & here].half.mean(), 2), **rate(v[part & here], "win")}
            for side, here in (("any", v.r1), ("CT", v.side == "CT"), ("T", v.side == "T")) for score, detail, part in starts]


def pistol_losers(maps):
    """The team that lost round 1. T lose a round after a plant only by a defusal, so the ending shows whether they had planted."""
    v = pistol_winners(maps)
    lost = pd.DataFrame({f"r{n}": ~v[f"r{n}"] for n in range(1, 14)}).assign(match_id=v.match_id, half=12 - v.half, win=~v.win)
    return (("T after a plant", lost[(v.side == "CT") & v.defused]), ("T without a plant", lost[(v.side == "CT") & ~v.defused]), ("CT", lost[v.side == "T"]))


def loser_table(maps):
    return [{"lost_the_pistol_round_as": label, "maps": len(part), **{f"won_round_{n}_pct": rate(part, f"r{n}")["share_pct"] for n in (2, 3, 4, 5)},
             "won_round_3_after_losing_round_2_pct": rate(part[~part.r2], "r3")["share_pct"], "won_the_second_pistol_round_pct": rate(part, "r13")["share_pct"],
             "first_half_rounds": round(part.half.mean(), 2), **rate(part, "win")} for label, part in pistol_losers(maps)]


def plant_gain(maps):
    """Lost pistol rounds of T with a plant minus those without one: points of map wins and rounds of the first half."""
    (_, plant), (_, none), _ = pistol_losers(maps)
    ids = np.unique(maps.match_id)
    parts = [(np.searchsorted(ids, part.match_id), part) for part in (plant, none)]
    sums = {name: [np.bincount(at, weights=np.asarray(part[name], float), minlength=len(ids)) for at, part in parts] for name in ("win", "half")}
    size, rng = [np.bincount(at, minlength=len(ids)).astype(float) for at, _ in parts], np.random.default_rng(1)
    picks = [np.ones(len(ids))] + [np.bincount(rng.integers(0, len(ids), len(ids)), minlength=len(ids)) for _ in range(DRAWS[0])]
    result = {}
    for name, scale, digits in (("win", 100, 1), ("half", 1, 2)):
        gain = [scale * (w @ sums[name][0] / (w @ size[0]) - w @ sums[name][1] / (w @ size[1])) for w in picks]
        result["points_of_map_wins" if name == "win" else "first_half_rounds"] = [round(float(x), digits) for x in (gain[0], *np.percentile(gain[1:], [2.5, 97.5]))]
    return result


def second_pistol_table(maps):
    both, table = both_teams(maps), []
    for side, sided in (("any", both), ("CT", both[both.started == "T"]), ("T", both[both.started == "CT"])):
        for score in range(3, 10):
            part = sided[sided.half == score]
            for label, rest in (("won", part[part.p2]), ("lost", part[~part.p2])):
                table.append({"second_half_side": side, "halftime_score": f"{score}-{12 - score}", "second_pistol_round": label, "maps": len(rest), **rate(rest, "win")})
    return table


def pistol_map_table(maps):
    v, table = pistol_winners(maps).assign(three=lambda x: x.r2 & x.r3), []
    for name, part in [*v.groupby("map"), ("All", v)]:
        for side in ("CT", "T"):
            won = part[part.side == side]
            table.append({"map": name, "pistol_side": side, "maps": len(won), "pistol_rounds_won_pct": round(100 * len(won) / len(part), 1), "won_round_2_pct": rate(won, "r2")["share_pct"],
                          **{f"three_nil_{k}": x for k, x in rate(won, "three").items()}})
    return table


def map_length(maps):
    both = maps.p1 == maps.p2
    return {label: {"maps": len(n), "average_rounds": round(float(n.mean()), 1), "overtime_pct": round(100 * float((n > 24).mean()), 1), "at_least_22_rounds_pct": round(100 * float((n >= 22).mean()), 1)}
            for label, n in (("one team won both pistol rounds", maps.rounds[both]), ("one pistol round each", maps.rounds[~both]))}


def ct_by_half(maps):
    """Rounds won by CT in each half of regulation and rounds played in them. The half a team begins on the stronger side can hide or
    exaggerate its strength, so the plain average of the two halves is the cleanest measure of the side itself."""
    second = [w[12:24] for w in maps.won]
    return maps.assign(ct1=maps.half, n1=12, ct2=[int((~w).sum()) for w in second], n2=[len(w) for w in second])


def side_alone(part):
    return (part.ct1.sum() / part.n1.sum() + part.ct2.sum() / part.n2.sum()) / 2


def sides_table(maps):
    v, table = ct_by_half(maps), []
    for name, part in [*v.groupby("map"), ("All", v)]:
        both = lambda p: round(100 * (p.ct1.sum() + p.ct2.sum()) / (p.n1.sum() + p.n2.sum()), 1) if len(p) else ""
        table.append({"map": name, "maps": len(part), "ct_both_halves_average_pct": round(100 * side_alone(part), 1),
                      **{f"ct_first_half_{k}": x for k, x in share(part.ct1, part.n1, part.match_id).items()}, **{f"ct_second_half_{k}": x for k, x in share(part.ct2, part.n2, part.match_id).items()},
                      "ct_first_half_rounds": round(float(part.ct1.mean()), 2), "ct_ahead_at_halftime_pct": round(100 * float((part.ct1 > 6).mean()), 1), "level_at_halftime_pct": round(100 * float((part.ct1 == 6).mean()), 1),
                      "t_ahead_at_halftime_pct": round(100 * float((part.ct1 < 6).mean()), 1), "ct_8_or_more_pct": round(100 * float((part.ct1 >= 8).mean()), 1), "t_8_or_more_pct": round(100 * float((part.ct1 <= 4).mean()), 1),
                      "ct_to_18_august_pct": both(part[~part.late]), "ct_from_19_august_pct": both(part[part.late]), "maps_from_19_august": int(part.late.sum()),
                      **rate(part.assign(other=~part.win), "other")})
    return table


def tie_table(maps):
    """6-6 at halftime, for the team that moves to CT. The model has equal teams, independent rounds and an even overtime."""
    v, table = ct_by_half(maps), []
    for name, part in v.groupby("map"):
        p, tie = side_alone(part), part[part.half == 6]
        chance = [math.comb(12, k) * p ** k * (1 - p) ** (12 - k) for k in range(13)]
        table.append({"map": name, "maps": len(tie), **rate(tie.assign(other=~tie.win), "other"), "side_alone_pct": round(100 * (sum(chance[7:]) + chance[6] / 2), 1)})
    tie = v[v.half == 6]
    return table + [{"map": "All", "maps": len(tie), **rate(tie.assign(other=~tie.win), "other"), "side_alone_pct": round(float(np.average([r["side_alone_pct"] for r in table], weights=[r["maps"] for r in table])), 1)}]


def side_by_round(maps):
    """Overtime rounds use the side recorded in the source, so no assumption about overtime is needed."""
    ct = [np.where(np.arange(1, 25)[:len(w[:24])] <= 12, w[:24], ~w[:24]) for w in maps.won]
    table = []
    for label, low, high in [*((str(n), n, n) for n in range(1, 25)), ("1-3", 1, 3), ("4-12", 4, 12), ("13-15", 13, 15), ("16-24", 16, 24)]:
        part = [c[low - 1:high] for c in ct]
        table.append({"round": label, "rounds": sum(map(len, part)), **share([c.sum() for c in part], [len(c) for c in part], maps.match_id)})
    extra = maps[maps.rounds > 24]
    top = extra.ct_rounds - [int(c.sum()) for c, n in zip(ct, maps.rounds) if n > 24]
    return table + [{"round": "overtime", "rounds": int((extra.rounds - 24).sum()), **share(top, extra.rounds - 24, extra.match_id)}]


def knife_effect(maps):
    """Map wins of the team that began as CT, with and without a knife round in the recording. Unmarked knife rounds can remain among the others."""
    ids = np.unique(maps.match_id)
    at, rng = np.searchsorted(ids, maps.match_id), np.random.default_rng(1)
    knife, win = maps.knife.to_numpy(), maps.win.to_numpy().astype(float)
    gain = [100 * (np.average(win[knife], weights=w[knife]) - np.average(win[~knife], weights=w[~knife]))
            for w in [np.ones(len(maps))] + [np.bincount(rng.integers(0, len(ids), len(ids)), minlength=len(ids))[at] for _ in range(DRAWS[0])]]
    return {"with a knife round": {"maps": int(knife.sum()), **rate(maps[maps.knife], "win")}, "no knife round recorded": {"maps": int((~knife).sum()), **rate(maps[~maps.knife], "win")},
            "difference_points_with_ci95": [round(float(x), 1) for x in (gain[0], *np.percentile(gain[1:], [2.5, 97.5]))]}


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
             "cs2_comebacks.csv": comeback_table, "cs2_overtime.csv": overtime_table, "cs2_pistol_effect_by_round.csv": round_table, "cs2_pistol_starts.csv": start_table,
             "cs2_pistol_losers.csv": loser_table, "cs2_second_pistol_by_score.csv": second_pistol_table, "cs2_pistol_by_map.csv": pistol_map_table,
             "cs2_sides_by_map.csv": sides_table, "cs2_halftime_tie_by_map.csv": tie_table, "cs2_side_by_round.csv": side_by_round}
    extra = {name: (build, build(maps)) for name, build in extra.items()}
    for name, (_, table) in extra.items():
        pd.DataFrame(table).to_csv(HERE / name, index=False, lineterminator="\n")

    starter, gain, plant, knife = rate(maps, "win"), streak_gain(maps), plant_gain(maps), knife_effect(maps)
    DRAWS[0] = 10
    reverse = rebuild(rounds, reverse_overtime=True)
    value = lambda row: row.get("share_pct", row.get("map_won_by_the_round_winner_share_pct"))
    change = {name: round(max(abs(value(a) - value(b)) for a, b in zip(table, again)), 1)
              for name, table, again in (("pistol table", pistol, pistol_table(reverse)), ("halftime table", half, halftime_table(reverse)),
                                         *((key, extra[name][1], extra[name][0](reverse)) for key, name in (
                                             ("map table", "cs2_comeback_by_map.csv"), ("score table", "cs2_score_win_rates.csv"), ("overtime table", "cs2_overtime.csv"), ("start table", "cs2_pistol_starts.csv"),
                                             ("loser table", "cs2_pistol_losers.csv"), ("second pistol table", "cs2_second_pistol_by_score.csv"), ("round table", "cs2_pistol_effect_by_round.csv"), ("sides table", "cs2_sides_by_map.csv"), ("halftime tie table", "cs2_halftime_tie_by_map.csv"))))}
    summary = {"source": "CS2RB by William Bishop, CC BY 4.0, https://doi.org/10.5281/zenodo.22970588", "period": ["2026-01-22", "2026-09-25"],
               "recordings_in_source": int(recordings), "maps_kept": len(maps), "matches": int(maps.match_id.nunique()), "rounds": int(maps.rounds.sum()),
               "overtime_share_pct": round(100 * float((maps.rounds > 24).mean()), 1), "ct_starter_wins_map": starter, "ct_starter_wins_map_by_knife_round": knife,
               "rounds_won_by_the_winner_of_the_previous_round_of_the_half_pct": round(repeats(maps)[1], 1),
               "gain_of_a_trailing_team_after_three_rounds_in_a_row": gain,
               "gain_of_T_from_a_plant_in_a_lost_pistol_round_with_ci95": plant, "map_length_by_pistol_rounds": map_length(maps),
               "largest_change_if_overtime_sides_were_reversed_points": change}
    (HERE / "cs2_round_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(summary, indent=1) + "\n")


if __name__ == "__main__":
    main()
