"""Which engine matches the official fire CAL01 better: the hand formula or the ML model?

Both start at C2015 with CAL01's own measured wind and no units, 40 random runs each.
Each is tried with two burn times per cell: ours (1-2 steps) and the one seen in CAL01 (4-5).
Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe experiments\\validate_cal01.py
Outputs: outputs/engine_vs_official.md, engine_vs_official.png
"""
import os, sys, time
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from data.load_data import RAW, cell_to_rc, packet_weather
from sim.engine import BURNING, N, init_state, step

CHECKPOINTS = [18, 30, 42, 54, 66]
RUNS, WORKERS = 40, 5
VARIANTS = [("formula", (1, 2)), ("ml", (1, 2)), ("formula", (4, 5)), ("ml", (4, 5))]


def load_truth():
    """{checkpoint: (burning map, affected map)}"""
    df = pd.read_csv(RAW.parent / "calibration_truth.csv")
    rc = np.array([cell_to_rc(c) for c in df.cell_id])
    truth = {}
    for t in CHECKPOINTS:
        rows = (df.cutoff_step == t).to_numpy()
        maps = np.zeros((2, N, N), dtype=bool)
        for i, col in enumerate(("burning_now", "affected_now")):
            maps[i][rc[rows, 0], rc[rows, 1]] = df[col].to_numpy()[rows] == 1
        truth[t] = maps
    return truth


def batch(job):
    """Several runs of one variant: array [run, checkpoint, burning/affected, row, col]."""
    (mode, burn_steps), seeds = job
    wind, out = packet_weather("CAL01"), []
    for seed in seeds:
        state = init_state(seed, wind=wind[0], source="official", spread_mode=mode, burn_steps=burn_steps)
        maps = []
        for t in range(CHECKPOINTS[-1]):
            step(state, wind=wind.get(t))
            if state["t"] in CHECKPOINTS:
                maps.append([state["fire"] == BURNING, state["ever_burned"].copy()])
        out.append(maps)
    return np.array(out)


def main():
    start = time.time()
    truth = load_truth()
    real = np.array([truth[t] for t in CHECKPOINTS])                    # [checkpoint, kind, row, col]
    real_n = real.sum(axis=(2, 3))

    seeds = np.array_split(np.arange(RUNS), 5)
    jobs = [(v, s) for v in VARIANTS for s in seeds]
    with ProcessPoolExecutor(WORKERS) as pool:
        parts = list(pool.map(batch, jobs))
    sims = {v: np.concatenate(parts[i * 5:(i + 1) * 5]) for i, v in enumerate(VARIANTS)}

    lines = ["# Engine vs the official fire CAL01", "",
             f"{RUNS} runs per engine, CAL01's own measured wind, no units. Average number of cells (1 cell = 1 ha):", "",
             "| Engine | Cell burns for | " + " | ".join(f"step {t}" for t in CHECKPOINTS) + " |",
             "|---|---|" + "---|" * len(CHECKPOINTS)]
    summary = ["", "How close (affected / burning = average size error over the 5 checkpoints):", "",
               "| Engine | Cell burns for | Affected error | Burning error | Overlap (IoU) | Brier | Died out |",
               "|---|---|---|---|---|---|---|"]
    lines.append("| **Official** affected / burning | | " + " | ".join(f"**{a} / {b}**" for b, a in real_n) + " |")
    for (mode, burn), s in sims.items():
        counts = s.sum(axis=(3, 4))                                     # [run, checkpoint, kind]
        mean = counts.mean(axis=0)
        name = f"| {mode} | {burn[0]}-{burn[1]} steps | "
        lines.append(name + " | ".join(f"{a:.0f} / {b:.0f}" for b, a in mean) + " |")
        err = np.abs(mean - real_n) / real_n
        # IoU: overlap of each run's burned shape with the official one. Brier: is the chance map truthful?
        hit = (s[:, :, 1] & real[None, :, 1]).sum(axis=(2, 3))
        either = (s[:, :, 1] | real[None, :, 1]).sum(axis=(2, 3))
        brier = ((s[:, :, 1].mean(axis=0) - real[:, 1]) ** 2).mean()
        died = int((counts[:, 0, 1] < 20).sum())
        summary.append(name + f"{err[:, 1].mean():.0%} | {err[:, 0].mean():.0%} | {(hit / either).mean():.2f} | "
                              f"{brier:.3f} | {died}/{RUNS} |")
    lines += summary + ["", "Overlap: 1 = same shape, 0 = no overlap. Brier: lower is better.",
                        "One official fire is a small test: it shows which engine fits CAL01, not every fire."]
    open("outputs/engine_vs_official.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    looks = [("#2a6fdb", "--"), ("#e8641a", "--"), ("#2a6fdb", "-"), ("#e8641a", "-")]
    for ax, kind, title in zip(axes, (1, 0), ("Affected cells (burning + burnt)", "Burning right now")):
        for ((mode, burn), s), (color, style) in zip(sims.items(), looks):
            ax.plot(CHECKPOINTS, s.sum(axis=(3, 4)).mean(axis=0)[:, kind], style, color=color,
                    label=f"{mode}, burns {burn[0]}-{burn[1]} steps")
        ax.plot(CHECKPOINTS, real_n[:, kind], "ko-", linewidth=2.5, label="official CAL01")
        ax.set_title(title)
        ax.set_xlabel("step (10 min)")
    axes[0].legend(fontsize=9)
    fig.tight_layout()
    fig.savefig("outputs/engine_vs_official.png", dpi=120)
    print(f"\nSaved engine_vs_official.md and .png in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
