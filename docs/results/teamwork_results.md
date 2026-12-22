# Teamwork: crews side by side

The hybrid plan with one change: firebreak targets may be 3 cells apart, not 6, so the crews' 3x3 firebreaks join into one line. The same 40 test fires (seeds 200-239), 10 hours.

| Area rule | Wind | Strategy | Burned area (ha) | Worst 10% (ha) | Contained | Time until out, 600 if never (min) | Total distance (km) |
|---|---|---|---|---|---|---|---|
| 3x3 only | A | baseline | 1495 ± 577 | 2138 | 2/40 | 575 | 41.6 |
| 3x3 only | A | hybrid | 745 ± 400 | 1407 | 2/40 | 576 | 52.2 |
| 3x3 only | A | teamwork | 578 ± 361 | 1077 | 10/40 | 553 | 52.3 |
| 3x3 only | B | baseline | 1795 ± 689 | 2543 | 2/40 | 575 | 40.0 |
| 3x3 only | B | hybrid | 763 ± 545 | 1595 | 5/40 | 557 | 50.5 |
| 3x3 only | B | teamwork | 486 ± 437 | 1178 | 14/40 | 516 | 48.4 |
| up to full capacity | A | baseline | 474 ± 590 | 1246 | 23/40 | 357 | 37.0 |
| up to full capacity | A | hybrid | 273 ± 312 | 705 | 25/40 | 352 | 38.9 |
| up to full capacity | A | teamwork | 171 ± 307 | 317 | 36/40 | 283 | 35.1 |
| up to full capacity | B | baseline | 340 ± 573 | 1285 | 31/40 | 298 | 34.1 |
| up to full capacity | B | hybrid | 188 ± 261 | 527 | 32/40 | 300 | 36.1 |
| up to full capacity | B | teamwork | 117 ± 223 | 148 | 38/40 | 227 | 31.5 |

## Teamwork against the others, on the same fires

Below 0 = teamwork needs less. In brackets: 95% range. If it includes 0, the difference is not certain.

| Area rule | Wind | Teamwork minus | Burned area (ha) | Time until out (min) | Total distance (km) | Burned less / same / more |
|---|---|---|---|---|---|---|
| 3x3 only | A | baseline | -917 (-1054 to -779) | -22 (-45 to +0) | +10.7 (+8.5 to +12.9) | 38 / 1 / 1 |
| 3x3 only | A | hybrid | -167 (-260 to -74) | -23 (-45 to -0) | +0.1 (-1.7 to +1.9) | 28 / 2 / 10 |
| 3x3 only | B | baseline | -1309 (-1494 to -1125) | -60 (-95 to -25) | +8.3 (+5.6 to +11.1) | 38 / 1 / 1 |
| 3x3 only | B | hybrid | -277 (-435 to -119) | -42 (-75 to -8) | -2.1 (-4.8 to +0.5) | 30 / 2 / 8 |
| up to full capacity | A | baseline | -303 (-425 to -181) | -74 (-130 to -18) | -1.8 (-5.3 to +1.6) | 23 / 6 / 11 |
| up to full capacity | A | hybrid | -102 (-182 to -21) | -68 (-110 to -26) | -3.7 (-6.4 to -1.1) | 18 / 18 / 4 |
| up to full capacity | B | baseline | -224 (-362 to -86) | -71 (-116 to -26) | -2.6 (-5.0 to -0.2) | 22 / 6 / 12 |
| up to full capacity | B | hybrid | -71 (-158 to +15) | -73 (-112 to -34) | -4.6 (-7.2 to -2.0) | 18 / 18 / 4 |

## How we chose it, and what to be careful with

We tried 11 settings on 12 training fires (seeds 1000-1011), never on the test fires. The rule was the lowest average time until
the fire is out. Two settings tied at 449 minutes; we took the simpler one, which changes only the spacing. Then we ran the 40 test
fires once.

| Spacing (cells) | Weight of an important target (min) | Direct attack up to (cells) | Average time until out, training fires (min) |
|---|---|---|---|
| 6 (hybrid) | 30 | 15 | 514 |
| 6 | 10 | 15 | 514 |
| 6 | 3 | 15 | 514 |
| 6 | 10 | 30 | 525 |
| 5 | 10 | 15 | 474 |
| 4 | 30 | 15 | 468 |
| 4 | 10 | 15 | 464 |
| 4 | 3 | 15 | 467 |
| **3 (teamwork)** | **30** | **15** | **449** |
| 3 | 10 | 15 | 449 |
| 3 | 3 | 15 | 457 |

- With the 3x3 area the crews still walk 8 to 11 km more than the baseline. With official wind the shorter time against the
  baseline is not certain there (-45 to +0 minutes).
- With full capacity and official wind the shorter distance is not certain (-5.3 to +1.6 km).
- All fires share one map, one start cell and one weather day, and the planner uses the same fire model as the simulated fire.
- The recorded fires in the app, the Blackout tests and the other result files use the hybrid with spacing 6.
