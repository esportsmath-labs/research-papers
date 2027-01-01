#!/usr/bin/env python3
"""Checks that the published tables of the CS2 and Dota 2 study agree with each other.

Needs only the Python standard library. It does not prove that the source data are right:
to repeat the calculation from the source, run cs2_round_study.py and dota2_gold_lead_study.py.
"""
import csv
import json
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

    for r in gold:
        check(close(100 * int(r["leader_won"]) / int(r["matches"]), r["win_rate_pct"]), f"gold lead {r}")
        check(float(r["ci95_low_pct"]) <= float(r["win_rate_pct"]) <= float(r["ci95_high_pct"]), f"interval {r}")
        check(int(r["matches"]) <= dota["matches" if r["sample"] == "all" else "top_event_matches"], f"sample {r}")
    for r in comebacks:
        check(close(100 * int(r["matches_won_from_behind"]) / dota["matches"], r["share_of_all_matches_pct"]), f"comeback {r}")
    check(sum(dota["matches_by_year"].values()) == dota["matches"], "Dota 2 matches by year")
    for a, b in zip(kills, kills[1:]):
        if a["player_average_from"] == b["player_average_from"]:
            check(all(float(a[c]) >= float(b[c]) for c in ("observed_pct", "poisson_pct", "negative_binomial_pct")), f"kills {b}")
    sys.stdout.write(f"OK: {len(side) + len(pistol) + len(half)} CS2 rows and {len(gold) + len(comebacks) + len(kills)} Dota 2 rows agree\n")


if __name__ == "__main__":
    main()
