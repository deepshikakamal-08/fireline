"""Choose the filter settings on made-up fires, so CAL01 stays a fair exam.

A made-up fire = the ML engine with a random speed error, seen through fake sensors that copy the real
packet schedule (same cells, times and delays) and the real sensor noise. Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe -m blackout.tune
Output: outputs/blackout_tuning.md
"""
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from blackout.filter import FIRST_SETTINGS, ParticleFilter, hazards, predict
from blackout.packets import BURNING, BURNT, UNTOUCHED, labelled, sensor_model, thermal, weather, wind_maps

# A first, wider round (tile 8/16, radius 4/8, trust 0.5/1) favoured radius 4 and trust 0.5, so look lower
CONFIGS = [dict(tile=t, radius=4.0, trust=w) for t in (8, 16, 32) for w in (0.25, 0.5)]
CONFIGS += [dict(tile=64, radius=99.0, trust=0.1)]      # classic: one weight for the whole map
CHECKS, TWINS, WORKERS = (18, 42, 66), 6, 6


def fake_heat(d, state, rng):
    """Replace the heat values: draw a real CAL01 reading of the same sensor and the same true state."""
    pool = labelled()
    heat = np.zeros(len(d))
    for s in range(4):
        for k in (UNTOUCHED, BURNT, BURNING):
            mine = (d.source.to_numpy() == s) & (state == k)
            heat[mine] = rng.choice(pool.heat[(pool.source == s) & (pool.state == k)].to_numpy(), mine.sum())
    return d.assign(heat=heat)


def made_up_fire(number):
    """(scenario whose wind and schedule we borrow, true fire, fake packets)"""
    scenario = ["CAL01", "BLIND01", "BLIND02"][number % 3]
    winds = wind_maps(weather(scenario), 72)
    fire = ParticleFilter(n=1, seed=5000 + number)          # one particle = one true fire
    for t in range(72):
        fire.step(hazards(winds[t]))
    d = thermal(scenario)
    lit, out = fire.lit[0][d.row, d.col], fire.out[0][d.row, d.col]
    when = d.event_step.to_numpy()
    state = np.where(lit > when, UNTOUCHED, np.where(when < out, BURNING, BURNT))
    return scenario, fire, fake_heat(d, state, np.random.default_rng(number))


def run(number):
    scenario, fire, packets = made_up_fire(number)
    lit, out, model, rows = fire.lit[0], fire.out[0], sensor_model(), []
    for c in CHECKS:
        real = {"burning_now": (lit <= c) & (c < out), "affected_now": lit <= c,
                "new_affected_3": (lit > c) & (lit <= c + 3), "new_affected_6": (lit > c) & (lit <= c + 6)}
        for i, cfg in enumerate([None] + CONFIGS):
            p = predict(scenario, c, model, use_sensors=cfg is not None, packets=packets,
                        **{**FIRST_SETTINGS, **(cfg or {})})
            rows.append([i] + [((p[k] - real[k]) ** 2).mean() for k in real])
    return rows


def main():
    start = time.time()
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = [r for part in pool.map(run, range(TWINS)) for r in part]
    df = pd.DataFrame(rows, columns=["i", "burning", "affected", "new 30 min", "new 60 min"]).groupby("i").mean()
    total = df.sum(axis=1)
    best = total[1:].idxmin()
    lines = ["# Filter settings", "", f"{TWINS} made-up fires, checkpoints {CHECKS}. Brier score, lower is better.", "",
             "| Tile (cells) | Radius | Trust | " + " | ".join(df.columns) + " | Sum |", "|---|---|---|" + "---|" * 5]
    for i, r in df.iterrows():
        name = "| no sensors | - | - |" if i == 0 else "| {tile} | {radius:g} | {trust:g} |".format(**CONFIGS[i - 1])
        mark = "**" if i == best else ""
        lines.append(name + " " + " | ".join(f"{v:.4f}" for v in r) + f" | {mark}{total[i]:.4f}{mark} |")
    lines += ["", f"Best: {CONFIGS[best - 1]}"]
    open("outputs/blackout_tuning.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"{time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
