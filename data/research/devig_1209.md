# De-vig method test, 12/9 (prereg: docs/research/DEVIG_DRAW_PREREG_2026-12-09.md)

Trials: 6 here (3 methods x 2 datasets); registry total after this round 1938. Primary score log loss; a method beats multiplicative when the 95% CI (bootstrap by game, 2,000, seed 1209) of its paired log-loss difference is entirely below 0.

## Props (NBA threes, NHL SOG, NHL saves; Pinnacle T-60; under side)

98065 rows, 8248 games, 89992 with a Pinnacle close; additive fell back to multiplicative on 0 rows.

| Method | Log loss | Diff vs multiplicative (95% CI) | Beats? | Brier | Brier diff | MAE vs close target |
|---|---|---|---|---|---|---|
| multiplicative | 0.68173 |  |  | 0.24434 |  | 0.00711 |
| additive | 0.68180 | +0.000077 (+0.000004 to +0.000146) | no | 0.24437 | +0.000037 | 0.00476 |
| power | 0.68190 | +0.000175 (+0.000061 to +0.000283) | no | 0.24442 | +0.000083 | 0.00654 |
| shin | 0.68180 | +0.000077 (+0.000004 to +0.000146) | no | 0.24437 | +0.000037 | 0.00476 |

## EPL 1X2 (Pinnacle ~6 h out), 2021-08 on

1706 rows, 1706 games, 1706 with a Pinnacle close; additive fell back to multiplicative on 0 rows.

| Method | Log loss | Diff vs multiplicative (95% CI) | Beats? | Brier | Brier diff | MAE vs close target |
|---|---|---|---|---|---|---|
| multiplicative | 0.94573 |  |  | 0.55987 |  | 0.00985 |
| additive | 0.94513 | -0.000598 (-0.001469 to +0.000313) | no | 0.55961 | -0.000264 | 0.00967 |
| power | 0.94507 | -0.000652 (-0.001539 to +0.000266) | no | 0.55959 | -0.000279 | 0.00979 |
| shin | 0.94525 | -0.000480 (-0.001118 to +0.000185) | no | 0.55966 | -0.000214 | 0.00946 |

**Decision: keep multiplicative.** No method beats multiplicative on both datasets.

Flag flips (additive, information only: no winner): 11 of 86 logged props flags would change side of their EV threshold (2%; threes 4%).

Dropped rows: props {"no box score": 947, "one side only": 4, "player not in box": 1089}; soccer {"no ESPN result matched": 201, "no Pinnacle 1X2 before the start": 12, "no Pinnacle snapshot 3-24 h out": 50}.

