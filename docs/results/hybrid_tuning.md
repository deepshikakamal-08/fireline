# Hybrid: choosing the switch size

12 training fires (seeds 1000-1011) x 2 wind cases, ML fire engine. Burned area in ha, mean ± std; share of runs contained.

| Direct attack while burning cells <= | Unit picks | 3x3 only | Up to full capacity |
|---|---|---|---|
| 0 (always firebreaks) | - | 1191 ± 465 ha, 4% | 776 ± 451 ha, 17% |
| 5 | nearest | 974 ± 545 ha, 4% | 483 ± 418 ha, 50% |
| 10 | nearest | 1006 ± 504 ha, 0% | 509 ± 408 ha, 50% |
| 15 | nearest | 820 ± 440 ha, 0% | 323 ± 269 ha, 62% |
| 25 | nearest | 830 ± 391 ha, 0% | 345 ± 261 ha, 67% |
| 35 | nearest | 1081 ± 373 ha, 0% | 467 ± 399 ha, 50% |
| 50 | nearest | 1272 ± 438 ha, 0% | 512 ± 394 ha, 46% |
| 100 | nearest | 1445 ± 380 ha, 0% | 614 ± 464 ha, 42% |
| no limit (always direct) | nearest | 1763 ± 407 ha, 0% | 678 ± 528 ha, 38% |
| 5 | spread | 974 ± 545 ha, 4% | 483 ± 418 ha, 50% |
| 10 | spread | 1005 ± 505 ha, 0% | 506 ± 408 ha, 46% |
| 15 | spread | **794 ± 439 ha, 4%** | **305 ± 266 ha, 71%** |
| 25 | spread | 796 ± 427 ha, 4% | 316 ± 273 ha, 67% |
| 35 | spread | 1092 ± 352 ha, 0% | 441 ± 370 ha, 58% |
| 50 | spread | 1229 ± 416 ha, 4% | 514 ± 456 ha, 50% |
| 100 | spread | 1504 ± 404 ha, 0% | 612 ± 515 ha, 42% |
| no limit (always direct) | spread | 1778 ± 400 ha, 0% | 685 ± 581 ha, 42% |

Chosen: 3x3 only -> (15, 'spread'), full capacity -> (15, 'spread')
