# Blackout results on CAL01

Every checkpoint uses only packets that had arrived by then (`available_step <= checkpoint`). All 4,096 cells are scored.

- **naive**: the latest heat reading of each cell, no model
- **engine only**: 200 simulated fires from the start cell, no heat readings
- **filter**: 200 particles + heat readings; mean ± std over 5 random seeds

Brier and log loss: lower is better. AUC: higher is better, 0.5 = guessing.

## burning_now

| Checkpoint | True cells | Expected by filter | naive: Brier | engine only: Brier | filter: Brier | naive: AUC | engine only: AUC | filter: AUC | naive: Log loss | engine only: Log loss | filter: Log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 94 | 85 | 0.060 | 0.016 | 0.013 ± 0.000 | 0.665 | 0.975 | 0.989 ± 0.001 | 0.251 | 0.054 | 0.041 ± 0.001 |
| 30 | 209 | 193 | 0.096 | 0.043 | 0.029 ± 0.001 | 0.620 | 0.905 | 0.971 ± 0.002 | 0.424 | 0.138 | 0.091 ± 0.002 |
| 42 | 338 | 274 | 0.133 | 0.072 | 0.045 ± 0.001 | 0.581 | 0.802 | 0.953 ± 0.005 | 0.622 | 0.237 | 0.143 ± 0.004 |
| 54 | 404 | 336 | 0.170 | 0.083 | 0.061 ± 0.002 | 0.501 | 0.752 | 0.926 ± 0.006 | 0.826 | 0.284 | 0.190 ± 0.008 |
| 66 | 398 | 275 | 0.188 | 0.083 | 0.068 ± 0.002 | 0.399 | 0.799 | 0.894 ± 0.008 | 0.925 | 0.283 | 0.229 ± 0.010 |
| **mean** | | | **0.129** | **0.060** | **0.043** | **0.553** | **0.847** | **0.946** | **0.610** | **0.199** | **0.139** |

## affected_now

| Checkpoint | True cells | Expected by filter | naive: Brier | engine only: Brier | filter: Brier | naive: AUC | engine only: AUC | filter: AUC | naive: Log loss | engine only: Log loss | filter: Log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 170 | 155 | 0.068 | 0.013 | 0.011 ± 0.000 | 0.675 | 0.996 | 0.996 ± 0.000 | 0.309 | 0.046 | 0.035 ± 0.001 |
| 30 | 569 | 547 | 0.130 | 0.034 | 0.022 ± 0.000 | 0.671 | 0.992 | 0.994 ± 0.000 | 0.645 | 0.117 | 0.073 ± 0.001 |
| 42 | 1211 | 1150 | 0.213 | 0.067 | 0.035 ± 0.001 | 0.687 | 0.982 | 0.991 ± 0.001 | 1.091 | 0.222 | 0.116 ± 0.004 |
| 54 | 2060 | 1906 | 0.338 | 0.094 | 0.057 ± 0.005 | 0.658 | 0.967 | 0.982 ± 0.002 | 1.808 | 0.306 | 0.182 ± 0.014 |
| 66 | 2920 | 2734 | 0.455 | 0.084 | 0.065 ± 0.003 | 0.642 | 0.962 | 0.968 ± 0.001 | 2.447 | 0.277 | 0.212 ± 0.010 |
| **mean** | | | **0.241** | **0.058** | **0.038** | **0.667** | **0.980** | **0.986** | **1.260** | **0.194** | **0.124** |

## new_affected_3

| Checkpoint | True cells | Expected by filter | naive: Brier | engine only: Brier | filter: Brier | naive: AUC | engine only: AUC | filter: AUC | naive: Log loss | engine only: Log loss | filter: Log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 73 | 74 | 0.026 | 0.015 | 0.012 ± 0.000 | 0.743 | 0.966 | 0.985 ± 0.001 | 0.132 | 0.052 | 0.039 ± 0.001 |
| 30 | 127 | 148 | 0.043 | 0.029 | 0.024 ± 0.001 | 0.671 | 0.877 | 0.953 ± 0.004 | 0.187 | 0.107 | 0.079 ± 0.003 |
| 42 | 229 | 195 | 0.069 | 0.051 | 0.038 ± 0.000 | 0.520 | 0.793 | 0.942 ± 0.004 | 0.287 | 0.185 | 0.124 ± 0.003 |
| 54 | 226 | 227 | 0.074 | 0.051 | 0.045 ± 0.001 | 0.507 | 0.730 | 0.896 ± 0.009 | 0.289 | 0.194 | 0.148 ± 0.005 |
| 66 | 242 | 151 | 0.085 | 0.053 | 0.046 ± 0.001 | 0.364 | 0.835 | 0.908 ± 0.005 | 0.329 | 0.197 | 0.160 ± 0.004 |
| **mean** | | | **0.060** | **0.040** | **0.033** | **0.561** | **0.840** | **0.937** | **0.245** | **0.147** | **0.110** |

## new_affected_6

| Checkpoint | True cells | Expected by filter | naive: Brier | engine only: Brier | filter: Brier | naive: AUC | engine only: AUC | filter: AUC | naive: Log loss | engine only: Log loss | filter: Log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 172 | 162 | 0.044 | 0.027 | 0.020 ± 0.000 | 0.710 | 0.968 | 0.986 ± 0.001 | 0.183 | 0.087 | 0.062 ± 0.001 |
| 30 | 275 | 304 | 0.069 | 0.057 | 0.039 ± 0.002 | 0.647 | 0.885 | 0.958 ± 0.004 | 0.260 | 0.180 | 0.121 ± 0.005 |
| 42 | 415 | 412 | 0.106 | 0.088 | 0.059 ± 0.002 | 0.467 | 0.788 | 0.932 ± 0.005 | 0.408 | 0.279 | 0.185 ± 0.006 |
| 54 | 422 | 450 | 0.109 | 0.086 | 0.066 ± 0.002 | 0.484 | 0.761 | 0.913 ± 0.008 | 0.392 | 0.287 | 0.204 ± 0.007 |
| 66 | 409 | 271 | 0.116 | 0.081 | 0.061 ± 0.003 | 0.354 | 0.870 | 0.934 ± 0.005 | 0.422 | 0.263 | 0.193 ± 0.007 |
| **mean** | | | **0.089** | **0.068** | **0.049** | **0.532** | **0.855** | **0.945** | **0.333** | **0.219** | **0.153** |

## Filter improvement: before and after

Two changes were kept: **200 particles** instead of 100, and a cell with **own readings from the last 12 steps** listens to them fully, not only together with its whole map tile.

Effective sample size (ESS, how many particles really count) in the weakest tile, one run up to step 66: lowest 17 of 100 before, 42 of 200 after; typical 59 before, 111 after.

Same 5 random seeds for both. 'All maps' = average of the four questions.

| Checkpoint | Burning: Brier before | after | Burning: AUC before | after | All maps: Brier before | after | All maps: AUC before | after | Burning cells expected before | after | true |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 0.0130 | 0.0127 | 0.9867 | 0.9885 | 0.0141 | 0.0137 | 0.9875 | 0.9890 | 97 | 85 | 94 |
| 30 | 0.0298 | 0.0289 | 0.9689 | 0.9710 | 0.0292 | 0.0286 | 0.9679 | 0.9690 | 200 | 193 | 209 |
| 42 | 0.0468 | 0.0447 | 0.9458 | 0.9528 | 0.0458 | 0.0440 | 0.9499 | 0.9542 | 286 | 274 | 338 |
| 54 | 0.0653 | 0.0612 | 0.9082 | 0.9259 | 0.0614 | 0.0572 | 0.9169 | 0.9294 | 334 | 336 | 404 |
| 66 | 0.0696 | 0.0683 | 0.8867 | 0.8939 | 0.0620 | 0.0601 | 0.9208 | 0.9261 | 299 | 275 | 398 |
| **mean** | **0.0449** | **0.0432** | **0.9392** | **0.9464** | **0.0425** | **0.0407** | **0.9486** | **0.9535** | | | |

Average of the 5 checkpoints for each question:

| Question | Brier before | after | AUC before | after |
|---|---|---|---|---|
| burning_now | 0.045 | 0.043 | 0.939 | 0.946 |
| affected_now | 0.042 | 0.038 | 0.983 | 0.986 |
| new_affected_3 | 0.033 | 0.033 | 0.932 | 0.937 |
| new_affected_6 | 0.050 | 0.049 | 0.940 | 0.945 |

### Held-out test (leave one checkpoint out)

For each checkpoint the best of 56 candidates was chosen on the other four and scored on this one. The sensor levels were learned without the held-out answers too. 3 random seeds, average of all four questions.

| Held-out checkpoint | Chosen on the other four | Brier before | Brier after | AUC before | AUC after | Burning before | Burning after | Burning true |
|---|---|---|---|---|---|---|---|---|
| 18 | 200 particles + own readings, 12 steps | 0.0141 | 0.0138 | 0.988 | 0.989 | 97 | 82 | 94 |
| 30 | smooth + noise + jitter + 200 + own readings, 12 steps | 0.0283 | 0.0283 | 0.971 | 0.970 | 201 | 190 | 209 |
| 42 | smooth + noise + jitter + 200 + own readings, 12 steps | 0.0458 | 0.0446 | 0.948 | 0.953 | 283 | 272 | 338 |
| 54 | 200 particles + own readings, 12 steps | 0.0598 | 0.0580 | 0.920 | 0.926 | 333 | 333 | 404 |
| 66 | 200 particles + own readings, 12 steps | 0.0609 | 0.0603 | 0.924 | 0.926 | 291 | 276 | 398 |
| **mean** | | **0.0418** | **0.0410** | **0.950** | **0.953** | | | |

**The count of burning cells is NOT fixed.** The maps are better, but the total is not: at step 66 it even dropped a little further below the truth (table above). What we tried:

| Idea | Result |
|---|---|
| More particles (200) | Kept: chosen in all 5 held-out rounds |
| Own recent readings count fully | Kept: chosen in all 5 held-out rounds |
| 2+ agreeing hot sources = burning | Not kept: it happens for only 5 cells in all checkpoints (last 3 steps), and only 1 of them was really burning |
| Random changes to burn time and spread rate, smoother sensor levels | Not kept: chosen in only 2 of 5 rounds |
| Spread rate pulled back to normal | Not kept: never chosen |
| Cells burn 5-6 or 5-7 steps instead of 4-5 | Not kept: gives 383-398 burning cells at step 66 (true 398), but too many at steps 18, 30 and 54, and it was never chosen in the held-out test |

## Read this with care

- The spread model was trained on the historical fires only, but its burn time (4-5 steps) was measured on CAL01. So CAL01 is an easier exam than a new fire, and BLIND01 and BLIND02 may score lower.
- The sensor reliability also comes from CAL01. The checkpoint being scored was left out each time, but the other four belong to the same fire.
- Tile, radius and trust were chosen on made-up fires (`blackout/tune.py`), not on CAL01. The number of particles and the own-readings rule were chosen on CAL01, with the held-out test above.
- After the checkpoint the wind is assumed to stay as last known.
