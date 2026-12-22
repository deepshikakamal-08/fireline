# Baseline vs optimised vs hybrid

40 new fires per row (seeds 200-239), ML fire engine, 6 official units, 10 hours. Mean ± std.

Hybrid rule from the training fires: 3x3 only -> (15, 'spread'), up to full capacity -> (15, 'spread'). No units, official weather: 2388 ha.

Time to containment counts contained runs only, so read it together with the rate.
Difference = burned area minus baseline on the same fires, with its 95% range. Below 0 is better.

| Area rule | Wind | Strategy | Burned (ha) | Contained | Time to containment (min) | Difference vs baseline (ha) | Burned less in | Cells treated | Walked (km) |
|---|---|---|---|---|---|---|---|---|---|
| 3x3 only | A | baseline | 1495 ± 577 | 2/40 (5%) | 105 ± 35 | - | - | 137 | 42 |
| 3x3 only | A | optimised | 1400 ± 453 | 1/40 (2%) | 550 ± 0 | -95 (-280 to +90) | 23/40 | 276 | 49 |
| 3x3 only | A | optimised + no waiting | 1338 ± 464 | 1/40 (2%) | 580 ± 0 | -157 (-322 to +8) | 25/40 | 286 | 51 |
| 3x3 only | A | hybrid | 745 ± 400 | 2/40 (5%) | 115 ± 25 | -750 (-894 to -606) | 38/40 | 274 | 52 |
| 3x3 only | B | baseline | 1795 ± 689 | 2/40 (5%) | 105 ± 35 | - | - | 128 | 40 |
| 3x3 only | B | optimised | 1427 ± 647 | 1/40 (2%) | 380 ± 0 | -368 (-603 to -133) | 27/40 | 283 | 47 |
| 3x3 only | B | optimised + no waiting | 1343 ± 575 | 0/40 (0%) | never | -452 (-656 to -249) | 32/40 | 302 | 49 |
| 3x3 only | B | hybrid | 763 ± 545 | 5/40 (12%) | 256 ± 124 | -1032 (-1217 to -848) | 37/40 | 273 | 51 |
| up to full capacity | A | baseline | 474 ± 590 | 23/40 (57%) | 178 ± 117 | - | - | 192 | 37 |
| up to full capacity | A | optimised | 941 ± 543 | 5/40 (12%) | 506 ± 122 | +467 (+225 to +709) | 10/40 | 353 | 46 |
| up to full capacity | A | optimised + no waiting | 903 ± 488 | 2/40 (5%) | 415 ± 145 | +429 (+214 to +645) | 8/40 | 375 | 47 |
| up to full capacity | A | hybrid | 273 ± 312 | 25/40 (62%) | 202 ± 146 | -201 (-341 to -61) | 19/40 | 222 | 39 |
| up to full capacity | B | baseline | 340 ± 573 | 31/40 (78%) | 211 ± 111 | - | - | 168 | 34 |
| up to full capacity | B | optimised | 836 ± 621 | 12/40 (30%) | 394 ± 96 | +495 (+259 to +732) | 5/40 | 325 | 41 |
| up to full capacity | B | optimised + no waiting | 818 ± 579 | 11/40 (28%) | 385 ± 99 | +478 (+249 to +707) | 6/40 | 332 | 44 |
| up to full capacity | B | hybrid | 188 ± 261 | 32/40 (80%) | 226 ± 127 | -152 (-312 to +7) | 16/40 | 184 | 36 |

'optimised + no waiting' = the current optimised strategy with one fix, to show what the direct attack itself adds.
Wind A: official weather. Wind B: official + shift to north at step 20.
