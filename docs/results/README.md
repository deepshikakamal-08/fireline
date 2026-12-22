# Key results

Copies of the most important files from `outputs/` (that folder is not on GitHub).

| File | What it shows |
|---|---|
| [hybrid_results.md](hybrid_results.md) | **Main result:** baseline vs optimised vs hybrid on 40 new fires |
| [blackout_results.md](blackout_results.md) | Blackout: scores on CAL01 |
| [blackout_predictions.csv](blackout_predictions.csv) | Blackout: predictions for BLIND01 and BLIND02 |
| [ml_results.md](ml_results.md) | Scores of the fire spread models |
| [importance_comparison.md](importance_comparison.md) | Which inputs matter most, compared with Adaption |
| [data_quality_report.md](data_quality_report.md) | What we fixed in the official data |

## Baseline vs optimised (before the hybrid)

**Do not compare burned areas between different fire engines.** Fires grow about 2.5 times bigger in the ML engine.
The `_runs` files list every single run; the others are averages.

| Files | Fire engine | Cells a unit may treat |
|---|---|---|
| `comparison.csv`, `comparison_runs.csv` | ML model | 3x3 only |
| `comparison_reach2.csv`, `comparison_runs_reach2.csv` | ML model | up to full capacity |
| `comparison_formula.csv`, `comparison_runs_formula.csv` | hand formula (older) | 3x3 only |
