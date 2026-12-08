# Props lane audit (12/8)

Research only, on branch `props-audit-1208`. No merge, deploy, stake, tier or rule change.

## How it was done

- **Method:** a forward audit of a live lane. Every flag is scored as logged, at the price it was logged at. Errors are clustered by game. Every test is counted and Holm-adjusted.
- **Script:** `sharp/research/props_audit.py`. Output: `data/research/props_audit_2026-12-08.json` and the tables below.
- **Inputs, pinned to main 51020e38e7:** `data/state/props_paper.jsonl` (117 flags), `data/state/bet_log.json`, `data/state/closes.jsonl.gz`, and `data/research/props_*`. Kirk's replay artifact (run 48129874520, 9 missed flags) is saved as `data/research/props_replay_1208.json`.
- **Re-run from a clean clone:**

      P=51020e38e7; mkdir -p /tmp/pa/r
      for f in props_paper.jsonl bet_log.json closes.jsonl.gz; do git show $P:data/state/$f > /tmp/pa/$f; done
      for f in props_nba.json props_nhl.json props_nfl.json props_mlb.json props_wnba.json props_soccer.json props_binary_nba.txt props_binary_nfl.txt props_binary_nhl.txt; do git show $P:data/research/$f > /tmp/pa/r/$f; done
      python3 sharp/research/props_audit.py /tmp/pa/props_paper.jsonl /tmp/pa/bet_log.json /tmp/pa/closes.jsonl.gz data/research/props_replay_1208.json /tmp/pa/r out.json out.md
      python3 -m unittest -v tests.test_props_watchdog

## 1. Is the edge real at prices we can fill?

**At the US book's price, yes on CLV. At exchange prices, no.**

- **Book price.** Auto lane (threes, shots on goal, saves), logged plus missed: 93 graded, 48-45, +1.52u, ROI +6.5% (t 0.62). CLV vs the Pinnacle no-vig close is +1.43 pts (t 7.85, 79 rows), which is +3.0% of stake.
- **Exchange price near the start.** For 78 logged auto rows the closes file has a Novig or Kalshi quote at the same line inside 30 minutes of the start. After fees it beat the book price on 7 of 78. Mean price 2.014 against 2.118 at the book. CLV at the exchange price is -0.87 pts (t -3.5), an edge of -1.5% of stake.
- **Exchange price in the flag snapshot (the 9 missed rows).** After fees the exchange beat the book on 4 of 9 (2 of the 6 auto rows). CLV at the exchange alone is +0.16 pts (auto rows -0.35); at the best of book and exchange it is +1.90.
- **So the edge is a soft-book price.** It is there when the bet is placed at FD, DK or Caesars, or at an exchange only when the exchange matches the book price. An exchange fill below the book price gives the edge away.
- **The CLV is partly built in.** A flag needs the book 2%+ over Pinnacle's fair (4% for threes), so CLV starts positive. The edge at the flag is +4.65% of stake and +2.97% at the close. In 44 logged auto rows with both readings, Pinnacle never moved toward our side: 31 unchanged, 13 moved toward the book (mean -0.62 pts, t -2.96).
- **Pinnacle's own prop unders are fair at the close.** Across every game in the closes file: shots on goal unders +0.64 pts (t 0.73, n 3,946), saves +1.45 (t 0.58, n 424). So the edge is the price gap, not a general under bias.
- **Limits of this check:** logged rows have no exchange price at the flag, only near the start. The Kalshi fee (0.07 x p(1-p)) is my assumption.

**Reconciling the two CLV figures quoted on 12/8:**
- "+1.56 on 63" is the logger's own Pinnacle close, all rules: recomputed +1.56 on 63.
- "+1.37, t 6.06" was real-money rows against any Pinnacle or Kalshi close in the closes file. It covered 76 rows, not 115. The same read today is +1.54 on 82.
- "56-59, +1.96u on 115" is every graded logged flag, NFL paper included: recomputed 56-59, +1.96u.

## 2. Does the selection rule overfit?

- **Slices looked at before the rules were picked:** at least 375 (the result cells in `data/research/props_*`, the 12 grid filters and 6 window re-runs).
- **Backtests after a Bonferroni correction for 375:**
  - NBA threes unders survive (2453-2198, t 5.27).
  - NHL saves does not (99-54, t 3.34, corrected p 0.16).
  - NHL shots on goal does not (t 2.37).
  - NFL anytime TD does not (t 2.69).
  - NFL rush outlier does not (t 2.45).
- **Time split (auto lane, by flag time):**
  - First half: 25-20, ROI +14.2%, CLV +1.16 (t 4.18).
  - Second half: 23-25, ROI -0.6%, CLV +1.66 (t 6.79).
  - CLV holds in both halves; ROI does not.
- **Leave one sub-market out:** CLV t stays between 4.81 and 7.44. ROI goes to +2.7% without threes, +4.1% without saves, and +16.9% without shots on goal. Threes carry the realized profit.
- **Forward tests, Holm across 23:** every CLV test passes; no ROI test does.

## 3 and 4. Tables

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

**Stake reading:**
- The lane passes the t-bar on CLV only. Realized ROI is +6.5% with a standard error of 10.5, so ROI neither confirms nor contradicts a +2.6% edge.
- RCK at alpha 0.70, beta 0.10 gives 0.62% of bankroll per bet; quarter Kelly gives 0.58%. Both hold their drawdown promise only if the whole shrunk edge is real: at half the edge RCK's P(30% drawdown) is 10.7%, and at zero edge 18.5%.
- RCK sized for half the shrunk edge is 0.31% of bankroll. That is about the current flat 0.25u if one unit is 1% of bankroll.
- **Recommendation: keep flat 0.25u.** The stake rule says the recommendation must also hold on ROI, and ROI does not confirm yet. At exchange prices below the book price the right stake is zero.
- The unit column assumes 1u = 1% of bankroll. That is an assumption; Sean's real unit size scales every row.
- Simulation: 4,000 paths of 1,000 bets (about 11 months at 3.1 bets a day), prices drawn from the lane's history, seed 1208.

## 5. Outage detector

- **Script:** `sharp/props_watchdog.py`. It runs outside the props job, reads three public files on main, prints one line and exits 1 when the lane is down.
- **Signals:**
  - R1 heartbeat: `props_live.json` not rebuilt for 30 minutes (11 AM to 1 AM ET) or 75 minutes (overnight). Every props pass rewrites that file.
  - R2 failing: 3 or more slate checks in 30 minutes, none ok.
  - R3 no data: a slate loop of 5+ checks that used no Odds API credits.
  - R4 drought (warn only): no flag for 48 hours across 100+ healthy checks.
- **Where the alert goes with NTFY_TOPIC empty:** to whoever runs it. Kirk's Mac session runs `python3 sharp/props_watchdog.py --remote` every 10 minutes and messages Sean on exit 1. A no-secret GitHub workflow is drafted at `docs/drafts/props_watch.yml` (red run plus a GitHub issue); it is inert where it sits.
- **Replay of the real outage** (`tests/test_props_watchdog.py`, fixture `tests/fixtures/props_outage_1205.json`: the real commit times of `props_live.json` and the real cycle log):
  - Last healthy pass 2026-12-05T04:35Z (11:35 PM ET 12/4). First crashed pass 04:40Z.
  - The watchdog goes DOWN at 05:10Z, 29 minutes after onset, on R1.
  - With the heartbeat ignored, R2 fires 10 minutes after the first failed slate check (16:59Z).
- **Negative tests:** 96 real healthy ticks (the slate night before the crash and the off-slate afternoon after the fix) and 139 quiet-night ticks give 0 alerts. One failed check among good ones does not fire.
