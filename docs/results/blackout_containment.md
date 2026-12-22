# Fighting the fire without seeing it

Hybrid strategy, 40 fires per row (seeds 200-239), ML fire engine, 6 official units, 10 hours. Mean ± std.

Extra burned = compared with the true map on the same fires, with its 95% range.

| Area rule | Wind | Map given to the units | Burned (ha) | Extra burned (ha) | Contained | Time to containment (min) | Walked (km) |
|---|---|---|---|---|---|---|---|
| 3x3 only | A | true fire | 745 ± 400 | - | 2/40 (5%) | 115 ± 25 | 52 |
| 3x3 only | A | particle filter | 836 ± 418 | +91 (-29 to +211) | 4/40 (10%) | 295 ± 189 | 54 |
| 3x3 only | A | sensors only | 1930 ± 231 | +1185 (+1073 to +1297) | 0/40 (0%) | never | 59 |
| 3x3 only | B | true fire | 763 ± 545 | - | 5/40 (12%) | 256 ± 124 | 51 |
| 3x3 only | B | particle filter | 899 ± 523 | +136 (-50 to +322) | 3/40 (8%) | 200 ± 108 | 54 |
| 3x3 only | B | sensors only | 2177 ± 252 | +1414 (+1259 to +1568) | 0/40 (0%) | never | 58 |
| up to full capacity | A | true fire | 273 ± 312 | - | 25/40 (62%) | 202 ± 146 | 39 |
| up to full capacity | A | particle filter | 344 ± 268 | +71 (-12 to +154) | 16/40 (40%) | 199 ± 154 | 48 |
| up to full capacity | A | sensors only | 1772 ± 257 | +1499 (+1405 to +1593) | 0/40 (0%) | never | 60 |
| up to full capacity | B | true fire | 188 ± 261 | - | 32/40 (80%) | 226 ± 127 | 36 |
| up to full capacity | B | particle filter | 231 ± 300 | +43 (-38 to +125) | 28/40 (70%) | 232 ± 108 | 42 |
| up to full capacity | B | sensors only | 2065 ± 283 | +1877 (+1773 to +1982) | 0/40 (0%) | never | 59 |

Wind A: official weather. Wind B: official + shift to north at step 20.

## What is assumed

- The sensors are made up: real CAL01 schedule and delays, real CAL01 noise, simulated fire.
- The filter uses the same spread model as the simulated fire. A real fire will differ more, so the real cost of not knowing is probably higher.
- Crews see the real fire within 3 cells and remember it for 30 minutes. They report which cells they treated. The wind is known.
