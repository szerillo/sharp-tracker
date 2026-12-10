# Props lane sizing recommendation, 2026-12-09

Recommendation only. Nothing live changes here: no tier, cap, size, schedule or limit. Sean decides the stake.

Bars were fixed first in `PROPS_SIZING_PREREG_2026-12-09.md` (commit 75383b3406), before any stake was computed.
Numbers: `PROPS_SIZING_2026-12-09_tables.md` and `data/research/props_sizing_2026-12-09.json`. Script: `sharp/research/props_sizing.py`.
Inputs: `data/state/bet_log.json` and `data/state/props_paper.jsonl` at main 8004ff2447 (bet_log built 2026-12-09T07:43:26Z).

## The pick

**Keep (a), flat 0.25u.** Every sub-market has under 200 graded fills, so the pre-registered rule says hold all of them at today's stake.
Option (b) adds about +1.3u per 500 bets and buys a 3.3% chance of a 20u drawdown, 6.8% if the true edge is zero. That trade is not worth making on 90 fills.

## 1. Per sub-market

118 graded props fills, 90 in the auto lane. All at sportsbooks (DK, FD, Caesars), so fees are zero on every row; the exchange fee schedule does not come into it.

| Sub-market | n | ROI at our prices (90% interval) | CLV edge | Raw edge | Slope used | Shrunk edge | RCK stake | Today | Call |
|---|---|---|---|---|---|---|---|---|---|
| NBA threes under | 35 | +20.8% (-4 to +46), 21-14 | +3.27% | +5.97% | 0.344 | +2.06% | 0.50u | 0.25u | Hold |
| NHL shots on goal under | 50 | +18.0% (-5 to +42), 28-22 | +3.20% | +3.84% | 0.344 | +1.32% | 0.30u | 0.25u | Hold |
| NHL saves under | 5 | +48.2% (-25 to +87), 4-1 | +1.89% | +2.92% | 0.344 | +1.00% | 0.30u | 0.25u | Hold |
| NFL anytime TD (paper) | 28 | -15.0% (-58 to +32), 8-20 | +5.16% | +4.88% | 0.344 | +1.68% | 0.00u | 0.00u | Hold, stays paper |

Slope: pooled auto lane, later half by flag time. Realized +5.44 (90% interval +0.9 to +10.0, n 45). CLV +0.69 (+0.5 to +0.9, n 24). Used 0.689, the smaller of the two, capped at 1.
Every sub-market is under 200 fills, so each uses 0.5 x pooled = 0.344 and is flagged. Per sub-market slopes and intervals are in the tables file; all of the realized intervals include zero.
RCK fraction 0.278 of full Kelly. Stakes rounded down to 0.05u. Same-game result correlation measured at 0.000 on 17 pairs.

## 2. Three options for the lane (500 bets, 5,000 simulated paths)

| Option | Stakes threes / shots / saves | Expected units | Median max drawdown | Worst 5% max drawdown | P(down 20u) | If the edge is zero |
|---|---|---|---|---|---|---|
| (a) flat 0.25u, today | 0.25 / 0.25 / 0.25 | +2.2 | 6.0u | 12.0u | 0.0% | +0.1u, 13.5u, 0.1% |
| (b) RCK on shrunk edge | 0.50 / 0.30 / 0.30 | +3.5 | 9.4u | 18.6u | 3.3% | +0.1u, 21.1u, 6.8% |
| (c) half of (b) | 0.25 / 0.15 / 0.15 | +1.8 | 4.7u | 9.3u | 0.0% | +0.0u, 10.5u, 0.0% |

(c) is not available as written: 0.15u is under the 0.25u live minimum.

## 3. Expand / retire

| Sub-market | Call | Rule it hit |
|---|---|---|
| NBA threes under | Hold at 0.25u | n 35, under 200 |
| NHL shots on goal under | Hold at 0.25u | n 50, under 200 |
| NHL saves under | Hold at 0.25u | n 5, under 200 |
| NFL anytime TD | Hold on paper | n 28, under 200 |

Nothing expands, nothing retires. At the current pace no sub-market reaches 200 fills soon; that count is the gate, not the ROI.

## 4. Negative control, and a gap in the shrink rule

One sub-market's outcomes were redrawn at the book price (zero edge) and its close set to the price.

| Zeroed sub-market | Rule as written | With the own-slope fix |
|---|---|---|
| NHL shots on goal under | 0.30u | 0.00u, retire to paper |
| NBA threes under | 0.45u | 0.00u |

As written, a sub-market under 200 fills borrows the pooled slope and never looks at its own results, so a dead sub-market still gets staked.
The check passes only with a fix: slope used = the smaller of the sub-market's own slope and 0.5 x pooled. The fix is applied to the zeroed sub-market only and is off in the real table, which follows the pre-registration.
Recommend adopting it before any sizing run decides a live stake. `--strict-prereg` shows the as-written behavior.

## Limits

- bet_log holds the book price logged at flag time, not a confirmed fill. Props are paper or auto-logged; no fill receipts exist for them.
- Bankroll is assumed at 100u. The RCK stakes scale with it; the drawdown bar does not.
- 90 auto-lane fills. The realized slope of +5.4 is a hot run, not a measurement; the CLV slope is what holds the estimate down.
- CLV is known for 48 of the 90 auto-lane fills.

## Rerun

```
git show 8004ff2447:data/state/bet_log.json > bet_log.json
git show 8004ff2447:data/state/props_paper.jsonl > props_paper.jsonl
python3 sharp/research/props_sizing.py bet_log.json props_paper.jsonl out.json out.md
python3 sharp/research/props_sizing.py bet_log.json props_paper.jsonl neg.json neg.md --negative "NHL shots on goal under"
python3 -m unittest tests.test_props_sizing
```
