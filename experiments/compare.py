"""Compare BASELINE vs OPTIMISED on the same 20 seeds and two wind schedules.

Run from the repo root:  ..\\venv\\Scripts\\python.exe experiments\\compare.py
Outputs: outputs/comparison.csv, outputs/comparison_runs.csv,
         outputs/comparison.png, outputs/seed42_side_by_side.png
"""
import os, sys, csv, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # find sim/

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

from sim.agents import run_scenario
from sim.engine import STEP_MIN

SEEDS = list(range(42, 62))          # 20 seeds, includes 42
N_UNITS, MAX_STEPS = 4, 60
STRATS = ["baseline", "optimised"]
WINDS = {
    "A: steady east": {0: {"dir_deg": 90, "speed_kmh": 15}},
    "B: east -> north at step 20": {0: {"dir_deg": 90, "speed_kmh": 15},
                                    20: {"dir_deg": 0, "speed_kmh": 15}},
}
# (column name, label, function of final metrics). Lower is better for all of them.
METRICS = [
    ("burned_ha", "Burned area (ha)", lambda m: m["burned_cells"]),           # 1 cell = 1 ha
    ("containment_min", "Containment time (min)*",
     lambda m: (m["containment_step"] or MAX_STEPS) * STEP_MIN),             # not contained = 600
    ("water_used", "Water used", lambda m: m["water_used"]),
    ("distance_km", "Distance walked (km)", lambda m: m["distance_m"] / 1000),
    ("safety_blocks", "Safety blocks**", lambda m: m["safety_blocks"]),
]
os.makedirs("outputs", exist_ok=True)

# ---- 0. Fairness check: with no units, both strategies must see the identical fire
a = run_scenario(42, "baseline", 0, WINDS["A: steady east"], 20)["state"]["fire"]
b = run_scenario(42, "optimised", 0, WINDS["A: steady east"], 20)["state"]["fire"]
assert (a == b).all(), "fire differs between strategies with the same seed!"
print("Fairness check: same seed -> identical fire for both strategies ✔")

# ---- 1. Run everything
start = time.time()
runs = []   # one row per run
for wind_name, schedule in WINDS.items():
    for strat in STRATS:
        t0 = time.time()
        for seed in SEEDS:
            m = run_scenario(seed, strat, N_UNITS, schedule, MAX_STEPS)["metrics"]
            row = {"wind": wind_name, "strategy": strat, "seed": seed,
                   "contained": m["containment_step"] is not None}
            row.update({key: fn(m) for key, _, fn in METRICS})
            runs.append(row)
        print(f"  {wind_name:30s} {strat:10s} 20 runs in {time.time() - t0:5.1f} s")
total = time.time() - start

with open("outputs/comparison_runs.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(runs[0].keys()))
    w.writeheader()
    w.writerows(runs)

# ---- 2. Summary table: mean ± std and % improvement
def values(wind, strat, key):
    return np.array([r[key] for r in runs if r["wind"] == wind and r["strategy"] == strat], float)

table = []
print()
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
        n = sum(r["contained"] for r in runs if r["wind"] == wind and r["strategy"] == strat)
        print(f"  {strat}: contained in {n}/{len(SEEDS)} runs")
    print()
print("* not contained within 60 steps counts as 600 min. Positive improvement = optimised is better.")
print("** optimised plans its routes around danger zones, so 0 blocks is by design, not a measured gain.")

with open("outputs/comparison.csv", "w", newline="") as f:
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
axes[0].legend()
fig.suptitle(f"Baseline vs Optimised — {len(SEEDS)} seeds, {N_UNITS} units, {MAX_STEPS} steps "
             "(mean ± std, lower is better)")
fig.text(0.5, 0.01, "* not contained = 600 min    ** optimised plans around danger zones, so 0 is by design",
         ha="center", fontsize=9)
fig.tight_layout(rect=[0, 0.05, 1, 1])
fig.savefig("outputs/comparison.png", dpi=120)

# ---- 4. Side-by-side pictures for seed 42 (wind A)
colors = ListedColormap(["#2e8b3d", "#e8231a", "#111111", "#2a6fdb"])
fig, axes = plt.subplots(1, 2, figsize=(13, 6.5))
for ax, strat in zip(axes, STRATS):
    res = run_scenario(42, strat, N_UNITS, WINDS["A: steady east"], MAX_STEPS)
    st, m = res["state"], res["metrics"]
    ax.imshow(st["fire"], cmap=colors, vmin=0, vmax=3)
    ax.contour(st["elevation"], levels=8, colors="white", linewidths=0.4, alpha=0.5)
    for u, c in zip(st["units"], ["#ffd400", "#ff7ad9", "#00e5ff", "#ffffff"]):
        rows, cols = zip(*u["trail"])
        ax.plot(cols, rows, color=c, linewidth=1.3)
    ax.plot(st["base"][1], st["base"][0], "s", color="white", markeredgecolor="black", markersize=9)
    cont = f"{m['containment_step'] * STEP_MIN} min" if m["containment_step"] else "not contained"
    ax.set_title(f"{strat.upper()}: {m['burned_cells']} ha burned, {cont}")
    ax.axis("off")
fig.suptitle("Seed 42, wind 15 km/h east — blue = suppressed / firebreak, lines = unit paths")
fig.tight_layout(rect=[0, 0, 1, 0.95])
fig.savefig("outputs/seed42_side_by_side.png", dpi=110)

print(f"\nSaved outputs/comparison.csv, comparison_runs.csv, comparison.png, seed42_side_by_side.png")
print(f"Full experiment ({len(runs)} runs): {total:.1f} s, total with pictures: {time.time() - start:.1f} s")
