#!/usr/bin/env python3
"""Checks that the published tables of the CS2 and Dota 2 study agree with each other.

Needs only the Python standard library. It does not prove that the source data are right:
to repeat the calculation from the source, run cs2_round_study.py and dota2_gold_lead_study.py.
"""
import csv
import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE if (HERE / "cs2_side_balance.csv").exists() else HERE.parent / "data"


def rows(name):
    with open(DATA / name, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def check(condition, message):
    if not condition:
        sys.exit(f"FAIL: {message}")


def close(a, b, tolerance=0.051):
    return abs(float(a) - float(b)) <= tolerance


def main():
    cs2 = json.loads((DATA / "cs2_round_summary.json").read_text(encoding="utf-8"))
    dota = json.loads((DATA / "dota2_gold_lead_summary.json").read_text(encoding="utf-8"))
    side, pistol, half = rows("cs2_side_balance.csv"), rows("cs2_pistol_rounds.csv"), rows("cs2_halftime_scores.csv")
    gold, comebacks, kills = rows("dota2_gold_lead_win_rates.csv"), rows("dota2_comebacks.csv"), rows("dota2_kill_dispersion.csv")
    curve, yearly = rows("dota2_gold_lead_curve.csv"), rows("dota2_gold_lead_by_year.csv")
    trend, share = rows("dota2_gold_lead_trend.csv"), rows("dota2_gold_share_win_rates.csv")

    for r in side + pistol + half:
        check(float(r["ci95_low_pct"]) <= float(r["share_pct"]) <= float(r["ci95_high_pct"]), f"interval {r}")
    for column in ("maps", "rounds"):
        check(sum(int(r[column]) for r in side[:-1]) == int(side[-1][column]), f"side balance {column}")
    check(int(side[-1]["maps"]) == cs2["maps_kept"] and int(side[-1]["rounds"]) == cs2["rounds"], "CS2 sample size")
    both, first, second = pistol[:3]
    check(first["maps"] == second["maps"] and close(float(first["share_pct"]) + float(second["share_pct"]), 100, 0.11), "split pistol rounds")
    check(int(both["maps"]) + int(first["maps"]) == cs2["maps_kept"], "pistol rounds cover every map")
    score = {(r["halftime_score"], r["second_half_side"]): r for r in half}
    check(close(float(score["6-6", "CT"]["share_pct"]) + float(score["6-6", "T"]["share_pct"]), 100, 0.11), "6-6 halves")
    for s in ("5-7", "4-8", "3-9", "2-10 or worse"):
        check(int(score[s, "CT"]["maps"]) + int(score[s, "T"]["maps"]) == int(score[s, "any"]["maps"]), f"halftime {s}")
    check(sum(int(r["maps"]) for (s, side_), r in score.items() if side_ == "any") + int(score["6-6", "CT"]["maps"]) == cs2["maps_kept"], "halftime scores cover every map")

    by_map, models = rows("cs2_comeback_by_map.csv"), rows("cs2_comeback_models.csv")
    states, behind, overtime = rows("cs2_score_win_rates.csv"), rows("cs2_comebacks.csv"), rows("cs2_overtime.csv")
    for r in by_map + states + overtime:
        check(float(r["ci95_low_pct"]) <= float(r["share_pct"]) <= float(r["ci95_high_pct"]), f"interval {r}")
    for m in models:
        whole = score[m["halftime_score"], m["second_half_side"]]
        parts = [r for r in by_map if (r["halftime_score"], r["second_half_side"]) == (m["halftime_score"], m["second_half_side"])]
        check(sum(int(r["maps"]) for r in parts) == int(whole["maps"]) == int(m["maps"]), f"maps add up {m}")
        check(close(sum(int(r["maps"]) * float(r["share_pct"]) for r in parts) / int(whole["maps"]), whole["share_pct"], 0.11), f"comebacks add up {m}")
        check(close(m["counted_pct"], whole["share_pct"]), f"model table {m}")
    cell = {(r["leader_rounds"], r["trailing_rounds"], r["trailing_side"], r["last_three_rounds"]): r for r in states}
    for (a, b, side_, last), r in cell.items():
        check(close(100 * int(r["trailing_won"]) / int(r["maps"]), r["share_pct"]), f"score {r}")
        split = [cell.get((a, b, s, "any")) for s in ("CT", "T")]
        if side_ == last == "any" and all(split):
            check(sum(int(x["maps"]) for x in split) == int(r["maps"]), f"sides add up {r}")
    for side_ in ("any", "CT", "T"):
        check(cell["9", "3", side_, "any"]["maps"] == score["3-9", side_]["maps"] and close(cell["9", "3", side_, "any"]["share_pct"], score["3-9", side_]["share_pct"]), "9-3 is a halftime score")
    for r in behind:
        check(close(100 * int(r["maps_won_from_behind"]) / cs2["maps_kept"], r["share_of_all_maps_pct"], 0.006), f"CS2 comeback {r}")
        check(close(100 * int(r["maps_won_from_behind"]) / int(r["teams_that_were_so_far_behind"]), r["won_by_them_pct"]), f"CS2 comeback {r}")
    check(close(100 * int(overtime[-1]["maps"]) / cs2["maps_kept"], cs2["overtime_share_pct"]), "overtime maps")

    effect, starts, losers = rows("cs2_pistol_effect_by_round.csv"), rows("cs2_pistol_starts.csv"), rows("cs2_pistol_losers.csv")
    second_pistol, pistol_maps = rows("cs2_second_pistol_by_score.csv"), rows("cs2_pistol_by_map.csv")
    for r in starts + losers + second_pistol:
        check(float(r["ci95_low_pct"]) <= float(r["share_pct"]) <= float(r["ci95_high_pct"]), f"interval {r}")
    average = lambda part, column: sum(int(r["maps"]) * float(r[column]) for r in part) / sum(int(r["maps"]) for r in part)
    won_2, won_map = pistol[3]["share_pct"], pistol[4]["share_pct"]
    check(close(effect[1]["won_by_the_pistol_winner_share_pct"], won_2) and close(effect[0]["map_won_by_the_round_winner_share_pct"], won_map), "effect by round")
    check(close(effect[12]["won_by_the_pistol_winner_share_pct"], 100 * int(both["maps"]) / cs2["maps_kept"]), "both pistol rounds")
    for block in (starts[:7], starts[7:14], starts[14:]):
        for whole, parts in ((block[0], block[1:3]), (block[1], block[3:5]), (block[2], block[5:7])):
            check(sum(int(r["maps"]) for r in parts) == int(whole["maps"]), f"starts add up {whole}")
            check(close(average(parts, "share_pct"), whole["share_pct"], 0.11), f"map wins of starts add up {whole}")
    for whole, *parts in zip(starts[:7], starts[7:14], starts[14:]):
        check(sum(int(r["maps"]) for r in parts) == int(whole["maps"]) and close(average(parts, "share_pct"), whole["share_pct"], 0.11), f"sides of a start add up {whole}")
    check(close(average(losers, "won_round_2_pct"), 100 - float(won_2), 0.11) and close(average(losers, "share_pct"), 100 - float(won_map), 0.11), "losers of the pistol round")
    chance = {(r["second_half_side"], r["halftime_score"], r["second_pistol_round"]): r for r in second_pistol}
    for k in range(3, 10):
        for side_, other in (("any", "any"), ("CT", "T"), ("T", "CT")):
            a, b = chance[side_, f"{k}-{12 - k}", "won"], chance[other, f"{12 - k}-{k}", "lost"]
            check(a["maps"] == b["maps"] and close(float(a["share_pct"]) + float(b["share_pct"]), 100, 0.11), f"second pistol round at {k}-{12 - k} {side_}")
    for label in ("won", "lost"):
        check(close(chance["CT", "4-8", label]["share_pct"], score["4-8", f"CT and {label} the second pistol round"]["share_pct"]), "4-8 before a CT half")
    for side_ in ("CT", "T"):
        *parts, whole = [r for r in pistol_maps if r["pistol_side"] == side_]
        check(sum(int(r["maps"]) for r in parts) == int(whole["maps"]), f"pistol rounds by map {side_}")
        check(close(average(parts, "three_nil_share_pct"), whole["three_nil_share_pct"], 0.11), f"3-0 starts by map {side_}")

    for r in gold:
        check(close(100 * int(r["leader_won"]) / int(r["matches"]), r["win_rate_pct"]), f"gold lead {r}")
        check(float(r["ci95_low_pct"]) <= float(r["win_rate_pct"]) <= float(r["ci95_high_pct"]), f"interval {r}")
        check(int(r["matches"]) <= dota["matches" if r["sample"] == "all" else "top_event_matches"], f"sample {r}")
    for r in trend + share + yearly:
        check(close(100 * int(r["leader_won"]) / int(r["matches"]), r["win_rate_pct"]), f"win rate {r}")
        check(float(r["ci95_low_pct"]) <= float(r["win_rate_pct"]) <= float(r["ci95_high_pct"]), f"interval {r}")
    counted = {(r["minute"], r["lead_from"]): r for r in gold if r["sample"] == "all"}
    for r in trend:
        check(int(r["matches"]) < int(counted[r["minute"], r["lead_from"]]["matches"]), f"trend is part of the whole {r}")
    for (minute, lead), r in counted.items():
        parts = [int(y["matches"]) for y in yearly if (y["minute"], y["lead_from"]) == (minute, lead)]
        check(sum(parts) <= int(r["matches"]) < sum(parts) + 100 * (3 - len(parts)) + 1, f"years add up {r}")
    for r in curve:
        scale = int(r["scale_gold"])
        check(close(r["lead_for_75_pct"], scale * math.log(3), 1.1) and close(r["lead_for_90_pct"], scale * math.log(9), 1.6), f"curve {r}")
        check(close(r["win_pct_at_10000"], 100 / (1 + math.exp(-10000 / scale))), f"curve at 10,000 {r}")
        for b in (b for (minute, _), b in counted.items() if minute == r["minute"] and b["lead_to"]):
            low, high = (100 / (1 + math.exp(-int(b[side_]) / scale)) for side_ in ("lead_from", "lead_to"))
            check(low - 1 <= float(b["ci95_high_pct"]) and float(b["ci95_low_pct"]) <= high + 1, f"curve against the count {r['minute']} {b}")
    for r in comebacks:
        check(close(100 * int(r["matches_won_from_behind"]) / dota["matches"], r["share_of_all_matches_pct"]), f"comeback {r}")
    check(sum(dota["matches_by_year"].values()) == dota["matches"], "Dota 2 matches by year")
    for a, b in zip(kills, kills[1:]):
        if a["player_average_from"] == b["player_average_from"]:
            check(all(float(a[c]) >= float(b[c]) for c in ("observed_pct", "poisson_pct", "negative_binomial_pct")), f"kills {b}")
    sys.stdout.write(f"OK: {len(side) + len(pistol) + len(half) + len(by_map) + len(models) + len(states) + len(behind) + len(overtime) + len(effect) + len(starts) + len(losers) + len(second_pistol) + len(pistol_maps)} CS2 rows and {len(gold) + len(curve) + len(yearly) + len(trend) + len(share) + len(comebacks) + len(kills)} Dota 2 rows agree\n")


if __name__ == "__main__":
    main()
