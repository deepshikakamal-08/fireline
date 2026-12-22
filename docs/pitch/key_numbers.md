# Key numbers for the slides

Every number with the file it comes from. "Small area" = a unit treats only the 3x3 cells around it; "full capacity" = up to
its official limit. The rules allow both readings, so say which one you show. All fires in the tests are simulated.

## Fire strategy: our hybrid against the baseline

40 test fires per row, 10 hours, 6 official units. Source of this section: [full_metrics.md](../results/full_metrics.md).

| Number | Small area, official wind | Small area, wind shift | Full capacity, official wind | Full capacity, wind shift |
|---|---|---|---|---|
| **Average burned area, less** | 50% | 57% | 42% | 45% |
| Average burned area (ha) | 1495 → 745 | 1795 → 763 | 474 → 273 | 340 → 188 |
| **Worst 10% of fires, less** | 34% | 37% | 43% | 59% |
| Worst 10% (ha) | 2138 → 1407 | 2543 → 1595 | 1246 → 705 | 1285 → 527 |
| Middle fire, median (ha) | 1524 → 622 | 1977 → 586 | 84 → 73 | 76 → 72 |
| Fires: hybrid better / same / worse | 38 / 1 / 1 | 37 / 1 / 2 | 19 / 6 / 15 | 16 / 6 / 18 |
| Fires fully stopped, of 40 | 2 → 2 | 2 → 5 | 23 → 25 | 31 → 32 |
| Minutes until stopped | 105 → 115 | 105 → 256 | 178 → 202 | 211 → 226 |
| Distance, all units (km) | 41.6 → 52.2 | 40.0 → 50.5 | 37.0 → 38.9 | 34.1 → 36.1 |
| Distance per deployment (km) | 1.20 → 1.36 | 1.14 → 1.36 | 2.62 → 2.44 | 2.71 → 2.51 |

**Always say with it:** the hybrid is not faster and its units walk further. With full capacity it wins on average, but in fewer
than half of the single fires. The average gain with full capacity and wind shift is not certain (-312 to +7 ha).

| Number | Value | Source |
|---|---|---|
| Wind turns mid-fire, small area: extra burned, baseline | +20% (1495 → 1795 ha) | [README.md](../../README.md) |
| The same, hybrid | +2% (745 → 763 ha) | [README.md](../../README.md) |
| Hybrid switches to firebreaks above | 15 burning cells | [hybrid_results.md](../results/hybrid_results.md) |

## Newest plan: teamwork (crews side by side) against the baseline

The same 40 test fires. Source of this section: [teamwork_results.md](../results/teamwork_results.md). The app plays the hybrid.

| Number | Small area, official wind | Small area, wind shift | Full capacity, official wind | Full capacity, wind shift |
|---|---|---|---|---|
| **Average burned area, less** | 61% | 73% | 64% | 66% |
| Average burned area (ha) | 1495 → 578 | 1795 → 486 | 474 → 171 | 340 → 117 |
| Fires fully stopped, of 40 | 2 → 10 | 2 → 14 | 23 → 36 | 31 → 38 |
| Minutes until out, 600 if never | 575 → 553 | 575 → 516 | 357 → 283 | 298 → 227 |
| Distance, all units (km) | 41.6 → 52.3 | 40.0 → 48.4 | 37.0 → 35.1 | 34.1 → 31.5 |

**Always say with it:** it stops more fires. The minutes count a fire that never goes out as 600; the hybrid table above counts
stopped fires only, so do not compare the two. With the small area the units still walk further than the baseline.

## Finding the fire in the Blackout

Average of 5 checkpoints on CAL01. 0.5 = guessing, 1 = perfect.

| Question | Latest reading only | Simulation without sensors | Our method | Source |
|---|---|---|---|---|
| What burns now? | 0.553 | 0.847 | **0.946** | [blackout_results.md](../results/blackout_results.md) |
| What has burned so far? | 0.667 | 0.980 | **0.986** | [blackout_results.md](../results/blackout_results.md) |
| New spread in 30 minutes | 0.561 | 0.840 | **0.937** | [blackout_results.md](../results/blackout_results.md) |
| New spread in 60 minutes | 0.532 | 0.855 | **0.945** | [blackout_results.md](../results/blackout_results.md) |

| Number | Value | Source |
|---|---|---|
| Possible fires we keep | 200 | [blackout_results.md](../results/blackout_results.md) |
| Weak point: burning cells expected late in the fire (step 66) | 275, but 398 were true | [blackout_results.md](../results/blackout_results.md) |
| Drones looking at the same cell at the same time disagree | 14% of 227 times | [blackout_data_report.md](../results/blackout_data_report.md) |
| Predictions we hand in | 40,960 rows | [blackout_predictions.csv](../results/blackout_predictions.csv) |

**Always say with it:** CAL01 was also used for tuning, so expect lower scores on the blind fires.

## Fire model

| Number | Value | Source |
|---|---|---|
| Past fires it learned from | 120 fires, 12000 examples | [ml_results.md](../results/ml_results.md) |
| Score on unseen fires (AUC): ours, hand formula | 0.832, 0.800 | [ml_results.md](../results/ml_results.md) |
| Error of the chances (Brier, lower is better): ours, hand formula | 0.116, 0.175 | [ml_results.md](../results/ml_results.md) |
| Agreement with sensors, CAL01: hand formula, learned model | 0.520, 0.656 | [blind_check.md](../results/blind_check.md) |
| The same, BLIND01 | 0.519, 0.623 | [blind_check.md](../results/blind_check.md) |
| The same, BLIND02 | 0.544, 0.652 | [blind_check.md](../results/blind_check.md) |
| The same, true fire map of CAL01 | 0.699 | [blind_check.md](../results/blind_check.md) |
| Burned area against the official fire CAL01, average error: original formula, learned model | 34%, 19% | [engine_vs_official.md](../results/engine_vs_official.md) |

## Data cleaning

| Number | Value | Source |
|---|---|---|
| Map rows | 4186 → 4096 | [data_quality_report.md](../results/data_quality_report.md) |
| Weather rows | 1571 → 1536 | [data_quality_report.md](../results/data_quality_report.md) |
| Fire history rows | 12120 → 12000 | [data_quality_report.md](../results/data_quality_report.md) |
| The same row twice (90 + 35 + 120) | 245 → 0 | [data_quality_report.md](../results/data_quality_report.md) |
| Wind speeds in km/h instead of m/s | 794 → 0 | [data_quality_report.md](../results/data_quality_report.md) |
| Heights in feet instead of metres | 180 → 0 | [data_quality_report.md](../results/data_quality_report.md) |
| Rock marked as able to burn | 206 → 0 | [data_quality_report.md](../results/data_quality_report.md) |
| Missing moisture in the fire history | 300 → 0 | [data_quality_report.md](../results/data_quality_report.md) |
| Missing moisture on the map | 130 → 0 | [data_quality_report.md](../results/data_quality_report.md) |
| Missing fuel density | 70 → 0 | [data_quality_report.md](../results/data_quality_report.md) |
| Missing wind speeds | 75 → 0 | [data_quality_report.md](../results/data_quality_report.md) |
| Heat readings of CAL01, received and usable | 20193 → 18050 | [blackout_data_report.md](../results/blackout_data_report.md) |

## Adaption AI

| Number | Value | Source |
|---|---|---|
| Rows uploaded | 12,120 | [adaption_usage.md](../adaption_usage.md) |
| Highest share of cells that caught fire (steep uphill, strong wind) | 62% | [adaption_usage.md](../adaption_usage.md) |
| Places in the ranking that agree with ours | 3 to 5 | [adaption_usage.md](../adaption_usage.md) |

## Proof that it works

| Number | Value | Source |
|---|---|---|
| Result files that came out identical when rebuilt | 9 of 10 (the tenth: same numbers, one new table) | [README.md](../../README.md) |
| Other fires used for tuning the hybrid | 12 (seeds 1000-1011) | [README.md](../../README.md) |
| Runs in the comparison (40 fires x 2 plans x 2 winds x 2 readings) | 320 | [full_metrics.csv](../results/full_metrics.csv) |

## Charts

Drawn by `scripts/pitch_charts.py` straight from the result files.

| Chart | File |
|---|---|
| Burned area per fire, worst 10% highlighted | [1_burned_area_per_fire.png](1_burned_area_per_fire.png) |
| Average and worst 10% | [2_average_and_worst_fires.png](2_average_and_worst_fires.png) |
| Containment time and distance | [3_time_and_distance.png](3_time_and_distance.png) |
| Finding the fire when sensors are late or wrong | [4_blackout_finding_the_fire.png](4_blackout_finding_the_fire.png) |
| Data cleaning | [5_data_cleaning.png](5_data_cleaning.png) |
| Learned model against our formula | [6_sensor_match.png](6_sensor_match.png) |
