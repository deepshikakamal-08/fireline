"""Choose WHEN the hybrid switches from direct attack to firebreaks, on training fires only.

Training fires: seeds 1000+. They are never used in experiments/test_hybrid.py (seeds 200+), and CAL01
is not used at all. Rule fixed beforehand: per treatment area, take the setting with the lowest
average burned area over both wind cases. Copy the winner into HYBRID_RULE in sim/agents.py.
Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe experiments\\tune_hybrid.py
Output: outputs/hybrid_tuning.md
"""
import os, sys, time
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

from experiments.compare import MAX_STEPS, MIN_FIRE, WINDS, fire_alone, wind_schedule
from sim.agents import run_scenario

SEEDS = range(1000, 1012)
LIMITS = [5, 10, 15, 25, 35, 50, 100, 10**6]                       # 10**6 = always attack directly
SETTINGS = [(0, "spread")] + [(n, s) for s in ("nearest", "spread") for n in LIMITS]
WORKERS = 8


def run(job):
    reach, setting, wind, seed = job
    m = run_scenario(seed, "hybrid", None, wind_schedule(wind), MAX_STEPS, "official",
                     spread_mode="ml", reach=reach, hybrid=setting)["metrics"]
    return m["burned_cells"], m["containment_step"] is not None


def main():
    start = time.time()
    with ProcessPoolExecutor(WORKERS) as pool:
        alone = list(pool.map(fire_alone, [(s, "ml") for s in SEEDS]))
        seeds = [s for s, n in zip(SEEDS, alone) if n >= MIN_FIRE]
        jobs = [(r, h, w, s) for r in (1, 2) for h in SETTINGS for w in WINDS for s in seeds]
        res = np.array(list(pool.map(run, jobs, chunksize=4)), float)
    res = res.reshape(2, len(SETTINGS), len(WINDS) * len(seeds), 2)
    lines = ["# Hybrid: choosing the switch size", "",
             f"{len(seeds)} training fires (seeds {seeds[0]}-{seeds[-1]}) x 2 wind cases, ML fire engine. "
             "Burned area in ha, mean ± std; share of runs contained.", "",
             "| Direct attack while burning cells <= | Unit picks | 3x3 only | Up to full capacity |", "|---|---|---|---|"]
    best = res[..., 0].mean(axis=2).argmin(axis=1)
    for i, (limit, style) in enumerate(SETTINGS):
        name = "0 (always firebreaks)" if limit == 0 else "no limit (always direct)" if limit == 10**6 else limit
        cells = []
        for r in (0, 1):
            burned, contained = res[r, i, :, 0], res[r, i, :, 1]
            mark = "**" if best[r] == i else ""
            cells.append(f"{mark}{burned.mean():.0f} ± {burned.std():.0f} ha, {contained.mean():.0%}{mark}")
        lines.append(f"| {name} | {'-' if limit == 0 else style} | {cells[0]} | {cells[1]} |")
    lines += ["", f"Chosen: 3x3 only -> {SETTINGS[best[0]]}, full capacity -> {SETTINGS[best[1]]}"]
    os.makedirs("outputs", exist_ok=True)
    open("outputs/hybrid_tuning.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"{len(jobs)} runs in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
