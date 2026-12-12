# Angles 12/12: registered specs scored

Registration: `6e7e3133eb` (docs/research/ANGLES_1212.md). Readings where the text left a choice:

- Spec 1 'non-watch fire': rows whose cat or src contains 'watch' are out (this also drops 'sharp watch').
- Spec 1 thresholds follow the unit bet_log stores with the move: unit 'pts' (no-vig probability points, moneylines and the puck/run lines whose move bet_log measures in price) uses -1.0 / +1.0; line units (points, goals, runs) use -0.5 / +0.5.
- Spec 1 span: game start converted to New York time, dates 2026-10-31 through 2026-12-11 inclusive.
- Spec 1 standard errors: game-clustered (event_id) linearised SE of each ROI ratio and of the AGAINST minus (WITH + FLAT) difference, covariance between groups in the same game included. Pushes: 0 units, stake still counted at risk.
- Spec 3 bar 1 lower bound: the registered tool computes it from per-game means; the text says the bound of the contract-weighted edge. Both are computed and a group passes bar 1 only if both lower bounds are above 0 (stricter).
- Spec 3 bar 3: per game, settled P&L minus close-expected P&L over fills that have both a settled result and a close mark; pass if the mean over games is above -2 standard errors.
- Spec 3 dollars a day: expected-at-close dollars over the 14 calendar days of the test period.
- Spec 3 totals diagnostic: the registration names no window, so it is run on the test period and on 11/13 to 12/10; totals are flagged if either window flags (stricter for any pilot).

## Spec 1: sharp moved since open, primary span (bet_log built 2026-12-12T10:46:18Z)

| Group | n | Games | W-L-P | Units | ROI at our price | 95% CI |
|---|---|---|---|---|---|---|
| AGAINST | 379 | 324 | 203-176-0 | -7.91u | -1.44% | -10.70 to +7.81 |
| WITH | 674 | 511 | 400-273-1 | +91.65u | +9.41% | +2.08 to +16.73 |
| FLAT | 936 | 711 | 509-427-0 | -26.03u | -1.76% | -7.28 to +3.77 |
| WITH + FLAT | 1610 | 1069 |  | +65.62u | +2.67% | -1.78 to +7.12 |

AGAINST minus (WITH + FLAT): -4.11 pts (SE 5.31, 95% CI -14.52 to +6.29, one-sided p 0.2192, 1220 games).

| Registered bar | Value | Result |
|---|---|---|
| AGAINST ROI minus (WITH + FLAT) ROI <= -5 pts | -4.11 pts | FAIL |
| one-sided p < 0.05 (game-clustered) | p = 0.2192 | FAIL |
| AGAINST ROI < 0 | -1.44% | PASS |
| AGAINST n >= 300 | n = 379 | PASS |

**primary span: FAIL.** The registered pass needs both spans; the confirm span (games after the registration through 2027-01-09) stays open.

Rows: non-watch fires in span 3538, graded, no move_at_flag (reported, not tested) 1191, graded WITH 674, graded FLAT 936, graded AGAINST 379, not counted / excluded 302, not graded 56.

## Spec 3: Novig paper quoter, registered test period: games 2026-11-13 to 2026-11-26 (2345 fills, 66224 quotes)

| Group | Fills | Games | Close edge | 90% LB (weighted / game means) | Next reading | Settled minus close-expected per game (t) | Settled ROI | $/day at close | Side fill | Bar 1 | Bar 2 | Bar 3 | Result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| game spread | 309 | 121 | 0.84c | 0.69 / 0.67c | 1.0c | $7.23 (t 0.81) | 11.66% | $11.02 | 0.113 | PASS | PASS | PASS | PASS |
| game total | 562 | 160 | 0.78c | 0.64 / 0.66c | 1.08c | $-8.55 (t -1.14) | -10.52% | $12.85 | 0.134 | PASS | PASS | PASS | PASS |
| team totals | 131 | 78 | 0.62c | 0.28 / 0.63c | 0.39c | $1.58 (t 0.28) | 5.25% | $2.8 | 0.026 | PASS | PASS | PASS | INSUFFICIENT |
| period lines | 212 | 94 | 0.83c | 0.69 / 0.72c | 1.01c | $-2.15 (t -0.24) | -0.85% | $9.65 | 0.088 | PASS | PASS | PASS | PASS |
| game ml | 480 | 140 | 0.69c | 0.49 / 0.17c | 1.01c | $-0.77 (t -0.06) | 1.32% | $18.02 | 0.098 | PASS | PASS | PASS | PASS |
| player props (reported) | 651 | 112 | 0.78c | 0.61 / 0.76c | 0.95c | $9.1 (t 1.03) | 9.9% | $14.56 | 0.029 | PASS | PASS | PASS | not tested |

| Go / no-go check | Value | Result |
|---|---|---|
| at least 2 groups pass | 4 pass: ['game spread', 'game total', 'period lines', 'game ml'] | PASS |
| pooled close edge >= 0.40c with 90% lower bound > 0 | 0.76c, LB 0.67c / 0.57c | PASS |
| pooled >= $10 a day expected at the close | $51.54/day | PASS |
| side fill rate >= 10% in the passing groups | 0.107 | PASS |

**Decision: GO.**

Totals diagnostic (game totals, settled minus close-expected per game, by sport):

| Sport | Games | Fills | Mean per game | SE | t |
|---|---|---|---|---|---|
| cbb | 110 | 452 | $-7.91 | 9.15 | -0.86 |
| cfb | 14 | 20 | $26.51 | 21.16 | 1.25 |
| mma | 6 | 27 | $57.35 | 60.38 | 0.95 |
| nba | 11 | 26 | $-45.12 | 25.71 | -1.75 |
| nhl | 7 | 10 | $-34.48 | 18.56 | -1.86 |
| soccer | 11 | 25 | $-49.84 | 24.72 | -2.02 |

Sports under -2 SE: ['soccer']. Two or more flags the total close: not flagged.

## Second window, reported only (not part of the decision): games 2026-11-27 to 2026-12-10 (2229 fills, 57674 quotes)

| Group | Fills | Games | Close edge | 90% LB (weighted / game means) | Next reading | Settled minus close-expected per game (t) | Settled ROI | $/day at close | Side fill | Bar 1 | Bar 2 | Bar 3 | Result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| game spread | 217 | 89 | 0.84c | 0.68 / 0.61c | 1.02c | $-7.58 (t -0.77) | -8.8% | $8.01 | 0.095 | PASS | PASS | PASS | PASS |
| game total | 390 | 145 | 0.66c | 0.49 / 0.56c | 1.06c | $-8.33 (t -1.03) | -10.04% | $10.16 | 0.139 | PASS | PASS | PASS | PASS |
| team totals | 189 | 86 | 0.7c | 0.43 / 0.69c | 0.94c | $2.18 (t 0.37) | 6.9% | $3.42 | 0.028 | PASS | PASS | PASS | PASS |
| period lines | 234 | 90 | 1.04c | 0.87 / 0.69c | 1.07c | $3.65 (t 0.45) | 7.93% | $8.59 | 0.088 | PASS | PASS | PASS | PASS |
| game ml | 389 | 114 | 0.56c | 0.24 / 0.54c | 1.0c | $3.71 (t 0.3) | 7.34% | $10.02 | 0.092 | PASS | PASS | PASS | PASS |
| player props (reported) | 810 | 114 | 0.73c | 0.54 / 0.62c | 0.88c | $-19.24 (t -2.36) | -15.57% | $14.04 | 0.034 | PASS | PASS | FAIL | not tested |

| Go / no-go check | Value | Result |
|---|---|---|
| at least 2 groups pass | 5 pass: ['game spread', 'game total', 'team totals', 'period lines', 'game ml'] | PASS |
| pooled close edge >= 0.40c with 90% lower bound > 0 | 0.71c, LB 0.6c / 0.67c | PASS |
| pooled >= $10 a day expected at the close | $40.2/day | PASS |
| side fill rate >= 10% in the passing groups | 0.071 | FAIL |

(Second window would read: NO-GO.)

Totals diagnostic (game totals, settled minus close-expected per game, by sport):

| Sport | Games | Fills | Mean per game | SE | t |
|---|---|---|---|---|---|
| cbb | 102 | 270 | $-2.88 | 8.9 | -0.32 |
| cfb | 12 | 56 | $-39.01 | 44.68 | -0.87 |
| mma | 3 | 5 | $20.71 | 18.11 | 1.14 |
| nba | 6 | 12 | $-78.24 | 24.28 | -3.22 |
| nfl | 2 | 2 | $15.91 | 17.89 | 0.89 |
| nhl | 10 | 23 | $-43.06 | 33.93 | -1.27 |
| soccer | 10 | 22 | $36.11 | 30.24 | 1.19 |

Sports under -2 SE: ['nba']. Two or more flags the total close: not flagged.

## Totals diagnostic, 11/13 to 12/10

| Sport | Games | Fills | Mean per game | SE | t |
|---|---|---|---|---|---|
| cbb | 212 | 722 | $-5.49 | 6.38 | -0.86 |
| cfb | 26 | 76 | $-3.73 | 23.95 | -0.16 |
| mma | 9 | 32 | $45.14 | 39.8 | 1.13 |
| nba | 17 | 38 | $-56.81 | 18.66 | -3.05 |
| nfl | 3 | 4 | $34.73 | 21.47 | 1.62 |
| nhl | 17 | 33 | $-39.53 | 20.86 | -1.89 |
| soccer | 21 | 47 | $-8.91 | 21.17 | -0.42 |

Sports under -2 SE: ['nba']. Keep game totals out of any pilot: no.
