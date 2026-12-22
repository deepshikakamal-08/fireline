# Blackout results on CAL01

Every checkpoint uses only packets that had arrived by then (`available_step <= checkpoint`). All 4,096 cells are scored.

- **naive**: the latest heat reading of each cell, no model
- **engine only**: 100 simulated fires from the start cell, no heat readings
- **filter**: 100 particles + heat readings; mean ± std over 5 random seeds

Brier and log loss: lower is better. AUC: higher is better, 0.5 = guessing.

## burning_now

| Checkpoint | True cells | Expected by filter | naive: Brier | engine only: Brier | filter: Brier | naive: AUC | engine only: AUC | filter: AUC | naive: Log loss | engine only: Log loss | filter: Log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 94 | 97 | 0.060 | 0.017 | 0.013 ± 0.001 | 0.665 | 0.974 | 0.987 ± 0.002 | 0.251 | 0.057 | 0.044 ± 0.002 |
| 30 | 209 | 200 | 0.096 | 0.042 | 0.030 ± 0.001 | 0.620 | 0.906 | 0.969 ± 0.004 | 0.424 | 0.138 | 0.095 ± 0.004 |
| 42 | 338 | 286 | 0.133 | 0.072 | 0.047 ± 0.000 | 0.581 | 0.801 | 0.946 ± 0.006 | 0.622 | 0.237 | 0.151 ± 0.003 |
| 54 | 404 | 334 | 0.170 | 0.084 | 0.065 ± 0.004 | 0.501 | 0.746 | 0.908 ± 0.014 | 0.826 | 0.287 | 0.207 ± 0.012 |
| 66 | 398 | 299 | 0.188 | 0.083 | 0.070 ± 0.001 | 0.399 | 0.789 | 0.887 ± 0.005 | 0.925 | 0.284 | 0.233 ± 0.005 |
| **mean** | | | **0.129** | **0.060** | **0.045** | **0.553** | **0.843** | **0.939** | **0.610** | **0.201** | **0.146** |

## affected_now

| Checkpoint | True cells | Expected by filter | naive: Brier | engine only: Brier | filter: Brier | naive: AUC | engine only: AUC | filter: AUC | naive: Log loss | engine only: Log loss | filter: Log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 170 | 168 | 0.068 | 0.013 | 0.011 ± 0.001 | 0.675 | 0.996 | 0.996 ± 0.001 | 0.309 | 0.049 | 0.039 ± 0.002 |
| 30 | 569 | 546 | 0.130 | 0.034 | 0.024 ± 0.002 | 0.671 | 0.992 | 0.993 ± 0.001 | 0.645 | 0.119 | 0.079 ± 0.004 |
| 42 | 1211 | 1160 | 0.213 | 0.066 | 0.038 ± 0.002 | 0.687 | 0.982 | 0.988 ± 0.001 | 1.091 | 0.222 | 0.129 ± 0.005 |
| 54 | 2060 | 1881 | 0.338 | 0.094 | 0.065 ± 0.006 | 0.658 | 0.966 | 0.977 ± 0.004 | 1.808 | 0.304 | 0.209 ± 0.014 |
| 66 | 2920 | 2759 | 0.455 | 0.084 | 0.070 ± 0.005 | 0.642 | 0.961 | 0.962 ± 0.008 | 2.447 | 0.277 | 0.234 ± 0.024 |
| **mean** | | | **0.241** | **0.058** | **0.042** | **0.667** | **0.979** | **0.983** | **1.260** | **0.194** | **0.138** |

## new_affected_3

| Checkpoint | True cells | Expected by filter | naive: Brier | engine only: Brier | filter: Brier | naive: AUC | engine only: AUC | filter: AUC | naive: Log loss | engine only: Log loss | filter: Log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 73 | 81 | 0.026 | 0.015 | 0.012 ± 0.000 | 0.743 | 0.962 | 0.983 ± 0.002 | 0.132 | 0.053 | 0.041 ± 0.001 |
| 30 | 127 | 148 | 0.043 | 0.029 | 0.024 ± 0.001 | 0.671 | 0.878 | 0.952 ± 0.005 | 0.187 | 0.107 | 0.080 ± 0.003 |
| 42 | 229 | 198 | 0.069 | 0.051 | 0.038 ± 0.000 | 0.520 | 0.790 | 0.937 ± 0.005 | 0.287 | 0.185 | 0.126 ± 0.002 |
| 54 | 226 | 221 | 0.074 | 0.051 | 0.046 ± 0.002 | 0.507 | 0.726 | 0.882 ± 0.015 | 0.289 | 0.196 | 0.158 ± 0.006 |
| 66 | 242 | 165 | 0.085 | 0.053 | 0.046 ± 0.001 | 0.364 | 0.822 | 0.905 ± 0.007 | 0.329 | 0.199 | 0.159 ± 0.005 |
| **mean** | | | **0.060** | **0.040** | **0.033** | **0.561** | **0.836** | **0.932** | **0.245** | **0.148** | **0.113** |

## new_affected_6

| Checkpoint | True cells | Expected by filter | naive: Brier | engine only: Brier | filter: Brier | naive: AUC | engine only: AUC | filter: AUC | naive: Log loss | engine only: Log loss | filter: Log loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 18 | 172 | 174 | 0.044 | 0.028 | 0.020 ± 0.001 | 0.710 | 0.966 | 0.985 ± 0.001 | 0.183 | 0.089 | 0.064 ± 0.002 |
| 30 | 275 | 305 | 0.069 | 0.056 | 0.039 ± 0.002 | 0.647 | 0.886 | 0.957 ± 0.006 | 0.260 | 0.179 | 0.122 ± 0.006 |
| 42 | 415 | 414 | 0.106 | 0.087 | 0.060 ± 0.002 | 0.467 | 0.787 | 0.929 ± 0.003 | 0.408 | 0.278 | 0.190 ± 0.004 |
| 54 | 422 | 432 | 0.109 | 0.087 | 0.069 ± 0.004 | 0.484 | 0.760 | 0.901 ± 0.013 | 0.392 | 0.288 | 0.217 ± 0.011 |
| 66 | 409 | 292 | 0.116 | 0.081 | 0.062 ± 0.002 | 0.354 | 0.864 | 0.930 ± 0.008 | 0.422 | 0.263 | 0.197 ± 0.010 |
| **mean** | | | **0.089** | **0.068** | **0.050** | **0.532** | **0.853** | **0.940** | **0.333** | **0.220** | **0.158** |

## Read this with care

- The spread model was trained on the historical fires only, but its burn time (4-5 steps) was measured on CAL01. So CAL01 is an easier exam than a new fire, and BLIND01 and BLIND02 may score lower.
- The sensor reliability also comes from CAL01. The checkpoint being scored was left out each time, but the other four belong to the same fire.
- The filter settings {'tile': 32, 'radius': 4.0, 'trust': 0.25} were chosen on made-up fires (`blackout/tune.py`), not on CAL01.
- After the checkpoint the wind is assumed to stay as last known.
