"""Compare BASELINE vs OPTIMISED on the official terrain, weather and 6 units.

Same 20 fires for both strategies, two wind cases. Run from the repo root:
    venv\\Scripts\\python.exe experiments\\compare.py
The fire spreads with the trained ML model. Units are ready again after their cooldown.
Options (the output files get the same ending):
    --refill    units walk back to their start cell to refill (see docs/assumptions_and_limitations.md)
    --reach2    units may also treat the ring outside their 3x3 area, up to their capacity
    --formula   the fire spreads with the hand formula instead of the ML model
    --official  the official criteria instead: BASELINE vs HYBRID on the 40 test fires (seeds 200-239), both area
                rules. Burned area, containment time, distance walked. Outputs: outputs/full_metrics.md, .csv

Outputs: outputs/comparison.csv, comparison_runs.csv, comparison.png, side_by_side.png
"""
import os, sys, csv, time
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # find sim/ and data/

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

from data.load_data import load_official
from sim.agents import run_scenario
from sim.engine import STEP_MIN, init_state, step

N_SEEDS, FIRST_SEED, MAX_STEPS = 20, 42, 60
MIN_FIRE = 20            # a fire smaller than this with NO units died by itself: skip that seed
SHIFT_STEP = 20
WORKERS = 5              # simulations at the same time (leaves the laptop usable)
STRATS = ["baseline", "optimised"]
WINDS = ["A: official weather", "B: official + shift to north at step 20"]
# (column name, label, function of final metrics). Lower is better for all of them.
METRICS = [
    ("burned_ha", "Burned area (ha)", lambda m: m["burned_cells"]),           # 1 cell = 1 ha
    ("containment_min", "Containment time (min)*",
     lambda m: (m["containment_step"] or MAX_STEPS) * STEP_MIN),             # not contained = 600
    ("cells_treated", "Cells treated", lambda m: m["water_used"]),
    ("distance_km", "Distance walked (km)", lambda m: m["distance_m"] / 1000),
    ("safety_blocks", "Safety blocks**", lambda m: m["safety_blocks"]),
]


def wind_schedule(wind):
    """A: nothing to add, the engine follows the official weather. B: from step 20 the whole
    wind map is turned so that on average it blows north; the official speeds stay."""
    if wind == WINDS[0]:
        return None
    weather, schedule = load_official()["weather"], {}
    for t in range(SHIFT_STEP, MAX_STEPS):
        if t == SHIFT_STEP or t % 6 == 0:
            field = weather[t // 6 % 24]
            rad = np.radians(field["dir_deg"])
            mean = np.degrees(np.arctan2(np.sin(rad).mean(), np.cos(rad).mean()))
            schedule[t] = {**field, "dir_deg": (field["dir_deg"] - mean) % 360}
    return schedule


def fire_alone(job):
    """Burned cells after 60 steps with no units at all."""
    seed, mode = job
    state = init_state(seed, source="official", spread_mode=mode)
    for _ in range(MAX_STEPS):
        step(state)
    return state["metrics"]["burned_cells"]


def one_run(job):
    wind, strat, seed, refill, mode, reach = job
    m = run_scenario(seed, strat, None, wind_schedule(wind), MAX_STEPS, "official", refill, mode,
                     reach=reach)["metrics"]
    row = {"wind": wind, "strategy": strat, "seed": seed, "contained": m["containment_step"] is not None}
    row.update({key: fn(m) for key, _, fn in METRICS})
    return row


# ---------------------------------------------------------------- official evaluation criteria
AREAS = {1: "3x3 only", 2: "up to full capacity"}


def official_run(job):
    """One fire: burned area, containment time (first step with zero burning cells) and the way walked by all units."""
    reach, wind, strat, seed = job
    m = run_scenario(seed, strat, None, wind_schedule(wind), MAX_STEPS, "official", spread_mode="ml", reach=reach)["metrics"]
    km, step = m["distance_m"] / 1000, m["containment_step"]
    return {"area": AREAS[reach], "wind": wind, "strategy": strat, "seed": seed, "burned_ha": m["burned_cells"],
            "containment_min": step * STEP_MIN if step else np.nan, "distance_km": km, "deployments": m["deployments"],
            "km_per_deployment": km / m["deployments"] if m["deployments"] else np.nan}


def official_metrics():
    def show(v, digits=0):
        v = v[~np.isnan(v)]
        return f"{v.mean():.{digits}f} ± {v.std():.{digits}f}" if len(v) else "never"

    def worst(v):                                    # 9 of 10 fires stay below this
        return np.percentile(v, 90)

    def difference(gap, digits=0):
        gap = gap[~np.isnan(gap)]
        margin = 1.96 * gap.std(ddof=1) / np.sqrt(len(gap))
        return f"{gap.mean():+.{digits}f} ({gap.mean() - margin:+.{digits}f} to {gap.mean() + margin:+.{digits}f})"

    seeds = range(200, 240)                          # the same 40 fires as experiments/test_hybrid.py
    jobs = [(r, w, s, seed) for r in AREAS for w in WINDS for s in ("baseline", "hybrid") for seed in seeds]
    with ProcessPoolExecutor(8) as pool:
        assert min(pool.map(fire_alone, [(s, "ml") for s in seeds])) >= MIN_FIRE, "a test fire dies by itself"
        runs = list(pool.map(official_run, jobs, chunksize=4))
    os.makedirs("outputs", exist_ok=True)
    with open("outputs/full_metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(runs[0]))
        w.writeheader()
        w.writerows(runs)

    first = ["| Area rule | Wind | Strategy | Burned area (ha) | Median (ha) | Worst 10% (ha) | Burned less in | Contained | "
             "Containment time (min) | Total distance (km) | Distance per deployment (km) |", "|" + "---|" * 11]
    cut = ["| Area rule | Wind | Mean | Median | Worst 10% | Hybrid better | Same | Baseline better |", "|" + "---|" * 8]
    second = ["| Area rule | Wind | Burned area (ha) | Total distance (km) | Distance per deployment (km) | "
              "Hybrid walked less in | Contained by both | Their time: baseline (min) | hybrid (min) | difference (min) |",
              "|" + "---|" * 10]
    for area in AREAS.values():
        for wind in WINDS:
            v = {s: {k: np.array([r[k] for r in runs if (r["area"], r["wind"], r["strategy"]) == (area, wind, s)], float)
                     for k in ("burned_ha", "containment_min", "distance_km", "deployments", "km_per_deployment")}
                 for s in ("baseline", "hybrid")}
            b, h = v["baseline"]["burned_ha"], v["hybrid"]["burned_ha"]
            wins = {"baseline": int((b < h).sum()), "hybrid": int((h < b).sum())}
            cut.append(f"| {area} | {wind[0]} | " + " | ".join(f"{1 - f(h) / f(b):.0%}" for f in (np.mean, np.median, worst))
                       + f" | {wins['hybrid']} | {int((h == b).sum())} | {wins['baseline']} |")
            for s, d in v.items():
                n = int((~np.isnan(d["containment_min"])).sum())
                first.append(f"| {area} | {wind[0]} | {s} | {show(d['burned_ha'])} | "
                             f"{np.median(d['burned_ha']):.0f} | {worst(d['burned_ha']):.0f} | {wins[s]}/{len(seeds)} | {n}/{len(seeds)} ({n / len(seeds):.0%}) | "
                             f"{show(d['containment_min'])} | {show(d['distance_km'], 1)} | "
                             f"{show(d['km_per_deployment'], 2)} |")
            b, h = v["baseline"], v["hybrid"]
            both = ~np.isnan(b["containment_min"]) & ~np.isnan(h["containment_min"])
            time_b, time_h = b["containment_min"][both], h["containment_min"][both]
            gap = {k: h[k] - b[k] for k in b}
            second.append(f"| {area} | {wind[0]} | {difference(gap['burned_ha'])} | {difference(gap['distance_km'], 1)} | "
                          f"{difference(gap['km_per_deployment'], 2)} | {int((gap['distance_km'] < 0).sum())}/{len(seeds)} | "
                          f"{both.sum()} | {show(time_b)} | {show(time_h)} | "
                          f"{difference(time_h - time_b) if both.sum() >= 10 else 'too few fires'} |")
    lines = ["# Official evaluation criteria: baseline vs hybrid", "",
             f"The same {len(seeds)} fires for both (seeds {seeds[0]}-{seeds[-1]}), ML fire engine, 6 official units, 10 hours. "
             "Mean ± std over the fires. Nothing was tuned for these numbers.", "", *first, "",
             "- **Worst 10%:** the 90th percentile. One fire in ten burns more than this.",
             "- **Burned less in:** number of fires in which this strategy burned less than the other one.",
             "- **Containment time:** first step with zero burning cells. Only contained fires count, so always read it "
             "together with the share of contained fires.",
             "- **Total distance:** the paths walked by all 6 units together, until the fire is contained or 10 hours are over.",
             "- **Deployment:** one unit treats cells once. Distance per deployment = total distance / deployments of that fire.",
             f"- Wind {WINDS[0]}. Wind {WINDS[1]}.", "",
             "## How much less the hybrid burns", "",
             "Reduction of the mean, the median and the worst 10%. Then: in how many single fires each strategy is better.", "",
             *cut, "",
             "## Hybrid minus baseline, on the same fires", "",
             "In brackets: 95% range. If it includes 0, the difference is not certain. Below 0 = the hybrid needs less.", "",
             *second, "",
             "The last columns compare the time only on fires that both strategies contained. Otherwise a strategy that also "
             "contains difficult fires, which take longer, would look slow."]
    open("outputs/full_metrics.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    if "--official" in sys.argv:
        return official_metrics()
    refill, mode = "--refill" in sys.argv, "formula" if "--formula" in sys.argv else "ml"
    reach = 2 if "--reach2" in sys.argv else 1
    ending = ("_refill" if refill else "") + ("_reach2" if reach == 2 else "") + ("_formula" if mode == "formula" else "")
    os.makedirs("outputs", exist_ok=True)
    start = time.time()

    # ---- 0. Fairness check: with no units, both strategies must see the identical fire
    a, b = [run_scenario(43, s, 0, None, 20, "official", refill, mode)["state"]["fire"]
            for s in STRATS]
    assert (a == b).all(), "fire differs between strategies with the same seed!"
    print("Fairness check: same seed -> identical fire for both strategies ✔")

    # ---- 1. Pick the fires, then run everything
    with ProcessPoolExecutor(WORKERS) as pool:
        candidates = range(FIRST_SEED, FIRST_SEED + 2 * N_SEEDS)
        alone = dict(zip(candidates, pool.map(fire_alone, [(s, mode) for s in candidates])))
        seeds = [s for s in candidates if alone[s] >= MIN_FIRE][:N_SEEDS]
        skipped = [s for s in candidates if s < seeds[-1] and s not in seeds]
        print(f"Seeds {seeds[0]}-{seeds[-1]}; skipped {skipped} (fire died by itself without any units)")
        print(f"No units at all, official weather: {np.mean([alone[s] for s in seeds]):.0f} ha burned on average")
        jobs = [(w, s, seed, refill, mode, reach) for w in WINDS for s in STRATS for seed in seeds]
        runs = list(pool.map(one_run, jobs))

    with open(f"outputs/comparison_runs{ending}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(runs[0].keys()))
        w.writeheader()
        w.writerows(runs)

    # ---- 2. Summary table: mean ± std and % improvement
    def values(wind, strat, key):
        return np.array([r[key] for r in runs if r["wind"] == wind and r["strategy"] == strat], float)

    table = []
    print(f"\nFire engine: {mode}. Units {'walk back to their start cell to refill' if refill else 'are ready again after cooldown'}")
    for wind in WINDS:
        print(f"=== Wind {wind} ===")
        print(f"{'metric':26s} {'baseline':>16s} {'optimised':>16s} {'improvement':>12s}")
        for key, label, _ in METRICS:
            base, opt = values(wind, "baseline", key), values(wind, "optimised", key)
            # optimised routes avoid danger cells, so its blocks are 0 by design: no % claimed
            by_design = key == "safety_blocks"
            improve = (base.mean() - opt.mean()) / base.mean() * 100 if base.mean() else 0.0
            table.append({"wind": wind, "metric": label,
                          "baseline_mean": round(base.mean(), 1), "baseline_std": round(base.std(), 1),
                          "optimised_mean": round(opt.mean(), 1), "optimised_std": round(opt.std(), 1),
                          "improvement_pct": "by design" if by_design else round(improve, 1)})
            print(f"{label:26s} {base.mean():8.1f} ± {base.std():5.1f} "
                  f"{opt.mean():8.1f} ± {opt.std():5.1f} "
                  + ("   by design" if by_design else f"{improve:+10.1f} %"))
        for strat in STRATS:
            print(f"  {strat}: contained in {int(values(wind, strat, 'contained').sum())}/{len(seeds)} runs")
        wins = int((values(wind, "optimised", "burned_ha") < values(wind, "baseline", "burned_ha")).sum())
        print(f"  optimised burned less in {wins}/{len(seeds)} fires\n")
    print("* not contained within 60 steps counts as 600 min. Positive improvement = optimised is better.")
    print("** optimised plans its routes around danger zones, so 0 blocks is by design, not a measured gain.")

    with open(f"outputs/comparison{ending}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0].keys()))
        w.writeheader()
        w.writerows(table)

    # ---- 3. Bar charts
    fig, axes = plt.subplots(1, len(METRICS), figsize=(18, 4))
    x = np.arange(len(WINDS))
    for ax, (key, label, _) in zip(axes, METRICS):
        for k, (strat, color) in enumerate(zip(STRATS, ["#9a9a9a", "#e8641a"])):
            means = [values(w, strat, key).mean() for w in WINDS]
            stds = [values(w, strat, key).std() for w in WINDS]
            ax.bar(x + (k - 0.5) * 0.38, means, 0.38, yerr=stds, capsize=3, color=color, label=strat)
        ax.set_xticks(x, ["Wind A", "Wind B"])
        ax.set_title(label, fontsize=10)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper left", ncols=2)
    fig.suptitle(f"Baseline vs Optimised on official data: {mode} fire engine, {len(seeds)} fires, 6 units, "
                 f"{MAX_STEPS} steps "
                 "(mean ± std, lower is better)")
    fig.text(0.5, 0.01, "Wind A = official weather, B = shifts to north at step 20    * not contained = 600 min    "
             "** optimised plans around danger zones, so 0 is by design", ha="center", fontsize=9)
    fig.tight_layout(rect=[0, 0.05, 1, 0.97])
    fig.savefig(f"outputs/comparison{ending}.png", dpi=120)

    # ---- 4. Side-by-side pictures of the first fire (wind A). Grey = rock
    colors = ListedColormap(["#2e8b3d", "#e8231a", "#111111", "#2a6fdb", "#8d8d8d"])
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.8))
    for ax, strat in zip(axes, STRATS):
        res = run_scenario(seeds[0], strat, None, None, MAX_STEPS, "official", refill, mode, reach=reach)
        st, m = res["state"], res["metrics"]
        ax.imshow(np.where(st["terrain"]["burnable"], st["fire"], 4), cmap=colors, vmin=0, vmax=4)
        ax.contour(st["elevation"], levels=8, colors="white", linewidths=0.4, alpha=0.5)
        for u, c in zip(st["units"], ["#ffd400", "#ff7ad9", "#00e5ff", "#ffffff", "#ff9d00", "#b388ff"]):
            rows, cols = zip(*u["trail"])
            ax.plot(cols, rows, color=c, linewidth=1.3)
            ax.plot(u["base"][1], u["base"][0], "s", color=c, markeredgecolor="black", markersize=9)
        cont = f"contained at {m['containment_step'] * STEP_MIN} min" if m["containment_step"] else "not contained"
        ax.set_title(f"{strat.upper()}: {m['burned_cells']} ha burned, {cont}")
        ax.axis("off")
    fig.suptitle(f"Seed {seeds[0]}, official weather, {mode} fire engine. Black = burnt, red = burning, blue = suppressed, "
                 "grey = rock, squares = unit start cells")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(f"outputs/side_by_side{ending}.png", dpi=110)

    print(f"\nSaved outputs/comparison{ending}.csv, comparison_runs{ending}.csv, comparison{ending}.png, "
          f"side_by_side{ending}.png")
    print(f"Full experiment ({len(runs)} runs) with pictures: {time.time() - start:.1f} s")


if __name__ == "__main__":      # needed on Windows when using several processes
    main()
