117 logged flags + 9 missed (12/5-12/8 replay). Tests in this script: 23 (Holm column).

### Per sub-market (book price; logged + missed)

| Sub-market | Flags | Graded | W-L | Units at 0.25u | ROI (t) | n with close | CLV pts (t) | Expected ROI from the close | Holm p: CLV / ROI |
|---|---|---|---|---|---|---|---|---|---|
| NBA threes under | 37 | 36 | 20-16 | +1.13 | +12.6% (0.8) | 23 | +1.56 (4.03) | +3.3% | 0.0004 / 1.0 |
| NHL shots on goal under | 53 | 52 | 24-28 | -0.22 | -1.7% (-0.12) | 51 | +1.29 (6.27) | +2.7% | 0.0 / 1.0 |
| NHL saves under | 5 | 5 | 4-1 | +0.60 | +48.2% (None) | 5 | +2.14 (None) | +4.0% |  /  |
| NFL anytime TD (paper) | 31 | 31 | 8-23 | -1.80 | -23.2% (-0.93) | 31 | +1.06 (4.87) | +3.4% | 0.0 / 1.0 |
| Auto lane (threes + SOG + saves) | 95 | 93 | 48-45 | +1.52 | +6.5% (0.62) | 79 | +1.43 (7.85) | +3.0% | 0.0 / 1.0 |
| All flags | 126 | 124 | 56-68 | -0.29 | -0.9% (-0.09) | 110 | +1.32 (9.05) | +3.1% | 0.0 / 1.0 |

### Book price vs fill price

| Sample | n | Exchange beats book | CLV at book | CLV at fill (best after fees) | CLV at exchange only | ROI at book | ROI at fill | ROI at exchange only |
|---|---|---|---|---|---|---|---|---|
| missed rows, exchange price in the flag snapshot | 9 | 4 | +1.57 | +1.90 | +0.16 (t None) | -100.0% | -100.0% | -100.0% |
| missed rows, auto rules only | 6 | 2 | +1.77 | +2.21 | -0.35 (t None) | -100.0% | -100.0% | -100.0% |
| logged auto rows with a Novig / Kalshi quote near the start (T-12 price) | 78 | 7 | +1.35 | +1.44 | -0.87 (t -3.5) | +17.7% | +17.8% | +11.4% |

### Stake

Auto lane, 93 graded bets, mean price 2.119. CLV edge +2.97% of stake (SE 0.38), shrunk by one SE to +2.59%. Realized ROI +6.5% (SE 10.5). RCK alpha 0.7, beta 0.1.

| Method | Stake, % of bankroll | Growth per bet (bp) | P(30% DD), shrunk edge | Median / p95 max DD, shrunk edge | P(30% DD), zero edge | Median / p95 max DD, zero edge | Max DD on the actual sequence |
|---|---|---|---|---|---|---|---|
| flat 0.25u (1u = 1% of bankroll) | 0.25 | 0.648 | 0.0% | 6.8% / 14.0% | 0.0% | 9.0% / 18.4% | 1.7% |
| quarter Kelly | 0.579 | 1.311 | 4.3% | 15.9% / 29.3% | 14.3% | 20.2% / 36.2% | 4.0% |
| RCK (P(30% drawdown) <= 10%) | 0.621 | 1.392 | 6.4% | 16.9% / 31.1% | 18.5% | 21.6% / 38.3% | 4.3% |
| RCK if only half the shrunk edge is real | 0.31 | 0.75 | 0.0% | 8.8% / 16.7% | 0.1% | 11.3% / 21.2% | 2.1% |
| full Kelly (reference) | 2.315 | 2.996 | 98.4% | 53.1% / 78.6% | 99.7% | 63.3% / 86.1% | 15.1% |
