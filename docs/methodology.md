# Methodology

How Fireline works, step by step. What we assumed is in [assumptions_and_limitations.md](assumptions_and_limitations.md).

**The world:** a map of 64 x 64 cells. One cell = 100 m x 100 m = 1 ha. One step = 10 minutes. A cell is unburnt,
burning, burnt or suppressed (treated by a unit, can never burn).

## 1. Data cleaning (`data/load_data.py`)

The raw files are never changed. Every fix is counted in the [data quality report](results/data_quality_report.md).

- **Copies removed:** 90 terrain rows (we keep the most complete one), 35 weather rows, 120 fire history rows.
- **Units made equal:** 180 heights from feet to metres, 794 wind speeds from km/h to m/s.
- **Error codes:** fuel density -999 means "missing", not a number.
- **Gaps filled** from the nearest cells with the same land cover, or from the same weather station's neighbouring hours.
- **Wind:** the files say where the wind comes *from*. The engine needs where it blows *to*, so we add 180 degrees.
  Directions are averaged as arrows, so 350 and 10 degrees give 0, not 180.
- **Station readings become maps:** nearer stations count more (inverse distance weighting).

## 2. Fire spread model (`ml/train_spread.py`)

- **Question:** if a cell burns, does this neighbour catch fire in the next 10 minutes?
- **Data:** 12,000 official transitions from 120 fires. 19.7% ignited.
- **Inputs:** fuel density, moisture, slope, wind towards the neighbour, distance.
- **Models:** logistic regression, random forest and XGBoost; each raw, with Platt and with isotonic calibration.
- **Test:** 5 folds, split by fire. No fire is in both training and test.
- **Choice:** the lowest Brier score, because a simulator needs truthful chances, not yes/no answers. Winner:
  **logistic regression with Platt calibration** (Brier 0.116, AUC 0.832). [All scores](results/ml_results.md)
- **Independent check:** Adaption AI found the same slope and wind pattern. [Details](adaption_usage.md)

## 3. Fire engine (`sim/engine.py`)

A cellular automaton: every step, each burning cell can light its 8 neighbours.

- With several burning neighbours: chance = 1 - (1 - p1)(1 - p2)...
- A cell burns for 4 or 5 steps, then it is burnt. Rock never burns.
- **Two sources for p:** the ML model (all main results), or a hand-made formula with fuel x dryness x wind x slope (our
  first version). Fires grow about 2.5 times bigger with the ML model, so we never compare areas between the two.
- **Check:** against the official fire CAL01 with its own measured wind, the ML engine's burned area was 19% off on
  average, the original formula's 34%. [Details](results/engine_vs_official.md)

## 4. Units and their limits (`sim/agents.py`)

Six official units with their own start cell, speed, capacity and cooldown. Each step a unit does one thing: walk, treat
or rest.

- **Walking:** fastest route (A*). Tobler's hiking function slows units on slopes. Cells steeper than 30 degrees and
  burning cells cannot be entered.
- **Safety rule:** no unit enters a cell that is both downwind and uphill of flames within 3 cells.
- **Treating:** burning cells first, then cells next to the fire. We test two readings of the rules: the 3x3 area
  around the unit, or up to its full capacity.
- **Resting:** after treating, the unit waits for its cooldown.

## 5. Strategies

- **Baseline:** every unit goes to the nearest burning cell. No coordination.
- **Firebreaks only:** forecast the fire, then treat cells on the front it will reach.
- **Hybrid (ours):** at most 15 burning cells: attack directly, units spread out. More than 15: firebreaks.

For firebreaks we take cells with a 20-80% chance to burn within 60 minutes. Cells with much dry fuel, at the head of the
fire or uphill are worth more. Each unit then gets one target, so that total walking time and importance fit best
(assignment problem, solved with SciPy).

## 6. Monte Carlo forecast

One prediction is not enough: even the most likely cells ignite only about 6 times in 10. So we run the fire forward many
times and count how often each cell burns.

- **For the units:** 10 runs, 60 minutes ahead, new every 30 minutes or when the wind changes.
- **For the lines on the app's map:** 200 runs, 30 and 60 minutes ahead.
- The forecast assumes that the wind stays as it is now. It uses its own random numbers and never sees the real future.

## 7. Blackout: particle filter (`blackout/`)

The true fire is hidden. Heat readings are late, noisy and contradict each other.

1. **Clean the packets:** remove copies, make units equal, drop impossible values. Readings count less when they are old,
   of low quality, or contradicted by another sensor. [Report](results/blackout_data_report.md)
2. **Learn the sensors:** from CAL01, how often each sensor shows which heat for untouched, burning and burnt cells.
3. **Keep 200 possible fires** ("particles"). All burn forward with our engine; each also guesses how fast this fire is.
4. **Compare with the readings.** Fires that match get more weight. Unlikely ones are replaced by copies of likely ones.
   This happens separately for each quarter of the map (32 x 32 cells).
5. **Look closer:** a cell with its own readings from the last 12 steps listens to them fully.
6. **Answer:** the weighted share of particles in which a cell burns, has burned, or will burn in 30 and 60 minutes.

## 8. How we tested

- **Same luck for everybody.** With the same seed, each strategy meets the same fire and the same random numbers.
- **Tuning and testing are separate.** The hybrid's limit of 15 cells was chosen on seeds 1000-1011
  ([tuning](results/hybrid_tuning.md)) and tested on seeds 200-239 ([result](results/hybrid_results.md)).
- **Filter settings:** tile size, radius and trust were chosen on made-up fires ([tuning](results/blackout_tuning.md)).
  The later improvement was tested by **leaving one checkpoint out**: choose on four CAL01 checkpoints, score on the
  fifth, five times. We kept only what was chosen in all five rounds and also won on five new random seeds.
- **No future data.** At checkpoint c only packets with `available_step <= c` exist for the filter. `test_blackout.py`
  replaces every later packet with random numbers and checks that the prediction stays exactly the same.
- **Official criteria:** burned area (mean, median, worst 10%), containment time (first step with zero burning cells, contained fires only) and the
  path length walked by all units, on the same 40 fires. [Result](results/full_metrics.md)
- **Simple rivals.** The filter is compared with the latest sensor reading and with the engine without sensors.
- **Scores:** Brier (are the chances truthful?), AUC (are the right cells on top?), log loss, and expected against true
  number of cells.
