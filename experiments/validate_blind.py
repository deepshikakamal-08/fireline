"""Held-out check of the fire engine on the official fires BLIND01 and BLIND02.

There is NO answer key for these fires, only noisy heat sensors. So we ask: do the sensors see heat
where and when the engine says it burns? CAL01 is the reference, because there we can also check
the sensors against the truth. Nothing is tuned here. Same map and start cell as CAL01, other wind.
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe experiments\\validate_blind.py
Output: outputs/blind_check.md
"""
import os, sys, time
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from data.load_data import RAW, cell_to_rc, packet_weather
from sim.engine import BURNING, N, init_state, step

SCENARIOS, HOT = ["CAL01", "BLIND01", "BLIND02"], 0.5      # a reading above 50% of full scale = hot
WINDOWS = [18, 30, 42, 54, 66]                            # same moments as the official checkpoints
RUNS, LAST, WORKERS = 40, 72, 3
VARIANTS = [("formula", (1, 2)), ("ml", (4, 5))]


def readings():
    """Usable sensor readings: no copies, one unit, impossible values dropped."""
    df = pd.read_csv(RAW.parent / "thermal_packets.csv").drop_duplicates("packet_id")
    heat = df.thermal_value.where(df.thermal_unit == "fraction", df.thermal_value / 100)
    df = df.assign(heat=heat)[heat.between(0, 1)]
    df[["row", "col"]] = [cell_to_rc(c) for c in df.cell_id]
    return df


def simulate(job):
    """Chance that each cell is burning at each step: array [step, row, col]."""
    scenario, (mode, burn) = job
    wind, chance = packet_weather(scenario), np.zeros((LAST + 1, N, N))
    for seed in range(RUNS):
        state = init_state(seed, wind=wind[0], source="official", spread_mode=mode, burn_steps=burn)
        chance[0] += state["fire"] == BURNING
        for t in range(LAST):
            step(state, wind=wind.get(t))
            chance[t + 1] += state["fire"] == BURNING
    return chance / RUNS


def main():
    start, df = time.time(), readings()
    jobs = [(s, v) for s in SCENARIOS for v in VARIANTS]
    with ProcessPoolExecutor(WORKERS) as pool:
        maps = dict(zip(jobs, pool.map(simulate, jobs)))

    # How good are the sensors? Compare with the truth at CAL01's checkpoints.
    truth = pd.read_csv(RAW.parent / "calibration_truth.csv")
    cal = df[df.scenario_id == "CAL01"].merge(truth, left_on=["cell_id", "event_step"],
                                              right_on=["cell_id", "cutoff_step"])
    hot, burning = cal.heat > HOT, cal.burning_now == 1
    seen, false = hot[burning].mean(), hot[~burning].mean()

    lines = ["# Held-out check on the blind official fires", "",
             "**No answer key exists for BLIND01 and BLIND02**, so this uses the noisy heat sensors instead.",
             f"On CAL01 a sensor reads hot (> {HOT:.0%}) for {seen:.0%} of burning cells and, wrongly, for "
             f"{false:.0%} of the others.", "",
             "AUC: how well the engine's chance of burning separates hot from not-hot readings "
             "(0.5 = guessing). Sensor errors keep even a perfect engine well below 1.", "",
             "| Fire | Wind | Usable readings | Formula engine AUC | ML engine AUC | Truth AUC |", "|---|---|---|---|---|---|"]
    perfect = roc_auc_score(hot, burning)
    for s in SCENARIOS:
        d = df[df.scenario_id == s]
        auc = [roc_auc_score(d.heat > HOT, maps[s, v][d.event_step, d.row, d.col]) for v in VARIANTS]
        lines.append(f"| {s} | {'used to set burn time' if s == 'CAL01' else 'held out'} | {len(d)} | {auc[0]:.3f} | "
                     f"{auc[1]:.3f} | {f'{perfect:.3f} (checkpoints)' if s == 'CAL01' else 'no truth'} |")

    # Cells burning: share of hot readings on the fixed ground grid, corrected for sensor errors
    lines += ["", "Cells burning now, estimated from the fixed ground sensors (readings within 3 steps, corrected for "
              "sensor errors) against the engine's average:", "",
              "| Fire | | " + " | ".join(f"step {t}" for t in WINDOWS) + " |", "|---|---|" + "---|" * len(WINDOWS)]
    ground = cal.source_id == "GROUND_A"
    g_seen, g_false = hot[ground & burning].mean(), hot[ground & ~burning].mean()
    for s in SCENARIOS:
        d = df[(df.scenario_id == s) & (df.source_id == "GROUND_A")]
        est = []
        for t in WINDOWS:
            h = d.heat[(d.event_step - t).abs() <= 3] > HOT
            scale = N * N / (g_seen - g_false)
            est.append(f"{(h.mean() - g_false) * scale:.0f} ± {1.96 * np.sqrt(h.mean() * (1 - h.mean()) / len(h)) * scale:.0f}")
        lines.append(f"| {s} | sensor estimate | " + " | ".join(est) + " |")
        if s == "CAL01":
            real = truth.groupby("cutoff_step").burning_now.sum()
            lines.append("| CAL01 | **truth** | " + " | ".join(f"**{real[t]}**" for t in WINDOWS) + " |")
        for v in VARIANTS:
            lines.append(f"| {s} | {v[0]} engine | " + " | ".join(f"{maps[s, v][t].sum():.0f}" for t in WINDOWS) + " |")
    lines += ["", f"Ground sensors on CAL01: hot for {g_seen:.0%} of burning and {g_false:.0%} of other cells "
              f"(from {int((ground & burning).sum())} burning readings). ± is the 95% sampling range only."]
    open("outputs/blind_check.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nDone in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
