# Engine vs the official fire CAL01

40 runs per engine, CAL01's own measured wind, no units. Average number of cells (1 cell = 1 ha):

| Engine | Cell burns for | step 18 | step 30 | step 42 | step 54 | step 66 |
|---|---|---|---|---|---|---|
| **Official** affected / burning | | **170 / 94** | **569 / 209** | **1211 / 338** | **2060 / 404** | **2920 / 398** |
| formula | 1-2 steps | 174 / 26 | 429 / 31 | 772 / 50 | 1040 / 17 | 1175 / 18 |
| ml | 1-2 steps | 31 / 3 | 53 / 3 | 73 / 2 | 90 / 1 | 94 / 0 |
| formula | 4-5 steps | 381 / 184 | 1175 / 348 | 2307 / 437 | 3166 / 331 | 3675 / 139 |
| ml | 4-5 steps | 208 / 104 | 683 / 216 | 1465 / 319 | 2447 / 363 | 3228 / 242 |

How close (affected / burning = average size error over the 5 checkpoints):

| Engine | Cell burns for | Affected error | Burning error | Overlap (IoU) | Brier | Died out |
|---|---|---|---|---|---|---|
| formula | 1-2 steps | 34% | 87% | 0.32 | 0.174 | 4/40 |
| ml | 1-2 steps | 92% | 99% | 0.07 | 0.311 | 18/40 |
| formula | 4-5 steps | 80% | 55% | 0.55 | 0.163 | 0/40 |
| ml | 4-5 steps | 19% | 14% | 0.70 | 0.057 | 0/40 |

Overlap: 1 = same shape, 0 = no overlap. Brier: lower is better.
One official fire is a small test: it shows which engine fits CAL01, not every fire.
