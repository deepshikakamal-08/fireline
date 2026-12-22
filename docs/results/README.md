# Key results

Copies of the result files from `outputs/` (new runs are written there; that folder is not on GitHub).

## Hybrid strategy

| File | What it shows |
|---|---|
| [hybrid_results.md](hybrid_results.md), [picture](hybrid_results.png) | **Main result:** baseline, firebreaks only and hybrid on 40 test fires |
| [full_metrics.md](full_metrics.md), [all runs](full_metrics.csv) | **Official criteria:** burned area (mean, median, worst 10%), containment time, travel distance |
| [teamwork_results.md](teamwork_results.md), [all runs](teamwork_runs.csv) | **Newest plan:** crews side by side, on the same 40 fires |
| [hybrid_runs.csv](hybrid_runs.csv) | Every single run behind it |
| [hybrid_tuning.md](hybrid_tuning.md) | How the limit of 15 burning cells was chosen, on other fires |

## Blackout

| File | What it shows |
|---|---|
| [blackout_predictions.csv](blackout_predictions.csv) | **Our predictions** for BLIND01 and BLIND02 |
| [blackout_results.md](blackout_results.md) | Scores on CAL01, before and after the filter improvement |
| [blackout_improve.md](blackout_improve.md) | The held-out test behind the improvement |
| [blackout_tuning.md](blackout_tuning.md) | First filter settings, chosen on made-up fires |
| [blackout_containment.md](blackout_containment.md) | Fighting the fire without seeing it (earlier filter settings) |
| [blackout_data_report.md](blackout_data_report.md) | Packet cleaning and sensor reliability |

## Data, model and engine

| File | What it shows |
|---|---|
| [data_quality_report.md](data_quality_report.md) | What we fixed in the official data |
| [ml_results.md](ml_results.md) | Scores of the fire spread models |
| [importance_comparison.md](importance_comparison.md) | Which inputs matter most, compared with Adaption |
| [engine_vs_official.md](engine_vs_official.md), [picture](engine_vs_official.png) | Our engine against the official fire CAL01 |
| [blind_check.md](blind_check.md) | Our engine against the sensors of the blind fires |

## Baseline vs optimised (before the hybrid)

**Do not compare burned areas between different fire engines.** Fires grow about 2.5 times bigger in the ML engine.
The `_runs` files list every single run; the others are averages.

| Files | Fire engine | Cells a unit may treat |
|---|---|---|
| `comparison.csv`, `comparison_runs.csv` | ML model | 3x3 only |
| `comparison_reach2.csv`, `comparison_runs_reach2.csv` | ML model | up to full capacity |
| `comparison_formula.csv`, `comparison_runs_formula.csv` | hand formula (older) | 3x3 only |
