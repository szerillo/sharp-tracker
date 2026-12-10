# Props sizing: pre-registered bars (12/9)

Committed before any stake was computed. Research branch `props-sizing-1209`; no live tier, cap, size, schedule or limit changes.
Disclosure: the 12/8 props audit (branch props-audit-1208) was already read, so lane-level CLV and ROI are known. No slope, shrunk edge, RCK stake or drawdown figure below has been computed yet.

## Data

- **Fills:** `data/state/bet_log.json` rows with `src = props`, graded win or loss. The price is the logged price at the venue, fees included (fee schedule in Kirk's 12/9 note: Novig 0.03 x p(1-p), Kalshi 0.07 x p(1-p), Polymarket US 0.0695 x p(1-p), ProphetX 2% of net winnings; books none). bet_log holds the logged book price for props, not a confirmed fill; that is the rawest price in the repo.
- **Prediction and close:** joined from `data/state/props_paper.jsonl` by key: Pinnacle no-vig fair at the flag (`fair`) and at the close (`close_fair`).
- **Sub-markets:** NBA threes under, NHL shots on goal under, NHL saves under (the auto lane: rows the board called bets), and NFL anytime TD (paper rows).

## Bar 1. Shrink

- Raw edge per fill = fair at flag x decimal price - 1.
- Each sub-market's fills are put in flag-time order and cut in half. The slope is measured on the LATER half only (the rule set was tuned 11/6 to 11/8, inside the first half).
- Realized slope = mean realized return / mean raw edge on that half. A 90% interval comes from 2,000 bootstrap resamples of whole games (seed 1209).
- Props keep CLV as a primary check (Sean 12/8), so a CLV slope is also measured on the same half: mean (close fair x decimal - 1) / mean raw edge, on fills that have a close.
- **Slope used = the smaller of the realized slope and the CLV slope, clipped to 0..1.** (Refinement to Kirk's wording, fixed here: the realized slope on about 50 fills is very noisy, and it must not be allowed to lift a stake above what the close supports.)
- **If a sub-market has fewer than 200 graded fills: slope used = 0.5 x the pooled auto-lane slope** (same definition, pooled later half), and the row is flagged.
- Shrunk edge = slope used x the sub-market's mean raw edge (all its fills).

## Bar 2. RCK

- Full Kelly per sub-market: f = shrunk edge / (mean decimal - 1), as a share of bankroll. Units need a bankroll: **assumed 100u (1u = 1% of bankroll); flagged as an assumption.**
- Stake in units for sub-market j = k x f_j x 100, one k for the whole lane, 0 <= k <= 1.
- **k = the largest value with P(max drawdown >= 20u over the next 500 props bets) <= 5%.**
- Simulation: 5,000 paths, seed 1209. Each path draws whole games with replacement from the auto lane's fills until it has 500 bets (so the real price mix, sub-market mix and same-game clusters are kept). A bet wins with probability (1 + its sub-market's shrunk edge) / decimal. Bets in the same game share a common shock (Gaussian copula) with the correlation measured from the fills' own same-game results, floored at 0.
- Unit rule: plus-money bets risk the stake; favourites are bet to win it.
- Stakes are rounded to 0.05u. The same simulation scores flat 0.25u and half of the RCK stakes.

## Bar 3. Expand / retire

- **Expand** = shrunk edge > 0, AND the ROI test's lower bound (90% bootstrap interval at our prices) > -1%, AND n >= 200.
- **Retire to paper** = shrunk edge <= 0, OR ROI point estimate < -3% at n >= 200.
- **Everything else = hold at today's stake.**

## Negative control

`--negative SUB` redraws that sub-market's results at the price's own break-even probability and sets its close to the price (zero edge both ways). Its RCK stake must come out at or below 0.05u.
