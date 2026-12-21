# Assumptions

Things the official files do not explain, and what we decided.

## Firefighting units (`resources.csv`)
- **`capacity_cells` = the most cells a unit can suppress in one deployment.**
- **A deployment covers the 3x3 area around the unit** (our own rule, not in the files). So a unit never
  treats more than 9 cells at once, even U2, U3 and U5 with capacity 10, 12 and 14, and often fewer,
  because burnt, rock and already treated cells do not count.
- **Other reading, as an option:** units may also treat the ring outside the 3x3 until their capacity is
  used up. Use `run_scenario(reach=2)` or `experiments/compare.py --reach2`.
  **This changes the results a lot:** the firebreak-only strategy beats the baseline with 3x3 but loses
  with the wider area. The hybrid strategy has the lowest average burned area under both.
- **`cooldown_min` = after a deployment the unit is unavailable for this long and stays where it is.**
  Then it has its full capacity again. Cooldown is rounded up to whole 10-minute steps.
- **Other reading, as an option:** capacity is a tank and the unit walks back to its `start_cell` to refill.
  Use `run_scenario(refill_at_base=True)` or `experiments/compare.py --refill`.
- **Ask the organisers** about both points: they change the results a lot.
- **`speed_m_per_min` = speed on flat ground.** Slopes slow a unit down by Tobler's hiking function.
  Cells steeper than 30 degrees cannot be entered.

## Terrain and weather
- `cell_id` is a running number: row * 64 + column. `y_m` points north.
- Rock never burns. It matches the organisers' `burnable` column exactly.
- Weather hour 0 is simulation step 0.
- Between weather readings the wind stays the same. Forecasts assume the wind stays as it is now.

## Fire spread
- **Historical transitions:** one row = one burning cell and one neighbour during one 10-minute step.
  `fuel_density` and `moisture` are taken as those of the neighbour (the cell that may ignite).
- **How long a cell burns:** the files do not say. In CAL01, cells burning / new cells per step is about 4-5,
  so the ML engine uses 4-5 steps. The hand formula keeps its original 1-2 steps.
- This burn time comes from the same fire we check against (CAL01), so that check is partly
  helped by it. The ignition model itself was trained only on the historical fires.

## Hybrid strategy
- **Direct attack while 15 or fewer cells are burning, firebreaks above that.** The 15 was chosen on
  training fires only (seeds 1000-1011, `experiments/tune_hybrid.py`) and tested on other fires
  (seeds 200-239, `experiments/test_hybrid.py`). CAL01 was not used for it.
- All test fires share the official map, start cell and weather; only the random luck of the fire differs.
- The strategy's forecast uses the same fire model as the simulated fire. A real fire will be less predictable.

## Held-out fires
- BLIND01 and BLIND02 have no answer key, so `experiments/validate_blind.py` compares the engine with the
  noisy heat sensors. They share CAL01's map and start cell; only the wind is new.

## Blackout mission
- **No future data:** at checkpoint c only packets with `available_step <= c` are used. `test_blackout.py`
  scrambles every later packet and checks that no prediction changes.
- Sensor reliability and noise are learned on CAL01. When a CAL01 checkpoint is scored, its own answers are left out.
- Filter settings were chosen on made-up fires (`blackout/tune.py`), never on CAL01 scores.
- The filter is "localised": each 32x32 block of the map picks its own best particles.
- After a checkpoint the wind is assumed to stay as last known.
- Containment test (`blackout/contain.py`): made-up sensor readings with CAL01's schedule, delays and noise. Crews
  see the real fire within 3 cells and report which cells they treated. The wind is known.
