bet_log built 2026-12-09T06:17:15Z. 8,671 graded rows; TRAIN 5,202 (games before 2026-11-24), TEST 3,469. Tests counted: 335; passing BH at 10% on TRAIN: 0.

### Features that hold out of sample (0)

None.

### Leads: same sign in both periods, not proven (6; top 15 by TEST t)

| Rows | Feature | Level | TRAIN n: ROI (t, BH q) | TEST n: ROI (t) |
|---|---|---|---|---|
| all rows | tag: Kalshi move against | yes | 239: -19.8% (t -2.78, q 0.607) | 184: -20.8% (t -2.57) |
| all rows | venue | FD | 121: -19.3% (t -2.12, q 0.7595) | 62: -25.2% (t -1.82) |
| system | opposing signals | 2+ | 166: -14.7% (t -2.04, q 0.8111) | 66: -18.0% (t -1.57) |
| sharp | hours to start | 12-24h | 66: -25.3% (t -2.16, q 0.7363) | 44: -20.3% (t -1.35) |
| system | tag: big money with | yes | 113: -22.0% (t -2.22, q 0.7363) | 52: -17.1% (t -1.32) |
| system | tag: Kalshi move against | yes | 126: -23.3% (t -2.79, q 0.607) | 60: -13.1% (t -1.05) |

### Group baselines

| Group | TRAIN n: ROI (t) | TEST n: ROI (t) |
|---|---|---|
| mma | 5: +51.5% (t 5.27) | 2: -10.5% (t -0.12) |
| paper | 394: +4.1% (t 0.79) | 451: -1.8% (t -0.36) |
| props | 72: +2.5% (t 0.19) | 48: +22.3% (t 1.28) |
| sharp | 420: -2.0% (t -0.34) | 364: -2.6% (t -0.42) |
| system | 592: -8.2% (t -2.11) | 270: -2.8% (t -0.45) |
| tennis | 294: -4.9% (t -0.92) | 133: +1.7% (t 0.19) |
| watch | 3425: -1.7% (t -0.97) | 2201: +1.2% (t 0.5) |

### All features together (ridge fitted on TRAIN, scored on TEST)

Top third of predictions: 1156 rows, +2.5%. Middle: -2.9%. Bottom third: +1.6%. Top minus bottom: +0.9 pts (-7.1 to +8.5). Rank correlation on TEST: 0.001.
