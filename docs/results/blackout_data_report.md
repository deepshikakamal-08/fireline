# Blackout data report

Made by `blackout/packets.py`. The raw files are never changed.

## Fixes

| Issue | CAL01 | BLIND01 | BLIND02 | What we did |
|---|---|---|---|---|
| Thermal packets | 20193 | 20119 | 20221 |  |
| - sent twice | 461 | 411 | 482 | removed |
| - in percent | 9127 | 8978 | 9057 | divided by 100 |
| - value missing | 663 | 621 | 639 | dropped |
| - outside 0-1 (-999, -0.35, 1.35, 1.9) | 1019 | 1039 | 1031 | dropped: sensor error |
| - **usable** | 18050 | 18048 | 18069 | weighted by quality_hint, age and conflicts |
| - conflicting with another sensor | 172 | 193 | 197 | flagged, half weight |
| Weather packets | 1369 | 1356 | 1362 |  |
| - sent twice | 55 | 56 | 60 | removed |
| - in km/h | 664 | 657 | 651 | divided by 3.6 |
| - speed missing | 63 | 57 | 57 | ignored, other stations fill in |
| - impossible speed | 66 | 53 | 55 | ignored (valid 0-40 m/s) |
| - direction outside 0-360 | 61 | 61 | 64 | flagged invalid, ignored |
| - direction 'from' | 1202 | 1186 | 1185 | turned into 'towards' |

## Packets still on their way at each checkpoint (never used)

Measured at or before the checkpoint, but arriving later. Thermal / weather:

| Fire | step 18 | step 30 | step 42 | step 54 | step 66 |
|---|---|---|---|---|---|
| CAL01 | 776 / 39 | 595 / 37 | 705 / 49 | 738 / 53 | 776 / 54 |
| BLIND01 | 780 / 46 | 548 / 48 | 716 / 36 | 703 / 50 | 798 / 59 |
| BLIND02 | 783 / 53 | 581 / 45 | 705 / 42 | 735 / 54 | 794 / 51 |

## How reliable is each sensor?

Learned on CAL01 only, from 2277 readings taken exactly at a checkpoint. Hot = above 0.5.

| Sensor | Finds burning cells | False alarm, untouched | False alarm, burnt | Typical noise | Readings on burning cells |
|---|---|---|---|---|---|
| DRONE_A | 91% | 8% | 10% | ± 0.12 | 46 |
| DRONE_B | 88% | 14% | 14% | ± 0.15 | 42 |
| GROUND_A | 100% | 8% | 8% | ± 0.11 | 24 |
| SAT_A | 91% | 8% | 18% | ± 0.14 | 56 |

DRONE_A and DRONE_B looked at the same cell in the same step 227 times on CAL01 and disagreed on hot / not hot in 14% of them.
False alarms do not repeat on the same cell, so several readings together are much stronger than one.
