"""Gold leads, comebacks and kill counts in professional Dota 2, from the public OpenDota API.

Usage:
    python dota2_gold_lead_study.py            # download the matches (about 17 minutes) and compute
    python dota2_gold_lead_study.py --cached   # recompute from an earlier download

Requires Python 3.9+ and numpy. No API key is needed.

Sample: every match OpenDota holds from leagues it tags "premium" or "professional",
started from 2024-01-01 to 2026-11-30 UTC, with a parsed minute-by-minute gold series.
"radiant_gold_adv" is the difference in total gold EARNED by the two teams at each full
minute. It is not net worth: gold lost on death is not subtracted.

Output (next to this file):
    dota2_gold_lead_win_rates.csv   win rate of the leading team by minute and lead size
    dota2_gold_lead_curve.csv       one-parameter win curve per minute and the lead it needs for 75% and 90%
    dota2_gold_lead_by_year.csv     win rate of the leading team in 2024, 2025 and 2026 separately
    dota2_gold_lead_trend.csv       the same lead, growing against shrinking over the last five minutes
    dota2_gold_share_win_rates.csv  the lead as a share of the gold earned by both teams
    dota2_comebacks.csv             largest deficit the winner had at any full minute
    dota2_kill_dispersion.csv       kill counts against Poisson and negative binomial
    dota2_radiant_win_rates.csv     win rate of Radiant by year, at top events and by match length
    dota2_gold_lead_summary.json    sample description and headline numbers
"""
import csv
import json
import math
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE / "opendota_cache"
START, END = 1704067200, 1796083200  # 2024-01-01 and 2026-12-01, 00:00 UTC
MINUTES = (10, 15, 20, 25, 30, 35, 40, 45, 50)
BINS = ((0, 1000), (1000, 2500), (2500, 5000), (5000, 7500), (7500, 10000), (10000, 15000), (15000, 20000), (20000, None))
SHARES = ((0, 1), (1, 2.5), (2.5, 5), (5, 7.5), (7.5, 10), (10, 15), (15, None))  # lead in % of the gold of both teams
GOLD_PER_MINUTE = 400  # rule of thumb checked in the curve table: a lead of 400 gold for every minute played
DEFICITS = (1000, 2500, 5000, 7500, 10000, 15000, 20000)
MIN_PLAYER_MATCHES = 100
TOP_EVENTS = ("dreamleague", "esl one", "slam", "pgl wallachia", "riyadh masters", "esports world cup", "fissure")
SOURCE = ("from matches m join leagues l using (leagueid) where l.tier in ('premium', 'professional') "
          "and m.radiant_gold_adv is not null and m.radiant_win is not null")


def query(sql):
    url = "https://api.opendota.com/api/explorer?sql=" + urllib.parse.quote(sql)
    request = urllib.request.Request(url, headers={"User-Agent": "dota2-gold-lead-study/1.0"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                answer = json.load(response)
            if answer.get("err"):
                raise RuntimeError(answer["err"])
            return answer["rows"]
        except urllib.error.HTTPError as error:
            slow = error.code == 400 and b"timeout" in error.read()  # a cold query can exceed the server's time limit once
            if error.code != 429 and error.code < 500 and not slow:
                raise
            time.sleep(20 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError):  # no connection
            time.sleep(20 * (attempt + 1))
    raise RuntimeError("OpenDota did not answer")


def download():
    CACHE.mkdir(exist_ok=True)
    gold = ", ".join(f"m.radiant_gold_adv[{t + 1}] g{t}" for t in MINUTES)
    step, rows = 91 * 86400, []
    for low in range(START, END, step):
        rows += query(
            f"select m.match_id, m.series_id, l.tier, l.name league, m.start_time, m.duration, m.radiant_win::int win, {gold}, "
            "(select min(x) from unnest(m.radiant_gold_adv) x) gmin, (select max(x) from unnest(m.radiant_gold_adv) x) gmax "
            f"{SOURCE} and m.start_time >= {low} and m.start_time < {min(low + step, END)} order by m.match_id")
        time.sleep(11)  # one query counts as ten calls, and the free limit is 60 calls a minute
    (CACHE / "matches.json").write_text(json.dumps(rows), encoding="utf-8")
    period = f"and m.start_time >= {START} and m.start_time < {END}"
    kills = query(
        "with p as (select pm.account_id a, pm.kills k, floor(m.duration / 300.0) d from player_matches pm join matches m using (match_id) "
        f"join leagues l using (leagueid) where l.tier in ('premium', 'professional') and m.radiant_gold_adv is not null {period} "
        "and pm.account_id is not null and pm.kills is not null), "
        f"keep as (select a from p group by a having count(*) >= {MIN_PLAYER_MATCHES}) "
        "select dense_rank() over (order by a) player, d, k, count(*) n from p join keep using (a) group by a, d, k order by 1, 2, 3")
    (CACHE / "kills.json").write_text(json.dumps(kills), encoding="utf-8")
    download_totals()


def download_totals():
    """Gold earned by all ten players together at each minute, to express a lead as a share of it."""
    CACHE.mkdir(exist_ok=True)
    total = ", ".join(f"case when count(pm.gold_t[{t + 1}]) = 10 then sum(pm.gold_t[{t + 1}]) end t{t}" for t in MINUTES)
    step, rows = 15 * 86400, []
    for low in range(START, END, step):
        began = time.time()
        rows += query(f"select m.match_id, {total} {SOURCE.replace(' where ', ' join player_matches pm using (match_id) where ')} "
                      f"and m.start_time >= {low} and m.start_time < {min(low + step, END)} group by m.match_id order by m.match_id")
        time.sleep(max(0, 11 - (time.time() - began)))
    (CACHE / "totals.json").write_text(json.dumps(rows), encoding="utf-8")


def interval(won, series, seed=1, draws=2000):
    """95% bootstrap interval that resamples whole series, because games of one series are not independent."""
    _, group = np.unique(series, return_inverse=True)
    wins, size = np.bincount(group, weights=won), np.bincount(group)
    rng, rates = np.random.default_rng(seed), []
    for _ in range(draws):
        pick = rng.integers(0, len(size), len(size))
        rates.append(wins[pick].sum() / size[pick].sum())
    low, high = np.percentile(rates, [2.5, 97.5])
    if won.all():                 # resampling cannot show uncertainty at 100%, use the exact bound
        low = 0.025 ** (1 / len(won))
    return low, high


def gold_leads(rows, series, win, label):
    out = []
    for t in MINUTES:
        lead = np.array([np.nan if r[f"g{t}"] is None else r[f"g{t}"] for r in rows], dtype=float)
        leader_won = np.where(lead > 0, win, 1 - win)
        for low, high in BINS:
            size = np.abs(lead)
            mask = (size > 0) & (size >= low) & (size < (high or np.inf))
            n = int(mask.sum())
            if n < 100:
                continue
            ci = interval(leader_won[mask], series[mask])
            out.append({"sample": label, "minute": t, "lead_from": low, "lead_to": high or "", "matches": n,
                        "leader_won": int(leader_won[mask].sum()), "win_rate_pct": round(100 * leader_won[mask].mean(), 1),
                        "ci95_low_pct": round(100 * ci[0], 1), "ci95_high_pct": round(100 * ci[1], 1)})
    return out


def leader_view(rows, win, minute):
    """Size of the lead and whether the leader won, for matches still running at this minute and not level on gold."""
    lead = np.array([np.nan if r[f"g{minute}"] is None else r[f"g{minute}"] for r in rows], dtype=float)
    keep = np.isfinite(lead) & (lead != 0)
    return keep, np.abs(lead), np.where(lead > 0, win, 1 - win)


def fit_scale(lead, won, times=None, start=4000.0):
    """Scale s in P(leader wins) = 1 / (1 + exp(-lead / s)), maximum likelihood by Newton steps."""
    x, slope = lead / 1000, 1000 / start
    times = np.ones(len(x)) if times is None else times
    for _ in range(25):
        p = 1 / (1 + np.exp(-slope * x))
        step = (times * x * (won - p)).sum() / (times * x * x * p * (1 - p)).sum()
        slope += step
        if abs(step) < 1e-9:
            break
    return 1000 / slope


def rate_row(won, series, **columns):
    ci = interval(won, series)
    return {**columns, "matches": len(won), "leader_won": int(won.sum()), "win_rate_pct": round(100 * won.mean(), 1),
            "ci95_low_pct": round(100 * ci[0], 1), "ci95_high_pct": round(100 * ci[1], 1)}


def gold_curve(rows, series, win, draws=300):
    """One curve per minute; the interval resamples whole series."""
    out = []
    for t in MINUTES:
        keep, lead, won = leader_view(rows, win, t)
        lead, won = lead[keep], won[keep]
        _, group = np.unique(series[keep], return_inverse=True)
        scale, rng = fit_scale(lead, won), np.random.default_rng(1)
        sims = [fit_scale(lead, won, np.bincount(rng.integers(0, group.max() + 1, group.max() + 1), minlength=group.max() + 1)[group], scale) for _ in range(draws)]
        near = np.abs(lead / (GOLD_PER_MINUTE * t) - 1) <= 0.1
        row = rate_row(won[near], series[keep][near])
        out.append({"minute": t, "matches": int(keep.sum()), "scale_gold": round(scale), "scale_ci95_low": round(np.percentile(sims, 2.5)), "scale_ci95_high": round(np.percentile(sims, 97.5)),
                    "lead_for_75_pct": round(scale * math.log(3)), "lead_for_90_pct": round(scale * math.log(9)),
                    "win_pct_at_10000": round(100 / (1 + math.exp(-10000 / scale)), 1), "lead_400_per_minute": GOLD_PER_MINUTE * t,
                    "matches_near_it": row["matches"], "win_rate_near_it_pct": row["win_rate_pct"], "near_ci95_low_pct": row["ci95_low_pct"], "near_ci95_high_pct": row["ci95_high_pct"]})
    return out


def leads_by_year(rows, series, win):
    """The value of an early lead has changed from year to year, which the pooled table hides."""
    years, out = np.array([time.gmtime(r["start_time"]).tm_year for r in rows]), []
    for year in (2024, 2025, 2026):
        for t in MINUTES:
            keep, lead, won = leader_view(rows, win, t)
            for low, high in BINS:
                mask = keep & (years == year) & (lead >= low) & (lead < (high or np.inf))
                if mask.sum() >= 100:
                    out.append(rate_row(won[mask], series[mask], year=year, minute=t, lead_from=low, lead_to=high or ""))
    return out


def radiant_wins(rows, series, win, top):
    years, minutes = np.array([time.gmtime(r["start_time"]).tm_year for r in rows]), np.array([r["duration"] / 60 for r in rows])
    groups = [("all", "", np.ones(len(rows), bool)), *(("year", y, years == y) for y in (2024, 2025, 2026)), ("top events", "", top)]
    groups += [("minutes", f"{low}-{high}" if high < 999 else f"{low}+", (minutes >= low) & (minutes < high)) for low, high in ((0, 25), (25, 30), (30, 35), (35, 40), (40, 50), (50, 999))]
    return [{"group": group, "value": value, "matches": int(mask.sum()), "radiant_won": int(win[mask].sum()), "win_rate_pct": round(100 * win[mask].mean(), 1),
             **{f"ci95_{k}_pct": round(100 * x, 1) for k, x in zip(("low", "high"), interval(win[mask], series[mask]))}} for group, value, mask in groups]


def lead_trend(rows, series, win):
    """Leads of the same size now, split by whether they grew or shrank over the previous five minutes."""
    out = []
    for t in MINUTES[2:]:
        keep, lead, won = leader_view(rows, win, t)
        now = np.array([np.nan if r[f"g{t}"] is None else r[f"g{t}"] for r in rows], dtype=float)
        before = np.array([np.nan if r[f"g{t - 5}"] is None else r[f"g{t - 5}"] for r in rows], dtype=float)
        change = np.sign(now) * (now - before)
        for low, high in BINS[2:6]:
            for name, side in (("growing", change > 0), ("shrinking", change < 0)):
                mask = keep & (lead >= low) & (lead < high) & side
                if mask.sum() >= 100:
                    out.append({**rate_row(won[mask], series[mask], minute=t, lead_from=low, lead_to=high, trend=name), "average_lead": round(lead[mask].mean())})
    return out


def gold_share(rows, series, win, totals):
    out = []
    for t in MINUTES:
        keep, lead, won = leader_view(rows, win, t)
        both = np.array([totals.get(r["match_id"], {}).get(f"t{t}") or np.nan for r in rows], dtype=float)
        keep &= np.isfinite(both)
        share = 100 * lead / both
        for low, high in SHARES:
            mask = keep & (share >= low) & (share < (high or np.inf))
            if mask.sum() >= 100:
                out.append({**rate_row(won[mask], series[mask], minute=t, share_from_pct=low, share_to_pct=high or ""), "average_gold_both_teams": round(both[keep].mean())})
    return out


def kill_dispersion(kills):
    """Moment estimate of alpha in Var = mu + alpha * mu^2, pooled over players (and over 5-minute duration bands)."""
    cells = {}
    for r in kills:
        for key in ((r["player"], None), (r["player"], int(r["d"]))):
            cells.setdefault(key, []).append((r["k"], int(r["n"])))
    pooled = {}
    for name, keep in (("same player", lambda key: key[1] is None), ("same player, same match length (5 min bands)", lambda key: key[1] is not None)):
        top = bottom = matches = groups = 0
        ratios, weights = [], []
        for key, values in cells.items():
            n = sum(c for _, c in values)
            if not keep(key) or n < 20:
                continue
            mean = sum(k * c for k, c in values) / n
            var = sum(c * (k - mean) ** 2 for k, c in values) / (n - 1)
            top += (n - 1) * (var - mean)
            bottom += (n - 1) * (mean ** 2 - var / n)
            matches, groups = matches + n, groups + 1
            ratios.append(var / mean)
            weights.append(n)
        pooled[name] = {"groups": groups, "player_matches": matches, "alpha": round(top / bottom, 3), "variance_to_mean": round(float(np.average(ratios, weights=weights)), 2)}
    alpha, table = pooled["same player"]["alpha"], []
    for low, high in ((2, 4), (4, 6), (6, 8), (8, 11)):
        total = 0
        seen, poisson, negbin = np.zeros(3), np.zeros(3), np.zeros(3)
        for key, values in cells.items():
            n = sum(c for _, c in values)
            mean = sum(k * c for k, c in values) / n
            if key[1] is not None or not low <= mean < high:
                continue
            total += n
            for i, line in enumerate((5, 10, 15)):
                seen[i] += sum(c for k, c in values if k >= line)
                poisson[i] += n * (1 - sum(math.exp(-mean + k * math.log(mean) - math.lgamma(k + 1)) for k in range(line)))
                r = 1 / alpha
                negbin[i] += n * (1 - sum(math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1) + r * math.log(r / (r + mean)) + k * math.log(mean / (r + mean))) for k in range(line)))
        for i, line in enumerate((5, 10, 15)):
            table.append({"player_average_from": low, "player_average_to": high, "player_matches": total, "kills_at_least": line,
                          "observed_pct": round(100 * seen[i] / total, 1), "poisson_pct": round(100 * poisson[i] / total, 1), "negative_binomial_pct": round(100 * negbin[i] / total, 1)})
    return pooled, table


def write(name, rows):
    with open(HERE / name, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    if "--cached" not in sys.argv:
        download()
    rows = json.loads((CACHE / "matches.json").read_text(encoding="utf-8"))
    received = len(rows)
    rows = [r for r in rows if r["gmin"] is not None]  # a few matches have an empty gold series
    assert len({r["match_id"] for r in rows}) == len(rows), "duplicate matches"
    win = np.array([r["win"] for r in rows], dtype=float)
    series = np.array([int(r["series_id"] or 0) or -int(r["match_id"]) for r in rows])
    top = np.array([r["tier"] == "premium" or (any(k in r["league"].lower() for k in TOP_EVENTS) and not any(k in r["league"].lower() for k in ("qualifier", "division 2"))) for r in rows])
    table = gold_leads(rows, series, win, "all")
    table += gold_leads([r for r, k in zip(rows, top) if k], series[top], win[top], "top events")
    write("dota2_gold_lead_win_rates.csv", table)

    write("dota2_gold_lead_curve.csv", gold_curve(rows, series, win))
    write("dota2_gold_lead_by_year.csv", leads_by_year(rows, series, win))
    write("dota2_gold_lead_trend.csv", lead_trend(rows, series, win))
    write("dota2_radiant_win_rates.csv", radiant_wins(rows, series, win, top))
    totals = {r["match_id"]: r for r in json.loads((CACHE / "totals.json").read_text(encoding="utf-8"))}
    write("dota2_gold_share_win_rates.csv", gold_share(rows, series, win, totals))

    deficit = np.array([max(0, -r["gmin"] if r["win"] else r["gmax"]) for r in rows], dtype=float)
    comebacks = []
    for size in DEFICITS:
        behind = np.array([r["gmin"] <= -size or r["gmax"] >= size for r in rows])
        ci = interval((deficit >= size).astype(float), series)
        comebacks.append({"deficit_at_least": size, "matches_won_from_behind": int((deficit >= size).sum()), "share_of_all_matches_pct": round(100 * (deficit >= size).mean(), 1),
                          "ci95_low_pct": round(100 * ci[0], 1), "ci95_high_pct": round(100 * ci[1], 1), "matches_with_such_a_lead": int(behind.sum())})
    write("dota2_comebacks.csv", comebacks)

    pooled, dispersion = kill_dispersion(json.loads((CACHE / "kills.json").read_text(encoding="utf-8")))
    write("dota2_kill_dispersion.csv", dispersion)

    radiant = interval(win, series)
    summary = {"source": "OpenDota API, https://api.opendota.com/api/explorer", "period_utc": ["2024-01-01", "2026-11-30"], "matches": len(rows), "dropped_empty_gold_series": received - len(rows),
               "series_or_single_matches": int(len(np.unique(series))), "leagues": len({r["league"] for r in rows}), "top_event_matches": int(top.sum()),
               "top_event_leagues": sorted({r["league"].strip() for r, k in zip(rows, top) if k}),
               "matches_by_year": {str(y): sum(time.gmtime(r["start_time"]).tm_year == y for r in rows) for y in (2024, 2025, 2026)},
               "median_duration_min": round(float(np.median([r["duration"] for r in rows])) / 60, 1),
               "radiant_win_rate_pct": round(100 * win.mean(), 1), "radiant_ci95_pct": [round(100 * x, 1) for x in radiant],
               "median_deficit_of_winner": int(np.median(deficit)), "kills": pooled, "players_with_100_matches": pooled["same player"]["groups"]}
    (HERE / "dota2_gold_lead_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps({k: v for k, v in summary.items() if k != "top_event_leagues"}, indent=1) + "\n")


if __name__ == "__main__":
    main()
