"""Blackout: score the filter on CAL01, then predict BLIND01 and BLIND02. Run from the repo root:
    C:\\Users\\deeps\\Desktop\\ootyhacks\\venv\\Scripts\\python.exe -m blackout.run
Outputs: outputs/blackout_data_report.md, blackout_results.md, blackout_predictions.csv
"""
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

from blackout.filter import SETTINGS, predict
from blackout.packets import CHECKPOINTS, N_BINS, arrived, sensor_model, thermal, truth, write_report
from data.load_data import cell_to_rc
from sim.engine import N, NEIGHBOURS, _views

TARGETS = ["burning_now", "affected_now", "new_affected_3", "new_affected_6"]
SEEDS, WORKERS = 5, 6
METHODS = ["naive", "engine only", "filter"]


def naive(scenario, cutoff):
    """Latest heat reading per cell = the probability. Newly affected = average latest heat of the
    neighbours, for cells that are not hot themselves. No reading yet = 0. No model at all."""
    d = arrived(thermal(scenario), cutoff).sort_values(["event_step", "available_step"], kind="stable")
    heat = np.zeros((N, N))
    last = d.drop_duplicates("cell_id", keep="last")
    heat[last.row, last.col] = last.heat
    total, count = np.zeros((N, N)), np.zeros((N, N))
    for dr, dc in NEIGHBOURS:
        src, dst = _views(dr, dc)
        total[dst] += heat[src]
        count[dst] += 1
    around = (1 - heat) * total / count
    return dict(zip(TARGETS, (heat, heat, around, around)))


def job(args):
    scenario, cutoff, method, seed = args
    if method == "naive":
        return naive(scenario, cutoff)
    # when CAL01 is scored, the answers of that same checkpoint are left out of the sensor model
    model = sensor_model(skip=cutoff if scenario == "CAL01" else None)
    return predict(scenario, cutoff, model, use_sensors=method == "filter", seed=seed)


def scores(p, y):
    p, y = p.ravel(), y.ravel()
    return (brier_score_loss(y, p), roc_auc_score(y, p), log_loss(y, np.clip(p, 1e-4, 1 - 1e-4)))


def results_table(results):
    lines = ["# Blackout results on CAL01", "",
             "Every checkpoint uses only packets that had arrived by then (`available_step <= checkpoint`). "
             "All 4,096 cells are scored.", "",
             "- **naive**: the latest heat reading of each cell, no model",
             "- **engine only**: 100 simulated fires from the start cell, no heat readings",
             f"- **filter**: 100 particles + heat readings; mean ± std over {SEEDS} random seeds", "",
             "Brier and log loss: lower is better. AUC: higher is better, 0.5 = guessing.", ""]
    for target in TARGETS:
        lines += [f"## {target}", "", "| Checkpoint | True cells | Expected by filter | " +
                  " | ".join(f"{m}: {s}" for s in ("Brier", "AUC", "Log loss") for m in METHODS) + " |",
                  "|---|---|---|" + "---|" * 9]
        everything = []
        for c in CHECKPOINTS:
            y = truth()[c][target]
            s = {m: np.array([scores(results["CAL01", c, m, k][target], y) for k in range(1 if m == "naive" else SEEDS)])
                 for m in METHODS}
            everything.append([s[m].mean(axis=0) for m in METHODS])
            cells = [f"{s[m][:, i].mean():.3f}" + (f" ± {s[m][:, i].std():.3f}" if m == "filter" else "")
                     for i in range(3) for m in METHODS]
            expected = np.mean([results["CAL01", c, "filter", k][target].sum() for k in range(SEEDS)])
            lines.append(f"| {c} | {y.sum()} | {expected:.0f} | " + " | ".join(cells) + " |")
        mean = np.mean(everything, axis=0)
        lines.append("| **mean** | | | " + " | ".join(f"**{mean[m, i]:.3f}**" for i in range(3) for m in range(3)) + " |")
        lines.append("")
    lines += ["## Read this with care", "",
              "- The spread model was trained on the historical fires only, but its burn time (4-5 steps) was measured on "
              "CAL01. So CAL01 is an easier exam than a new fire, and BLIND01 and BLIND02 may score lower.",
              "- The sensor reliability also comes from CAL01. The checkpoint being scored was left out each time, but "
              "the other four belong to the same fire.",
              f"- The filter settings {SETTINGS} were chosen on made-up fires (`blackout/tune.py`), not on CAL01.",
              "- After the checkpoint the wind is assumed to stay as last known."]
    return "\n".join(lines) + "\n"


def main():
    start = time.time()
    write_report()
    jobs = [("CAL01", c, m, k) for c in reversed(CHECKPOINTS) for m in METHODS for k in range(1 if m == "naive" else SEEDS)]
    jobs += [(s, c, "filter", 0) for s in ("BLIND01", "BLIND02") for c in CHECKPOINTS]
    with ProcessPoolExecutor(WORKERS) as pool:
        results = dict(zip(jobs, pool.map(job, jobs)))
    text = results_table(results)
    open("outputs/blackout_results.md", "w", encoding="utf-8").write(text)
    print(text)

    ids = [f"C{i}" for i in range(N * N)]
    names = pd.read_csv("data/official/calibration_truth.csv", usecols=["cell_id"]).cell_id.unique()
    if set(names) != set(ids):
        ids = sorted(names, key=lambda c: int(c[1:]))          # keep the organisers' own spelling
    rc = np.array([cell_to_rc(c) for c in ids])
    parts = []
    for s in ("BLIND01", "BLIND02"):
        for c in CHECKPOINTS:
            p = results[s, c, "filter", 0]
            parts.append(pd.DataFrame({"scenario_id": s, "cutoff_step": c, "cell_id": ids,
                                       **{f"p_{t}": p[t][rc[:, 0], rc[:, 1]].round(5) for t in TARGETS}}))
    out = pd.concat(parts)
    out.to_csv("outputs/blackout_predictions.csv", index=False)
    print(f"blackout_predictions.csv: {len(out)} rows")
    print(out.groupby(["scenario_id", "cutoff_step"])[[f"p_{t}" for t in TARGETS]].sum().round(0).astype(int).to_string())
    print(f"{time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
