# Assumptions

Things the official files do not explain, and what we decided.

## Firefighting units (`resources.csv`)
- **`capacity_cells` = the most cells a unit can suppress in one deployment.**
- **A deployment covers the 3x3 area around the unit** (our own rule, not in the files). So a unit never
  treats more than 9 cells at once, even U2, U3 and U5 with capacity 10, 12 and 14, and often fewer,
  because burnt, rock and already treated cells do not count.
- **Other reading, as an option:** units may also treat the ring outside the 3x3 until their capacity is
  used up. Use `run_scenario(reach=2)` or `experiments/compare.py --reach2`.
  **This decides which strategy wins:** with 3x3 the optimised strategy burns less than the baseline,
  with the wider area the baseline burns less.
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
