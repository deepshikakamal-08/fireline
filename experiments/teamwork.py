"""The hybrid with crews side by side ("teamwork") against baseline and hybrid, on the same 40 test fires.
Chosen on the training fires 1000-1011 only. Run from the repo root:
    venv\\Scripts\\python.exe experiments\\teamwork.py
Outputs: outputs/teamwork_results.md, teamwork_runs.csv. Baseline and hybrid come from docs/results/full_metrics.csv.
"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from experiments.compare import AREAS, WINDS, official_run

LIMIT = 600     # minutes: a fire that is not contained counts as the full 10 hours


def gap(new, old, digits=0):
    """Mean difference on the same fires with its 95% range. Below 0 = teamwork needs less."""
    d = new - old
    m = 1.96 * d.std(ddof=1) / np.sqrt(len(d))
    return f"{d.mean():+.{digits}f} ({d.mean() - m:+.{digits}f} to {d.mean() + m:+.{digits}f})"


def main():
    jobs = [(r, w, "teamwork", s) for r in AREAS for w in WINDS for s in range(200, 240)]
    with ProcessPoolExecutor(8) as pool:
        new = pd.DataFrame(pool.map(official_run, jobs, chunksize=4))
    os.makedirs("outputs", exist_ok=True)
    new.to_csv("outputs/teamwork_runs.csv", index=False)
    runs = pd.concat([pd.read_csv("docs/results/full_metrics.csv"), new])
    runs["minutes"] = runs.containment_min.fillna(LIMIT)
    table = ["| Area rule | Wind | Strategy | Burned area (ha) | Worst 10% (ha) | Contained | Time until out, 600 if never (min) | "
             "Total distance (km) |", "|" + "---|" * 8]
    diff = ["| Area rule | Wind | Teamwork minus | Burned area (ha) | Time until out (min) | Total distance (km) | Burned less / same / more |",
            "|" + "---|" * 7]
    for area in AREAS.values():
        for wind in WINDS:
            case = runs[(runs.area == area) & (runs.wind == wind)]
            v = {s: d.set_index("seed").sort_index() for s, d in case.groupby("strategy")}
            for s in ("baseline", "hybrid", "teamwork"):
                d = v[s]
                table.append(f"| {area} | {wind[0]} | {s} | {d.burned_ha.mean():.0f} ± {d.burned_ha.std(ddof=0):.0f} | "
                             f"{np.percentile(d.burned_ha, 90):.0f} | {d.containment_min.notna().sum()}/40 | {d.minutes.mean():.0f} | "
                             f"{d.distance_km.mean():.1f} |")
            for s in ("baseline", "hybrid"):
                t, o = v["teamwork"], v[s]
                b = t.burned_ha - o.burned_ha
                diff.append(f"| {area} | {wind[0]} | {s} | {gap(t.burned_ha, o.burned_ha)} | {gap(t.minutes, o.minutes)} | "
                            f"{gap(t.distance_km, o.distance_km, 1)} | {(b < 0).sum()} / {(b == 0).sum()} / {(b > 0).sum()} |")
    text = "\n".join(["# Teamwork: crews side by side", "",
                      "The hybrid plan with one change: firebreak targets may be 3 cells apart, not 6, so the crews' 3x3 firebreaks join "
                      "into one line. The same 40 test fires (seeds 200-239), 10 hours.", "", *table, "",
                      "## Teamwork against the others, on the same fires", "",
                      "Below 0 = teamwork needs less. In brackets: 95% range. If it includes 0, the difference is not certain.", "", *diff, ""])
    open("outputs/teamwork_results.md", "w", encoding="utf-8").write(text)
    print(text)


if __name__ == "__main__":
    main()
