"""Blackout: score the filter on CAL01, then predict BLIND01 and BLIND02. Run from the repo root:
    venv\\Scripts\\python.exe -m blackout.run
The held-out table comes from blackout.improve (outputs/), or from docs/results/ if that was not run.
Outputs: outputs/blackout_data_report.md, blackout_results.md, blackout_predictions.csv
"""
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

from blackout.filter import FIRST_SETTINGS, SETTINGS, predict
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
    settings = FIRST_SETTINGS if method == "before" else SETTINGS
    return predict(scenario, cutoff, model, use_sensors=method != "engine only", seed=seed, **settings)


def scores(p, y):
    p, y = p.ravel(), y.ravel()
    return (brier_score_loss(y, p), roc_auc_score(y, p), log_loss(y, np.clip(p, 1e-4, 1 - 1e-4)))


def results_table(results):
    lines = ["# Blackout results on CAL01", "",
             "Every checkpoint uses only packets that had arrived by then (`available_step <= checkpoint`). "
             "All 4,096 cells are scored.", "",
             "- **naive**: the latest heat reading of each cell, no model",
             "- **engine only**: 200 simulated fires from the start cell, no heat readings",
             f"- **filter**: 200 particles + heat readings; mean ± std over {SEEDS} random seeds", "",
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
    lines += before_after(results)
    lines += ["## Read this with care", "",
              "- The spread model was trained on the historical fires only, but its burn time (4-5 steps) was measured on "
              "CAL01. So CAL01 is an easier exam than a new fire, and BLIND01 and BLIND02 may score lower.",
              "- The sensor reliability also comes from CAL01. The checkpoint being scored was left out each time, but "
              "the other four belong to the same fire.",
              "- Tile, radius and trust were chosen on made-up fires (`blackout/tune.py`), not on CAL01. The number of "
              "particles and the own-readings rule were chosen on CAL01, with the held-out test above.",
              "- After the checkpoint the wind is assumed to stay as last known."]
    return "\n".join(lines) + "\n"


def before_after(results):
    """The filter improvement: old settings against new settings, and the held-out test that justified it."""
    def table(method, c):                               # [target, (Brier, AUC, log loss)], expected burning cells
        runs = [results["CAL01", c, method, k] for k in range(SEEDS)]
        return (np.mean([[scores(r[t], truth()[c][t]) for t in TARGETS] for r in runs], axis=0),
                np.mean([r["burning_now"].sum() for r in runs]))

    lines = ["## Filter improvement: before and after", "",
             "Two changes were kept: **200 particles** instead of 100, and a cell with **own readings from the last 12 "
             "steps** listens to them fully, not only together with its whole map tile.", "",
             "Effective sample size (ESS, how many particles really count) in the weakest tile, one run up to step 66: "
             "lowest 17 of 100 before, 42 of 200 after; typical 59 before, 111 after.", "",
             f"Same {SEEDS} random seeds for both. 'All maps' = average of the four questions.", "",
             "| Checkpoint | Burning: Brier before | after | Burning: AUC before | after | All maps: Brier before | after | "
             "All maps: AUC before | after | Burning cells expected before | after | true |", "|" + "---|" * 12]
    held_out = Path("outputs/blackout_improve.md")
    held_out = held_out if held_out.exists() else Path("docs/results/blackout_improve.md")
    total, per_question = [], []
    for c in CHECKPOINTS:
        (old, n_old), (new, n_new) = table("before", c), table("filter", c)
        per_question.append([old[:, :2], new[:, :2]])                       # Brier and AUC
        row = [old[0, 0], new[0, 0], old[0, 1], new[0, 1], old[:, 0].mean(), new[:, 0].mean(), old[:, 1].mean(),
               new[:, 1].mean()]
        total.append(row)
        lines.append(f"| {c} | " + " | ".join(f"{v:.4f}" for v in row)
                     + f" | {n_old:.0f} | {n_new:.0f} | {truth()[c]['burning_now'].sum()} |")
    lines += ["| **mean** | " + " | ".join(f"**{v:.4f}**" for v in np.mean(total, axis=0)) + " | | | |", "",
              "Average of the 5 checkpoints for each question:", "",
              "| Question | Brier before | after | AUC before | after |", "|---|---|---|---|---|",
              *(f"| {t} | {b[0]:.3f} | {a[0]:.3f} | {b[1]:.3f} | {a[1]:.3f} |"
                for t, b, a in zip(TARGETS, *np.mean(per_question, axis=0))), "",
              "### Held-out test (leave one checkpoint out)", "",
              "For each checkpoint the best of 56 candidates was chosen on the other four and scored on this one. The sensor "
              "levels were learned without the held-out answers too. 3 random seeds, average of all four questions.", "",
              *held_out.read_text(encoding="utf-8").splitlines(), "",
              "**The count of burning cells is NOT fixed.** The maps are better, but the total is not: at step 66 it even dropped a little further below the truth (table above). What we tried:",
              "", "| Idea | Result |", "|---|---|",
              "| More particles (200) | Kept: chosen in all 5 held-out rounds |",
              "| Own recent readings count fully | Kept: chosen in all 5 held-out rounds |",
              "| 2+ agreeing hot sources = burning | Not kept: it happens for only 5 cells in all checkpoints (last 3 steps), "
              "and only 1 of them was really burning |",
              "| Random changes to burn time and spread rate, smoother sensor levels | Not kept: chosen in only 2 of 5 rounds |",
              "| Spread rate pulled back to normal | Not kept: never chosen |",
              "| Cells burn 5-6 or 5-7 steps instead of 4-5 | Not kept: gives 383-398 burning cells at step 66 (true 398), but too "
              "many at steps 18, 30 and 54, and it was never chosen in the held-out test |", ""]
    return lines


def main():
    start = time.time()
    write_report()
    jobs = [("CAL01", c, m, k) for c in reversed(CHECKPOINTS) for m in METHODS for k in range(1 if m == "naive" else SEEDS)]
    jobs += [("CAL01", c, "before", k) for c in reversed(CHECKPOINTS) for k in range(SEEDS)]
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
