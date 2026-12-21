"""Final test: baseline vs current optimised vs hybrid on fires nobody has looked at before.

Seeds 200+ (the hybrid was tuned on seeds 1000+), ML fire engine, both treatment-area rules,
both wind cases. All strategies face exactly the same fires. Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe experiments\\test_hybrid.py
Outputs: outputs/hybrid_results.md, hybrid_runs.csv, hybrid_results.png
"""
import os, sys, csv, time
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from experiments.compare import MAX_STEPS, MIN_FIRE, WINDS, fire_alone, wind_schedule
from sim.agents import HYBRID_RULE, run_scenario
from sim.engine import STEP_MIN

N_SEEDS, FIRST_SEED, WORKERS = 40, 200, 8
FIXED = "optimised + no waiting"   # firebreaks only, but units leave a target that caught fire
STRATS = ["baseline", "optimised", FIXED, "hybrid"]
AREAS = {1: "3x3 only", 2: "up to full capacity"}


def run(job):
    reach, wind, strat, seed = job
    name, rule = ("hybrid", (0, "spread")) if strat == FIXED else (strat, None)   # limit 0 = never direct
    m = run_scenario(seed, name, None, wind_schedule(wind), MAX_STEPS, "official",
                     spread_mode="ml", reach=reach, hybrid=rule)["metrics"]
    step = m["containment_step"]
    return {"area": AREAS[reach], "wind": wind, "strategy": strat, "seed": seed, "burned_ha": m["burned_cells"],
            "contained": step is not None, "containment_min": step * STEP_MIN if step else "",
            "cells_treated": m["water_used"], "distance_km": m["distance_m"] / 1000,
            "safety_blocks": m["safety_blocks"]}


def main():
    start = time.time()
    with ProcessPoolExecutor(WORKERS) as pool:
        candidates = range(FIRST_SEED, FIRST_SEED + N_SEEDS + 20)
        alone = dict(zip(candidates, pool.map(fire_alone, [(s, "ml") for s in candidates])))
        seeds = [s for s in candidates if alone[s] >= MIN_FIRE][:N_SEEDS]
        jobs = [(r, w, st, s) for r in AREAS for w in WINDS for st in STRATS for s in seeds]
        runs = list(pool.map(run, jobs, chunksize=4))
    os.makedirs("outputs", exist_ok=True)
    with open("outputs/hybrid_runs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(runs[0]))
        w.writeheader()
        w.writerows(runs)

    def pick(area, wind, strat):
        return [r for r in runs if (r["area"], r["wind"], r["strategy"]) == (area, wind, strat)]

    lines = ["# Baseline vs optimised vs hybrid", "",
             f"{len(seeds)} new fires per row (seeds {seeds[0]}-{seeds[-1]}), ML fire engine, 6 official units, "
             f"{MAX_STEPS * STEP_MIN // 60} hours. Mean ± std.", "",
             f"Hybrid rule from the training fires: {', '.join(f'{AREAS[r]} -> {h}' for r, h in HYBRID_RULE.items())}. "
             f"No units, official weather: {np.mean([alone[s] for s in seeds]):.0f} ha.", "",
             "Time to containment counts contained runs only, so read it together with the rate.",
             "Difference = burned area minus baseline on the same fires, with its 95% range. Below 0 is better.", "",
             "| Area rule | Wind | Strategy | Burned (ha) | Contained | Time to containment (min) | "
             "Difference vs baseline (ha) | Burned less in | Cells treated | Walked (km) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for area in AREAS.values():
        for wind in WINDS:
            base = np.array([r["burned_ha"] for r in pick(area, wind, "baseline")], float)
            for strat in STRATS:
                rows = pick(area, wind, strat)
                burned = np.array([r["burned_ha"] for r in rows], float)
                times = np.array([r["containment_min"] for r in rows if r["contained"]], float)
                when = f"{times.mean():.0f} ± {times.std():.0f}" if len(times) else "never"
                gap = burned - base
                margin = 1.96 * gap.std(ddof=1) / np.sqrt(len(gap))
                versus = "-" if strat == "baseline" else (f"{gap.mean():+.0f} ({gap.mean() - margin:+.0f} to "
                                                          f"{gap.mean() + margin:+.0f})")
                wins = "-" if strat == "baseline" else f"{(gap < 0).sum()}/{len(gap)}"
                lines.append(f"| {area} | {wind[0]} | {strat} | {burned.mean():.0f} ± {burned.std():.0f} | "
                             f"{len(times)}/{len(rows)} ({len(times) / len(rows):.0%}) | {when} | {versus} | {wins} | "
                             f"{np.mean([r['cells_treated'] for r in rows]):.0f} | "
                             f"{np.mean([r['distance_km'] for r in rows]):.0f} |")
    lines += ["", f"'{FIXED}' = the current optimised strategy with one fix, to show what the direct attack "
              "itself adds.", f"Wind {WINDS[0]}. Wind {WINDS[1]}."]
    open("outputs/hybrid_results.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))

    groups = [(a, w) for a in AREAS.values() for w in WINDS]
    x, labels = np.arange(len(groups)), [f"{a}\nwind {w[0]}" for a, w in groups]
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 4.8))
    for k, (strat, color) in enumerate(zip(STRATS, ["#9a9a9a", "#e8641a", "#f3b58f", "#2a6fdb"])):
        burned = [[r["burned_ha"] for r in pick(a, w, strat)] for a, w in groups]
        rate = [100 * np.mean([r["contained"] for r in pick(a, w, strat)]) for a, w in groups]
        left.bar(x + (k - 1.5) * 0.21, [np.mean(b) for b in burned], 0.21, yerr=[np.std(b) for b in burned],
                 capsize=3, color=color, label=strat)
        bars = right.bar(x + (k - 1.5) * 0.21, rate, 0.21, color=color)
        right.bar_label(bars, fmt="%.0f", fontsize=9)
    left.set_title("Burned area (ha), mean ± std: lower is better")
    right.set_title("Fires contained within 10 hours (%): higher is better")
    left.set_ylim(bottom=0)
    right.set_ylim(0, 110)
    for ax in (left, right):
        ax.set_xticks(x, labels)
    left.legend()
    fig.suptitle(f"{len(seeds)} new fires, ML fire engine, 6 official units")
    fig.tight_layout()
    fig.savefig("outputs/hybrid_results.png", dpi=120)
    print(f"\n{len(runs)} runs in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
