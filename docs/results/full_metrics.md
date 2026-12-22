# Official evaluation criteria: baseline vs hybrid

The same 40 fires for both (seeds 200-239), ML fire engine, 6 official units, 10 hours. Mean ± std over the fires. Nothing was tuned for these numbers.

| Area rule | Wind | Strategy | Burned area (ha) | Median (ha) | Worst 10% (ha) | Burned less in | Contained | Containment time (min) | Total distance (km) | Distance per deployment (km) |
|---|---|---|---|---|---|---|---|---|---|---|
| 3x3 only | A | baseline | 1495 ± 577 | 1524 | 2138 | 1/40 | 2/40 (5%) | 105 ± 35 | 41.6 ± 4.2 | 1.20 ± 1.78 |
| 3x3 only | A | hybrid | 745 ± 400 | 622 | 1407 | 38/40 | 2/40 (5%) | 115 ± 25 | 52.2 ± 7.1 | 1.36 ± 1.14 |
| 3x3 only | B | baseline | 1795 ± 689 | 1977 | 2543 | 2/40 | 2/40 (5%) | 105 ± 35 | 40.0 ± 3.9 | 1.14 ± 1.79 |
| 3x3 only | B | hybrid | 763 ± 545 | 586 | 1595 | 37/40 | 5/40 (12%) | 256 ± 124 | 50.5 ± 8.6 | 1.36 ± 1.15 |
| up to full capacity | A | baseline | 474 ± 590 | 84 | 1246 | 15/40 | 23/40 (57%) | 178 ± 117 | 37.0 ± 10.7 | 2.62 ± 2.42 |
| up to full capacity | A | hybrid | 273 ± 312 | 73 | 705 | 19/40 | 25/40 (62%) | 202 ± 146 | 38.9 ± 13.2 | 2.44 ± 1.65 |
| up to full capacity | B | baseline | 340 ± 573 | 76 | 1285 | 18/40 | 31/40 (78%) | 211 ± 111 | 34.1 ± 8.8 | 2.71 ± 2.36 |
| up to full capacity | B | hybrid | 188 ± 261 | 72 | 527 | 16/40 | 32/40 (80%) | 226 ± 127 | 36.1 ± 11.8 | 2.51 ± 1.60 |

- **Worst 10%:** the 90th percentile. One fire in ten burns more than this.
- **Burned less in:** number of fires in which this strategy burned less than the other one.
- **Containment time:** first step with zero burning cells. Only contained fires count, so always read it together with the share of contained fires.
- **Total distance:** the paths walked by all 6 units together, until the fire is contained or 10 hours are over.
- **Deployment:** one unit treats cells once. Distance per deployment = total distance / deployments of that fire.
- Wind A: official weather. Wind B: official + shift to north at step 20.

## How much less the hybrid burns

Reduction of the mean, the median and the worst 10%. Then: in how many single fires each strategy is better.

| Area rule | Wind | Mean | Median | Worst 10% | Hybrid better | Same | Baseline better |
|---|---|---|---|---|---|---|---|
| 3x3 only | A | 50% | 59% | 34% | 38 | 1 | 1 |
| 3x3 only | B | 57% | 70% | 37% | 37 | 1 | 2 |
| up to full capacity | A | 42% | 14% | 43% | 19 | 6 | 15 |
| up to full capacity | B | 45% | 5% | 59% | 16 | 6 | 18 |

## Hybrid minus baseline, on the same fires

In brackets: 95% range. If it includes 0, the difference is not certain. Below 0 = the hybrid needs less.

| Area rule | Wind | Burned area (ha) | Total distance (km) | Distance per deployment (km) | Hybrid walked less in | Contained by both | Their time: baseline (min) | hybrid (min) | difference (min) |
|---|---|---|---|---|---|---|---|---|---|
| 3x3 only | A | -750 (-894 to -606) | +10.6 (+9.0 to +12.1) | +0.16 (-0.05 to +0.36) | 1/40 | 2 | 105 ± 35 | 115 ± 25 | too few fires |
| 3x3 only | B | -1032 (-1217 to -848) | +10.5 (+8.4 to +12.5) | +0.22 (+0.01 to +0.44) | 3/40 | 2 | 105 ± 35 | 115 ± 25 | too few fires |
| up to full capacity | A | -201 (-341 to -61) | +1.9 (-2.1 to +5.8) | -0.18 (-0.60 to +0.25) | 13/40 | 18 | 139 ± 70 | 189 ± 148 | +49 (-11 to +110) |
| up to full capacity | B | -152 (-312 to +7) | +2.0 (-1.2 to +5.1) | -0.20 (-0.61 to +0.21) | 18/40 | 26 | 185 ± 100 | 194 ± 103 | +9 (-32 to +50) |

The last columns compare the time only on fires that both strategies contained. Otherwise a strategy that also contains difficult fires, which take longer, would look slow.
