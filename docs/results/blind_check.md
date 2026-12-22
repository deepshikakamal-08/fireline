# Held-out check on the blind official fires

**No answer key exists for BLIND01 and BLIND02**, so this uses the noisy heat sensors instead.
On CAL01 a sensor reads hot (> 50%) for 92% of burning cells and, wrongly, for 11% of the others.

AUC: how well the engine's chance of burning separates hot from not-hot readings (0.5 = guessing). Sensor errors keep even a perfect engine well below 1.

| Fire | Wind | Usable readings | Formula engine AUC | ML engine AUC | Truth AUC |
|---|---|---|---|---|---|
| CAL01 | used to set burn time | 18050 | 0.520 | 0.656 | 0.699 (checkpoints) |
| BLIND01 | held out | 18048 | 0.519 | 0.623 | no truth |
| BLIND02 | held out | 18069 | 0.544 | 0.652 | no truth |

Cells burning now, estimated from the fixed ground sensors (readings within 3 steps, corrected for sensor errors) against the engine's average:

| Fire | | step 18 | step 30 | step 42 | step 54 | step 66 |
|---|---|---|---|---|---|---|
| CAL01 | sensor estimate | 58 ± 107 | 154 ± 117 | 132 ± 116 | 339 ± 133 | 336 ± 133 |
| CAL01 | **truth** | **94** | **209** | **338** | **404** | **398** |
| CAL01 | formula engine | 26 | 31 | 50 | 17 | 18 |
| CAL01 | ml engine | 104 | 216 | 319 | 363 | 242 |
| BLIND01 | sensor estimate | -33 ± 95 | 209 ± 123 | 121 ± 113 | 277 ± 129 | 319 ± 134 |
| BLIND01 | formula engine | 27 | 30 | 59 | 56 | 22 |
| BLIND01 | ml engine | 104 | 210 | 322 | 387 | 231 |
| BLIND02 | sensor estimate | 28 ± 101 | 162 ± 119 | 166 ± 119 | 398 ± 138 | 317 ± 133 |
| BLIND02 | formula engine | 33 | 52 | 36 | 40 | 40 |
| BLIND02 | ml engine | 109 | 206 | 317 | 386 | 264 |

Ground sensors on CAL01: hot for 100% of burning and 8% of other cells (from 24 burning readings). ± is the 95% sampling range only.
