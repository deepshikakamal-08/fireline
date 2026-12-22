# How we used Adaption AI

Team Zero Downtime, Ooty Hacks 2026, Mission 1 "Fireline".

**In one line:** we gave Adaption the official fire history and used its analysis as an independent check of
the rules inside our fire simulator.

## 1. What we uploaded

`historical_transitions.csv`, all 12,120 rows. In Adaption the dataset is called `binary_classification_samples`.

Each row is one burning cell next to one unburnt cell: fuel density, moisture, slope, wind towards the
target cell, distance, and whether the target caught fire in the next 10 minutes (0 or 1).

We uploaded the raw file. Our own numbers below use the cleaned one: 12,000 rows, after removing 120 exact copies.

![The uploaded fire history in Adaption's View tab](screenshots/adaption_data_view.png)
*The uploaded table in Adaption (View tab).*

## 2. What Adaption found (Measure tab)

Adaption profiled the data, and trained and validated a model across folds.

![Adaption's Measure tab: 12,120 rows and two suggested charts](screenshots/adaption_measure.png)
*The Measure tab: 12,120 rows, and the top of the two charts behind the findings below.*

**Slope and wind work together.** Ignition is most frequent where steep uphill meets strong wind towards the
cell, up to 62%. It is near zero downhill with the wind blowing away.

![Adaption heatmap: ignition rate by slope and wind](screenshots/adaption_heatmap.png)
*Bottom right: steepest uphill and strongest wind towards the cell, 62%. Top left: steepest downhill and wind away, 0%.*

**Which inputs matter most** (permutation importance):
wind towards target > fuel density > slope > moisture. Distance adds almost nothing.

![Adaption chart: importance of each input](screenshots/adaption_importance.png)
*Score lost when one input is shuffled. The ranges of wind and fuel overlap, so the first two places are close.*

**The outcome is never certain.** Cells that ignited got higher predicted chances, but Adaption notes that the two
groups "overlap substantially".

![Adaption chart: predicted chances of cells that ignited and cells that did not](screenshots/adaption_predicted.png)
*Many cells that ignited had been given a low chance, and some with a high chance did not ignite.*

## 3. What it means for our system

### It confirms the slope and wind rules
Our fire engine spreads fire faster uphill and downwind, and slower downhill and against the wind. Adaption
found the same pattern in the data without knowing our rules. Our own count agrees:

| Share of cells that ignited | Wind strongly away | Wind strongly towards |
|---|---|---|
| Steep downhill | 2% | 15% |
| Steep uphill | 16% | **54%** |

This uses five equal-sized groups for slope and for wind. Smaller groups give a higher peak (60-70%), so
Adaption's 62% fits.

### Its ranking almost matches ours
We ran the same kind of test on our own models: shuffle one input and see how much AUC is lost, on fires the
model has not seen.

| Rank | Adaption | Our XGBoost (AUC lost) |
|---|---|---|
| 1 | wind towards target | fuel density (0.098 ± 0.008) |
| 2 | fuel density | wind towards target (0.094 ± 0.005) |
| 3 | slope | slope (0.080 ± 0.004) |
| 4 | moisture | moisture (0.055 ± 0.004) |
| 5 | distance (about 0) | distance (0.004 ± 0.001) |

**Places 3 to 5 agree. The top two are swapped**, but for us they are almost tied: fuel came first in only 3 of
5 folds. In Adaption's chart the two overlap as well. Both analyses say that wind and fuel matter most and that distance hardly matters.

Our logistic regression and random forest give the same order as our XGBoost. The simulator uses the logistic
regression, because it had the most truthful probabilities (lowest Brier score).

### It supports using many simulations instead of one prediction
Adaption's last chart shows that the predicted chances of ignited and not ignited cells overlap. Even the best-placed group of cells
ignites only about 6 times out of 10, so nobody can say for sure which cell burns next. Our own model shows the
same: its AUC is 0.83, and with a 50% cut-off it catches only 36% of the ignitions.

That is why a single yes/no prediction is not enough, and why we use:
- **Monte Carlo:** the planner runs the fire forward 10 times and works with the chance that each cell burns.
- **Particle filter:** in the Blackout mission we keep 200 possible fires and trust those that match the sensors.

## What Adaption did not do
- We built the engine, the ML model, the Monte Carlo planner and the particle filter first (21 December), and
  ran Adaption afterwards (22 December). It **confirmed** these choices. It did not make them.
- No Adaption model runs inside Fireline. The system works fully offline.
- Adaption and our models used the same official data, so this checks our analysis, not the data itself.

## Where the numbers come from
- [results/importance_comparison.md](results/importance_comparison.md): our ranking and the full slope and wind
  table (`ml/compare_importance.py`)
- [results/ml_results.md](results/ml_results.md): scores of all our models (`ml/train_spread.py`)
