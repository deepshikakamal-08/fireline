# Assumptions and limitations

What the official files do not explain and what we decided. Then: what does not work well yet.

# Part 1: Assumptions

## Capacity and cooldown of the units (`resources.csv`)

**These two readings change the results a lot. The files do not settle them.**

- **`capacity_cells` = the most cells a unit can treat in one deployment.**
- **Which cells?** The files do not say, so we report both readings:
  - *3x3 area:* only the cells around the unit, so never more than 9, even for U2, U3 and U5 (capacity 10, 12, 14).
  - *Full capacity:* also the ring outside the 3x3, until the capacity is used up (`run_scenario(reach=2)`).
- **`cooldown_min` = the unit rests this long after a deployment, stays where it is, and is then full again.** Rounded up
  to whole 10-minute steps (25 minutes become 30).
- **Another possible reading:** capacity is a tank, refilled at the start cell (`experiments/compare.py --refill`). Our
  main results do not use it.
- **`speed_m_per_min` = speed on flat ground.** Slopes slow a unit down. Cells steeper than 30 degrees are closed.

## Wind "from" and "towards"

- The files give the direction the wind comes **from** (as weather stations do). Our engine uses where it blows **towards**,
  so we add 180 degrees. In CAL01, wind from the south does push the fire north, which confirms it.
- "Wind shift" in our tests means: from step 20 the wind blows **towards** the north. The official speeds stay.
- Between readings the wind stays the same. Forecasts assume that it stays as it is now.

## Map, time and fire

- `cell_id` is a running number: row * 64 + column. `y_m` points north. Weather hour 0 is step 0.
- One row of the fire history = one burning cell and one neighbour during one step. `fuel_density` and `moisture` are taken
  as those of the neighbour.
- **A cell burns 4-5 steps (40-50 minutes).** The files do not say. We estimated it from CAL01.
- Rock never burns. Treated cells never burn. Temperature and humidity are not used for the spread.

## Blackout

- Sensor reliability is learned on CAL01. When a CAL01 checkpoint is scored, its own answers are left out.
- After a checkpoint the wind is assumed to stay as last known.

# Part 2: Limitations

## Blackout

- **Too few burning cells late in the fire.** At step 66 the filter expects 275 burning cells; the truth is 398. Our
  improvement made the maps better (burning now: AUC 0.939 → 0.946), but this number slightly worse (299 → 275).
- **A longer burn time was tested and rejected.** With 5-6 or 5-7 steps the count at step 66 is almost right (383-398),
  but it is too high at steps 18, 30 and 54, and the held-out test never chose it. Using it only because it fits step 66
  would be overfitting. [Details](results/blackout_results.md)
- **CAL01 was used for tuning.** It gave us the burn time, the sensor reliability, the number of particles and the
  own-readings rule. We held out checkpoints, but all five belong to the same fire. **Expect lower scores on the blind
  fires.**
- **The blind fires are not completely new.** BLIND01 and BLIND02 have the same map and start cell (C2015) as CAL01. Only
  the wind and the luck differ. Our results say nothing about another forest.
- **The containment test uses the earlier filter settings** (100 particles, without the own-readings rule). We did not
  repeat it. There, planning with the filter's map cost 43-136 ha more than knowing the true fire, and planning with raw
  sensors never contained a fire. The sensors in that test are made up from CAL01's schedule and noise.
  [Details](results/blackout_containment.md)

## Strategy

- **The hybrid does not win every fire.** In the 3x3 case it is better in 38 and 37 of 40 fires. With full capacity it is
  better in only 19 (official wind) and 16 (wind shift) of 40, worse in 15 and 18. It wins on average because it avoids
  very big fires. With full capacity and wind shift the gain is not statistically certain (-312 to +7 ha).
- **Example: fire 200 with wind shift** (3x3) is nearly a tie, with the hybrid slightly worse: 2,056 against 2,046 ha. You
  can watch it in the app.
- **It limits the damage more than it stops the fire.** In the 3x3 case only 5-12% of the fires are contained within 10
  hours. The hybrid does not contain fires faster than the baseline.
- **The units walk further.** In the 3x3 case all units together walk about 10 km more per fire (52 against 42 km, 51
  against 40 km). With full capacity the difference (about 2 km) is not certain.
  [Details](results/official_metrics.md)
- **Containment time is hard to compare.** It exists only for contained fires, and a strategy that also contains difficult
  fires looks slower. On fires that both contained (full capacity), the hybrid took 49 and 9 minutes longer on average;
  neither difference is certain.
- **All 40 test fires share one map, one start cell and one weather day.** Only the luck of the fire differs.
- **The planner uses the same fire model as the simulated fire.** A real fire will be harder to predict.

## Fire model

- One official fire is a small check: the ML engine was 19% off in burned area on CAL01, and the burn time came from that
  same fire.
- With a 50% cut-off the model catches only 36% of the ignitions. It gives chances, not certainties.
- Burning embers that fly far, roads, water, night crews and tired units are not modelled.
- Fireline is a hackathon prototype. It must not be used to direct people at a real fire.
