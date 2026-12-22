# Official evaluation criteria: baseline vs hybrid

The same 40 fires for both (seeds 200-239), ML fire engine, 6 official units, 10 hours. Mean ± std over the fires. Nothing was tuned for these numbers.

| Area rule | Wind | Strategy | Burned area (ha) | Contained | Containment time (min) | Total distance (km) | Deployments | Distance per deployment (km) |
|---|---|---|---|---|---|---|---|---|
| 3x3 only | A | baseline | 1495 ± 577 | 2/40 (5%) | 105 ± 35 | 41.6 ± 4.2 | 47 ± 10 | 1.20 ± 1.78 |
| 3x3 only | A | hybrid | 745 ± 400 | 2/40 (5%) | 115 ± 25 | 52.2 ± 7.1 | 45 ± 10 | 1.36 ± 1.14 |
| 3x3 only | B | baseline | 1795 ± 689 | 2/40 (5%) | 105 ± 35 | 40.0 ± 3.9 | 49 ± 10 | 1.14 ± 1.79 |
| 3x3 only | B | hybrid | 763 ± 545 | 5/40 (12%) | 256 ± 124 | 50.5 ± 8.6 | 44 ± 11 | 1.36 ± 1.15 |
| up to full capacity | A | baseline | 474 ± 590 | 23/40 (57%) | 178 ± 117 | 37.0 ± 10.7 | 28 ± 20 | 2.62 ± 2.42 |
| up to full capacity | A | hybrid | 273 ± 312 | 25/40 (62%) | 202 ± 146 | 38.9 ± 13.2 | 26 ± 18 | 2.44 ± 1.65 |
| up to full capacity | B | baseline | 340 ± 573 | 31/40 (78%) | 211 ± 111 | 34.1 ± 8.8 | 23 ± 17 | 2.71 ± 2.36 |
| up to full capacity | B | hybrid | 188 ± 261 | 32/40 (80%) | 226 ± 127 | 36.1 ± 11.8 | 21 ± 15 | 2.51 ± 1.60 |

- **Containment time:** first step with zero burning cells. Only contained fires count, so always read it together with the share of contained fires.
- **Total distance:** the paths walked by all 6 units together, until the fire is contained or 10 hours are over.
- **Deployment:** one unit treats cells once. Distance per deployment = total distance / deployments of that fire.
- Wind A: official weather. Wind B: official + shift to north at step 20.

## Hybrid minus baseline, on the same fires

In brackets: 95% range. If it includes 0, the difference is not certain. Below 0 = the hybrid needs less.

| Area rule | Wind | Burned area (ha) | Total distance (km) | Distance per deployment (km) | Hybrid walked less in | Contained by both | Their time: baseline (min) | hybrid (min) | difference (min) |
|---|---|---|---|---|---|---|---|---|---|
| 3x3 only | A | -750 (-894 to -606) | +10.6 (+9.0 to +12.1) | +0.16 (-0.05 to +0.36) | 1/40 | 2 | 105 ± 35 | 115 ± 25 | too few fires |
| 3x3 only | B | -1032 (-1217 to -848) | +10.5 (+8.4 to +12.5) | +0.22 (+0.01 to +0.44) | 3/40 | 2 | 105 ± 35 | 115 ± 25 | too few fires |
| up to full capacity | A | -201 (-341 to -61) | +1.9 (-2.1 to +5.8) | -0.18 (-0.60 to +0.25) | 13/40 | 18 | 139 ± 70 | 189 ± 148 | +49 (-11 to +110) |
| up to full capacity | B | -152 (-312 to +7) | +2.0 (-1.2 to +5.1) | -0.20 (-0.61 to +0.21) | 18/40 | 26 | 185 ± 100 | 194 ± 103 | +9 (-32 to +50) |

The last columns compare the time only on fires that both strategies contained. Otherwise a strategy that also contains difficult fires, which take longer, would look slow.
