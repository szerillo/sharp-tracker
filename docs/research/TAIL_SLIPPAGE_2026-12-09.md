# Tails and systems judged on ROI at our prices (12/9)

Research only, on branch `tail-slippage-1209`. No cap, tier or size changed. One reporting function changed (the sharp A re-promotion flag); it never changes a tier.

## How it was done

- **Method:** execution-cost analysis of a copy-trading lane. Each flag is priced twice, at the sharps' own fill and at the best price we could take when we logged it, and results are read at both.
- **Script:** `sharp/research/tail_slippage.py`. Output: `data/research/tail_slippage_2026-12-09.json` and the tables below.
- **Inputs, pinned to main acfdb33733:** `data/state/bet_log.json` (built 2026-12-09T05:45:06Z), `data/state/sharp_paper.jsonl`, `data/polymarket/sharp_fills.jsonl`.
  - bet_log.json alone does not hold the price the sharps paid, so the fills file supplies it.
- **Sample:** 684 graded sharp flags (A, B and watch) with a sharp fill before our log time; 862 graded system rows.
- **No look-ahead:** the sharp price and our price use only fills and quotes up to our log time.
- **Trials:** 579 intervals and t-stats were computed. One result alone needs a t of about 3.76 to survive that count; none here does.
- **Not covered:**
  - Expert tails are not in this repo.
  - Sharp C rows carry no account fills, so they have ROI at our price but no slippage.
  - The +3c cap is not in this repo's code (it lives in the auto-bettor), so it is tested here as "flags within 3c vs beyond 3c".
- **Re-run from a clean clone:**

      P=acfdb33733; mkdir -p /tmp/ts
      git show $P:data/state/bet_log.json > /tmp/ts/bet_log.json; git show $P:data/state/sharp_paper.jsonl > /tmp/ts/sharp_paper.jsonl
      git show $P:data/polymarket/sharp_fills.jsonl > /tmp/ts/sharp_fills.jsonl
      python3 sharp/research/tail_slippage.py /tmp/ts/bet_log.json /tmp/ts/sharp_paper.jsonl /tmp/ts/sharp_fills.jsonl out.json out.md
      python3 -m unittest tests.test_lane_rules tests.test_fees_1208

## A. The +3c cap

- **The sharps break even at their own price.** Across all 684 flags, buying at the sharps' price returns +0.2% (-8 to +8). We pay 1.39c more on average, fees in, and return -2.5% (-10 to +5).
- **Break-even slippage, all flags: +0.08c (-3.3 to +3.4).** There is no measurable room to pay more than the sharps.
- **Flags that slipped more than 3c lose.** Within 3c: 584 flags, -0.2%. Beyond 3c: 100 flags, -16.3% (-31 to -1). The gap is 16.1 points (-2 to +33).
- **A run-up is not good news.** Flags that slipped 6c or more return -12% even at the sharps' own price.
- **Fitting a cap per lane adds nothing.** Caps fitted on flags before 11/20 and applied after: +1.1% on 161 flags. A flat 3c cap on the same period: +1.3% on 312. No cap: +0.9% on 342.
- **Time after the flag shows no usable pattern.** 0-5 min -8.0%, 5-15 min +2.7%, 15-60 min +3.2%, 60+ min -14.2%, every interval spanning 0.

**Recommended caps (Sean decides).** The script's rule and an extra guard are written in its docstring. The guard was added after the first run, so treat it as a second look.

| Lane / sport | n | Break-even slippage (90% interval) | Recommended |
|---|---|---|---|
| sharp A / soccer (live) | 117 | +5.02c (-3.8 to +13.3) | Keep 3c. Not proven: the interval includes 0. Only 7 flags slipped past 3c. |
| sharp B / nba (live test) | 79 | +8.04c (-1.0 to +16.9) | Keep 3c. Not proven. 13 flags past 3c. |
| sharp B / all sports | 142 | +11.34c (+4.4 to +17.8) | Keep 3c. The break-even allows 6c, but the 31 flags past 3c returned -2.5%. |
| sharp A / nhl | 73 | -12.00c (-20.0 to -2.8) | Do not tail (paper). It loses at the sharps' own price: -23.7% (-41 to -5). |
| sharp A / cfb | 109 | -2.52c (-10.0 to +5.3) | Do not tail (paper). Not proven either way. |
| sharp A / nba | 80 | -1.76c (-11.2 to +7.6) | Do not tail (paper). Not proven either way. |
| sharp A / nfl | 65 | -4.03c (-20.0 to +7.2) | Do not tail (paper). Not proven either way. |
| sharp watch / nba | 80 | -5.97c (-15.1 to +2.4) | Do not tail (paper). Not proven either way. |
| sharp A / cbb, sharp B / cbb, cfb, nfl | 10 to 28 | | Keep 3c: under 30 flags. |

Break-even values are capped at +/-20c by the solver's grid.

## B. Who to tail

- **A sport-specific record does not pick winners here.**
  - Flags led by a sport-proven account (top 200 and that sport's top 50): 416 flags, -7.6% (-17 to +2).
  - Flags led by a top-50 overall account that is not sport-proven: 190 flags, +6.9% (-7 to +22).
- **The same holds for records we build ourselves.** Walk-forward, from each account's earlier flags only:
  - Winning record in the sport: 177 flags, -6.2%.
  - Losing record in the sport: 278 flags, +1.1%.
  - Difference -7.3 points, t -0.71.
- **Sharp B beats sharp A by 32.6 points (+14 to +51).** B is every flag not led by a sport-proven account: 142 flags, 86-56, +24.2% (+7 to +40), t 2.36. This is the strongest lead in the data. It does not survive 579 trials, so it is a hypothesis for a forward test, not a rule.
- **Two or more accounts on a side:** 188 flags, +3.7% (-10 to +17). One account: 496 flags, -4.9%.

## C. The rewritten rule

`sharp/lane_rules.py` holds it, and `bet_log.sharp_a_promote_check()` now uses it. It is flag only.

- **Judge:** ROI at our fill prices, fees in, over the lane's full graded sample in time order.
- **Needs:** 30 or more graded bets. A 90% bootstrap interval (whole games resampled) and a t-stat are reported.
- **Plateau check:** the sample is cut into chronological thirds.
- **PROMOTE?** the interval's low end is above 0, the latest third is above 0, and at least 2 of 3 thirds are above 0.
- **DEMOTE?** the interval's high end is below 0 in a steady decline, or 100+ bets with ROI at or below 0.
- **HOLD:** anything else. Mean CLV is then shown as a lean only.
- **CLV never decides.** Tests prove a winning lane with bad CLV is still flagged, and a losing lane with good CLV is never flagged.
- **What changed in the flag:** it used to need ROI > 0 and mean CLV > 0 on the last 30 paper flags. It now reads the full sample and drops the CLV condition.

**Reads today (the full table is below):**
- **PROMOTE?** system A: 71 rows, +24.8% (+6 to +43), thirds +28 / +29 / +18. It is already live; this supports keeping it.
- **DEMOTE?** curve / lean C: 50 rows, 32 of them real money, -24.2% (-46 to -2). This is the one real-money lane flagged.
- **DEMOTE?** cfb_tt_under_curve: 57 rows, 15 real money, -20.3% (-41 to -1).
- **DEMOTE?, already paper:** sharp A / cfb, sharp A / nhl, nhl_p3_under_curve, and the paper P lane.
- **HOLD:** sharp A / soccer (live): +8.8% (-10 to +29), latest third -41%. Sharp B / nba: +16.0% (-4 to +37).

## D. Systems: timing

- **Real-money system rows:** 344, +5.7% (-3 to +14) at the flag price.
- **Waiting costs nothing on average.** On the 285 real-money rows with a close, betting at the close instead of the flag changes ROI by +0.1 points (-0.7 to +1.0). The price drifts -0.03c.
- **System A is the exception: bet it at the flag.** Its price moves toward us by 0.63c by the close, and waiting costs 2.4 ROI points (+0.9 to +3.9), t 2.57.
- **Lean C is the reverse.** Its price drifts 1.04c away from our side by the close, so the close is 2.2 ROI points better (-3.4 to -1.0), t -2.95. A resting order about 1c better is worth testing on paper.
- **By time to the start (real-money rows):** under 1h +11% (15), 1-3h -6% (134), 3-12h +9% (42), 12-24h +34% (32), 24h+ +9% (121). No bucket is clear of noise.
- **A better price showing up later** (45% to 63% of rows) is a look-ahead figure, so it is an upper bound only.

## Tables

bet_log built 2026-12-09T05:45:06Z. 684 graded sharp flags with a sharp fill before our log time; 862 graded system rows. Intervals are 90% bootstrap, clustered by game. Intervals and t-stats computed: 579 (a single result needs t of about 3.76 to survive that count).

### A1. Caps: break-even slippage per tail lane x sport

| Lane / sport | n | Sharp price | Our price | Mean slip (c) | ROI at sharp price | ROI at our price | Break-even slippage, c (90% interval) | Flags within 3c: n, ROI | Beyond 3c: n, ROI | Recommended cap |
|---|---|---|---|---|---|---|---|---|---|---|
| all flags | 684 | 0.489 | 0.503 | +1.39 | +0.2% (-8 to +8) | -2.5% (-10 to +5) | +0.08 (-3.3 to +3.4) | 584, -0.2% (-8 to +8) | 100, -16.3% (-31 to -1) | 0c (not proven: interval includes 0) |
| sharp A / all sports | 462 | 0.484 | 0.499 | +1.53 | -5.5% (-15 to +4) | -8.3% (-18 to +1) | -2.41 (-6.8 to +1.6) | 407, -6.7% (-16 to +3) | 55, -20.5% (-40 to -2) | do not tail (paper): not proven either way |
| sharp B / all sports | 142 | 0.495 | 0.507 | +1.24 | +27.0% (+10 to +44) | +24.2% (+7 to +40) | +11.34 (+4.4 to +17.8) | 111, +31.7% (+13 to +53) | 31, -2.5% (-31 to +26) | 3c (proven; break-even allows 6c but flags beyond 3c did not pay) |
| sharp watch / all sports | 80 | 0.505 | 0.513 | +0.86 | -14.8% (-34 to +6) | -16.5% (-35 to +4) | -5.97 (-15.1 to +2.4) | 66, -13.5% (-35 to +9) | 14, -30.4% (-70 to +21) | do not tail (paper): not proven either way |
| sharp A / soccer | 117 | 0.479 | 0.492 | +1.25 | +12.0% (-9 to +33) | +8.8% (-11 to +28) | +5.02 (-3.8 to +13.3) | 110, +8.9% (-12 to +29) | 7, +6.3% | 3c (not proven: interval includes 0; break-even allows 5c but flags beyond 3c did not pay) |
| sharp A / cfb | 109 | 0.508 | 0.524 | +1.59 | -5.0% (-20 to +11) | -7.5% (-22 to +8) | -2.52 (-10.0 to +5.3) | 96, -4.2% (-20 to +12) | 13, -31.6% (-72 to +8) | do not tail (paper): not proven either way |
| sharp A / nba | 80 | 0.491 | 0.501 | +0.98 | -3.9% (-24 to +17) | -5.4% (-26 to +15) | -1.76 (-11.2 to +7.6) | 63, +0.3% (-22 to +24) | 17, -26.5% (-60 to +13) | do not tail (paper): not proven either way |
| sharp watch / nba | 80 | 0.505 | 0.513 | +0.86 | -14.8% (-34 to +6) | -16.5% (-35 to +4) | -5.97 (-15.1 to +2.4) | 66, -13.5% (-35 to +9) | 14, -30.4% (-70 to +21) | do not tail (paper): not proven either way |
| sharp B / nba | 79 | 0.484 | 0.493 | +0.82 | +18.1% (-2 to +39) | +16.0% (-4 to +36) | +8.04 (-1.0 to +16.9) | 66, +16.3% (-5 to +38) | 13, +14.3% (-32 to +63) | 3c (not proven: interval includes 0; break-even allows 6c but flags beyond 3c did not pay) |
| sharp A / nhl | 73 | 0.493 | 0.504 | +1.06 | -23.7% (-41 to -5) | -25.2% (-42 to -8) | -12.00 (-20.0 to -2.8) | 68, -24.7% (-43 to -6) | 5, -32.6% | do not tail (paper): loses at the sharps' own price |
| sharp A / nfl | 65 | 0.428 | 0.445 | +1.66 | -11.5% (-45 to +21) | -15.7% (-47 to +15) | -4.03 (-20.0 to +7.2) | 62, -18.9% (-50 to +13) | 3, +50.8% | do not tail (paper): not proven either way |
| sharp B / cbb | 28 | 0.517 | 0.536 | +1.96 | +37.4% (+9 to +64) | +34.6% (+7 to +61) | +19.37 (+4.6 to +20.0) | 16, +65.9% (+40 to +90) | 12, -7.1% (-54 to +38) | keep 3c (under 30 flags) |
| sharp A / cbb | 18 | 0.497 | 0.566 | +6.92 | -33.9% (-69 to +6) | -42.7% (-73 to -9) | -16.62 (-20.0 to +2.8) | 8, -58.4% | 10, -30.1% (-66 to +22) | keep 3c (under 30 flags) |
| sharp B / cfb | 13 | 0.495 | 0.518 | +2.29 | +83.4% (-2 to +200) | +75.0% (-6 to +184) | +20.00 (-1.3 to +20.0) | 10, +99.7% (-5 to +236) | 3, -7.0% | keep 3c (under 30 flags) |
| sharp B / nfl | 10 | 0.542 | 0.551 | +0.85 | +40.2% (-4 to +80) | +38.2% (-6 to +77) | +20.00 (-2.3 to +20.0) | 9, +37.5% | 1, +43.9% | keep 3c (under 30 flags) |
| all lanes / nba | 239 | 0.493 | 0.502 | +0.89 | -0.3% (-12 to +12) | -2.0% (-14 to +10) | -0.12 (-5.5 to +5.4) | 195, +1.0% (-12 to +14) | 44, -15.7% (-39 to +11) | do not tail (paper): not proven either way |
| all lanes / soccer | 123 | 0.483 | 0.496 | +1.33 | +12.0% (-8 to +32) | +8.6% (-10 to +27) | +4.98 (-3.4 to +12.7) | 115, +9.7% (-11 to +30) | 8, -7.0% | 3c (not proven: interval includes 0; break-even allows 4c but flags beyond 3c did not pay) |
| all lanes / cfb | 122 | 0.507 | 0.524 | +1.67 | +4.5% (-14 to +23) | +1.3% (-16 to +19) | +1.84 (-6.4 to +9.2) | 106, +5.6% (-13 to +24) | 16, -27.0% (-63 to +8) | 1c (not proven: interval includes 0) |
| all lanes / nhl | 79 | 0.486 | 0.496 | +0.99 | -24.4% (-42 to -5) | -25.6% (-44 to -6) | -11.31 (-20.0 to -2.3) | 73, -24.2% (-44 to -5) | 6, -43.8% | do not tail (paper): loses at the sharps' own price |
| all lanes / nfl | 75 | 0.443 | 0.459 | +1.55 | -4.6% (-31 to +25) | -8.5% (-34 to +19) | -1.77 (-14.7 to +9.0) | 71, -11.7% (-38 to +17) | 4, +49.0% | do not tail (paper): not proven either way |
| all lanes / cbb | 46 | 0.509 | 0.548 | +3.90 | +9.5% (-14 to +33) | +4.4% (-18 to +27) | +4.87 (-7.5 to +16.9) | 24, +24.4% (-7 to +52) | 22, -17.6% (-51 to +15) | 3c (not proven: interval includes 0; break-even allows 4c but flags beyond 3c did not pay) |

### A2. ROI at our price by slippage bin (cents worse than the sharps)

| Lane / sport | 0 | 1 | 2 | 3 | 4 | 5 | 6+ |
|---|---|---|---|---|---|---|---|
| all flags | 245: +2% | 115: +4% | 121: -13% | 103: +6% | 35: -11% | 19: -3% | 46: -26% |
| all lanes / cfb | 30: -7% | 22: +33% | 26: +3% | 28: +0% | 9: -25% | 2: +65% | 5: -67% |
| all lanes / nba | 116: +1% | 30: +23% | 32: -28% | 17: +19% | 11: -6% | 11: -10% | 22: -23% |
| all lanes / nfl | 21: +5% | 16: +18% | 22: -45% | 12: -20% | 0 | 1: +44% | 3: +51% |
| all lanes / nhl | 33: -18% | 21: -50% | 5: +34% | 14: -22% | 4: -64% | 2: -3% | 0 |
| all lanes / soccer | 31: +20% | 25: -3% | 34: +6% | 25: +14% | 4: +35% | 0 | 4: -49% |
| sharp A / all sports | 148: -2% | 88: -8% | 87: -18% | 84: -1% | 18: -10% | 9: -22% | 28: -27% |
| sharp A / cfb | 28: -0% | 19: -6% | 23: -6% | 26: -6% | 7: -44% | 2: +65% | 4: -59% |
| sharp A / nba | 40: -2% | 10: +27% | 7: -47% | 6: +29% | 4: +36% | 4: -55% | 9: -42% |
| sharp A / nfl | 17: -6% | 13: +27% | 20: -59% | 12: -20% | 0 | 0 | 3: +51% |
| sharp A / nhl | 28: -18% | 21: -50% | 5: +34% | 14: -22% | 3: -52% | 2: -3% | 0 |
| sharp A / soccer | 31: +20% | 24: -4% | 31: +0% | 24: +19% | 4: +35% | 0 | 3: -32% |
| sharp B / all sports | 60: +22% | 14: +83% | 23: +12% | 14: +55% | 14: -5% | 4: +21% | 13: -7% |
| sharp B / nba | 39: +17% | 7: +54% | 14: -16% | 6: +46% | 4: -15% | 1: +55% | 8: +24% |
| sharp watch / all sports | 37: -13% | 13: +4% | 11: -30% | 5: -25% | 3: -52% | 6: +10% | 5: -65% |
| sharp watch / nba | 37: -13% | 13: +4% | 11: -30% | 5: -25% | 3: -52% | 6: +10% | 5: -65% |
| all flags, return at the SHARP price (is a run-up itself a bad sign?) | 245: -0% | 115: +6% | 121: -10% | 103: +12% | 35: -5% | 19: +8% | 46: -12% |

### A2b. If the cap were c cents: flags kept and their ROI at our price

| Lane / sport | cap 0c | cap 1c | cap 2c | cap 3c | cap 4c | cap 5c | cap 6c | no cap | Within 3c minus beyond 3c (90% interval) |
|---|---|---|---|---|---|---|---|---|---|
| all flags | 245: +2.0% | 360: +2.7% | 481: -1.4% | 584: -0.2% | 619: -0.8% | 638: -0.9% | 651: -0.9% | 684: -2.5% | +16.1 (-2 to +33) |
| all lanes / cfb | 30: -6.8% | 52: +10.0% | 78: +7.5% | 106: +5.6% | 115: +3.1% | 117: +4.2% | 119: +2.5% | 122: +1.3% | +32.5 (-5 to +71) |
| all lanes / nba | 116: +0.6% | 146: +5.2% | 178: -0.7% | 195: +1.0% | 206: +0.6% | 217: +0.1% | 224: +0.1% | 239: -2.0% | +16.7 (-12 to +46) |
| all lanes / nfl | 21: +5.1% | 37: +10.5% | 59: -10.1% | 71: -11.7% | 71: -11.7% | 72: -11.0% | 73: -10.1% | 75: -8.5% |  |
| all lanes / nhl | 33: -17.7% | 54: -30.2% | 59: -24.8% | 73: -24.2% | 77: -26.2% | 79: -25.6% | 79: -25.6% | 79: -25.6% |  |
| all lanes / soccer | 31: +20.0% | 56: +9.8% | 90: +8.4% | 115: +9.7% | 119: +10.5% | 119: +10.5% | 120: +11.3% | 123: +8.6% |  |
| sharp A / all sports | 148: -2.4% | 236: -4.6% | 323: -8.2% | 407: -6.7% | 425: -6.8% | 434: -7.1% | 443: -7.4% | 462: -8.3% | +13.8 (-8 to +36) |
| sharp A / cfb | 28: -0.2% | 47: -2.4% | 70: -3.5% | 96: -4.2% | 103: -6.9% | 105: -5.6% | 107: -7.3% | 109: -7.5% | +27.3 (-16 to +68) |
| sharp A / nba | 40: -2.3% | 50: +3.5% | 57: -2.7% | 63: +0.3% | 67: +2.4% | 71: -0.8% | 75: -1.3% | 80: -5.4% | +26.7 (-20 to +68) |
| sharp A / nfl | 17: -6.3% | 30: +8.0% | 50: -18.7% | 62: -18.9% | 62: -18.9% | 62: -18.9% | 63: -17.8% | 65: -15.7% |  |
| sharp A / nhl | 28: -17.8% | 49: -31.6% | 54: -25.5% | 68: -24.7% | 71: -25.9% | 73: -25.2% | 73: -25.2% | 73: -25.2% |  |
| sharp A / soccer | 31: +20.0% | 55: +9.5% | 86: +6.1% | 110: +8.9% | 114: +9.8% | 114: +9.8% | 115: +10.7% | 117: +8.8% |  |
| sharp B / all sports | 60: +21.8% | 74: +33.5% | 97: +28.4% | 111: +31.7% | 125: +27.6% | 129: +27.4% | 132: +28.8% | 142: +24.2% | +34.1 (+2 to +68) |
| sharp B / nba | 39: +16.6% | 46: +22.3% | 60: +13.4% | 66: +16.3% | 70: +14.6% | 71: +15.1% | 73: +16.7% | 79: +16.0% | +2.0 (-50 to +52) |
| sharp watch / all sports | 37: -13.1% | 50: -8.7% | 61: -12.6% | 66: -13.5% | 69: -15.2% | 75: -13.2% | 76: -14.4% | 80: -16.5% | +16.8 (-37 to +64) |
| sharp watch / nba | 37: -13.1% | 50: -8.7% | 61: -12.6% | 66: -13.5% | 69: -15.2% | 75: -13.2% | 76: -14.4% | 80: -16.5% | +16.8 (-37 to +64) |

Walk-forward check: caps fitted on flags logged before 2026-11-20, applied to the flags after. Second half, no cap: +0.9% (-10 to +12) on 342. Flat 3c cap: +1.3% (-9 to +13) on 312. Fitted per-lane caps: +1.1% (-14 to +16) on 161.

### A3. ROI at our price by minutes from the trigger fill to our log

| Lane / sport | 0-5 | 5-15 | 15-60 | 60+ |
|---|---|---|---|---|
| all flags | 204: -8.0% (-21 to +4) | 321: +2.7% (-7 to +13) | 74: +3.2% (-21 to +31) | 85: -14.2% (-33 to +6) |
| all lanes / cfb | 30: -5.0% (-36 to +22) | 77: +3.8% (-14 to +20) | 11: +21.0% (-74 to +161) | 4: -54.1% |
| all lanes / nba | 63: +3.2% (-17 to +24) | 84: -1.7% (-22 to +20) | 28: -4.5% (-36 to +29) | 64: -6.6% (-29 to +18) |
| all lanes / nfl | 25: +3.7% (-37 to +48) | 35: -17.4% (-51 to +17) | 8: -15.4% | 7: +0.7% |
| all lanes / nhl | 25: -38.7% (-68 to -8) | 39: -23.4% (-47 to -0) | 11: +2.3% (-64 to +66) | 4: -42.5% |
| all lanes / soccer | 50: -15.5% (-40 to +9) | 59: +32.5% (+6 to +58) | 11: +1.4% (-56 to +63) | 3: -33.3% |
| sharp A / all sports | 138: -13.5% (-28 to +1) | 208: +1.7% (-11 to +15) | 50: -23.7% (-44 to -2) | 66: -17.5% (-38 to +4) |
| sharp A / cfb | 27: -0.9% (-31 to +26) | 69: -0.6% (-20 to +18) | 9: -59.3% | 4: -54.1% |
| sharp A / nba | 10: -23.2% (-62 to +34) | 10: +15.4% (-39 to +77) | 14: +8.5% (-39 to +61) | 46: -10.3% (-38 to +18) |
| sharp A / nfl | 24: -1.8% (-44 to +42) | 28: -25.3% (-66 to +16) | 6: -45.4% | 7: +0.7% |
| sharp A / nhl | 23: -33.4% (-65 to +1) | 36: -17.0% (-42 to +8) | 10: -29.1% (-73 to +19) | 4: -42.5% |
| sharp A / soccer | 48: -14.6% (-40 to +12) | 57: +34.9% (+6 to +61) | 10: -26.5% (-69 to +11) | 2: +0.0% |
| sharp B / all sports | 38: +8.4% (-18 to +33) | 69: +24.1% (+4 to +45) | 17: +93.1% (+17 to +183) | 18: -7.0% (-50 to +41) |
| sharp B / nba | 25: +21.0% (-12 to +51) | 30: +28.4% (-6 to +66) | 7: -12.2% | 17: -1.5% (-47 to +50) |
| sharp watch / all sports | 28: -3.2% (-33 to +27) | 44: -26.1% (-53 to +2) | 7: -22.9% | 1: +77.0% |
| sharp watch / nba | 28: -3.2% (-33 to +27) | 44: -26.1% (-53 to +2) | 7: -22.9% | 1: +77.0% |

### B. Who to tail: ROI at our price by account tier

| Slice | n | ROI at our price | ROI at sharp price | By sport (n: ROI) |
|---|---|---|---|---|
| sport-proven account (top 200 and sport top 50) | 416 | -7.6% (-17 to +2) | -4.9% (-15 to +5) | cbb 14: -26%; cfb 104: -5%; nba 58: -5%; nfl 53: -22%; nhl 71: -26%; soccer 116: +10% |
| top-200 only | 78 | +1.3% (-16 to +20) | +3.6% (-14 to +23) | nba 62: -4%; nfl 10: +6% |
| top-50 account | 190 | +6.9% (-7 to +22) | +9.9% (-5 to +25) | cbb 29: +17%; cfb 17: +31%; nba 119: +0%; nfl 12: +41% |
| rank 1-10 | 34 | +8.0% (-32 to +60) | +13.0% (-29 to +68) | cbb 13: -11% |
| rank 11-50 | 215 | +2.7% (-10 to +15) | +5.0% (-8 to +18) | cbb 16: +40%; cfb 15: -2%; nba 147: +3%; nfl 21: -4%; soccer 15: -22% |
| rank 51-200 | 435 | -6.0% (-15 to +3) | -3.2% (-12 to +6) | cbb 17: -17%; cfb 100: -2%; nba 91: -10%; nfl 49: -17%; nhl 73: -25%; soccer 105: +14% |
| 1 account | 496 | -4.9% (-13 to +4) | -2.0% (-11 to +7) | cbb 43: +3%; cfb 116: +1%; nba 87: -13%; nfl 59: -12%; nhl 76: -26%; soccer 115: +10% |
| 2+ accounts | 188 | +3.7% (-10 to +17) | +5.8% (-8 to +20) | nba 152: +4%; nfl 16: +6% |
| losing record in this sport | 278 | +1.1% (-11 to +13) | +3.1% (-9 to +16) | cfb 61: +2%; nba 116: +5%; nfl 26: +9%; nhl 54: -17%; soccer 13: +42% |
| no record (under 5 flags) | 229 | -4.1% (-17 to +10) | +0.3% (-13 to +15) | cbb 30: +23%; cfb 47: +10%; nba 44: -25%; nfl 37: -28%; nhl 25: -45%; soccer 46: +26% |
| winning record in this sport | 177 | -6.2% (-19 to +6) | -4.6% (-17 to +8) | cfb 14: -29%; nba 79: +0%; nfl 12: +14%; soccer 64: -10% |
| losing record overall | 318 | +0.6% (-10 to +12) | +2.6% (-8 to +14) | cbb 17: +30%; cfb 63: -0%; nba 111: +1%; nfl 49: -11%; nhl 57: -14%; soccer 21: +42% |
| no record (under 5 flags) | 138 | -3.3% (-20 to +16) | +2.3% (-16 to +23) | cbb 14: +3%; cfb 28: +19%; nba 29: -21%; nfl 12: -34%; nhl 17: -57%; soccer 38: +25% |
| winning record overall | 228 | -6.4% (-17 to +5) | -4.4% (-15 to +7) | cbb 15: -24%; cfb 31: -12%; nba 99: -0%; nfl 14: +21%; soccer 64: -12% |

### C. The rewritten rule applied (flag only)

| Lane | n (real money) | ROI at our price (90% interval) | t | Thirds, oldest to newest | Read | CLV, diagnostic only |
|---|---|---|---|---|---|---|
| tail: sharp A / cbb | 18 (5) | -42.7% (-72 to -11) | -2.15 | +16% / -67% / -78% | HOLD: 18 graded, needs 30 | -4.33 (17) |
| tail: sharp A / cfb | 109 (17) | -7.5% (-22 to +8) | -0.84 | -17% / -13% / +7% | DEMOTE?: 100+ bets and ROI at or below 0 | +0.26 (87) |
| tail: sharp A / nba | 80 (0) | -5.4% (-26 to +17) | -0.43 | -16% / +24% / -22% | HOLD: ROI interval spans 0; CLV -0.09 pts is a lean only | -0.09 (79) |
| tail: sharp A / nfl | 65 (6) | -15.7% (-46 to +16) | -0.81 | -71% / +26% / -3% | HOLD: ROI interval spans 0; CLV +0.06 pts is a lean only | +0.06 (61) |
| tail: sharp A / nhl | 73 (3) | -25.2% (-43 to -7) | -2.33 | -46% / -11% / -19% | DEMOTE?: ROI interval below 0 in a steady decline | +0.15 (72) |
| tail: sharp A / soccer | 117 (87) | +8.8% (-10 to +29) | 0.73 | +19% / +49% / -41% | HOLD: ROI interval spans 0; CLV -0.08 pts is a lean only | -0.08 (110) |
| tail: sharp B / cbb | 28 (6) | +34.6% (+8 to +61) | 2.1 | -16% / +27% / +87% | HOLD: 28 graded, needs 30 | -0.08 (23) |
| tail: sharp B / cfb | 13 (1) | +75.0% (-10 to +183) | 1.2 | +108% / +171% / -27% | HOLD: 13 graded, needs 30 | +0.82 (10) |
| tail: sharp B / nba | 79 (15) | +16.0% (-4 to +37) | 1.31 | -2% / +38% / +12% | HOLD: ROI interval spans 0; CLV -0.66 pts is a lean only | -0.66 (77) |
| tail: sharp B / nfl | 10 (0) | +38.2% (-4 to +77) | 1.49 | +29% / +72% / +20% | HOLD: 10 graded, needs 30 | -0.40 (9) |
| tail: sharp B / nhl | 6 (0) | -30.6% (-100 to +108) | -0.44 | -100% / +108% / -100% | HOLD: 6 graded, needs 30 | -1.55 (6) |
| tail: sharp B / soccer | 6 (3) | +5.8% (-78 to +111) | 0.1 | -100% / +152% / -34% | HOLD: 6 graded, needs 30 | -0.66 (4) |
| tail: sharp C / cbb | 65 (0) | +3.9% (-15 to +23) | 0.33 | +15% / +8% / -10% | HOLD: ROI interval spans 0; CLV -0.01 pts is a lean only | -0.01 (58) |
| tail: sharp C / cfb | 7 (0) | -16.6% (-73 to +43) | -0.42 | +101% / -9% / -100% | HOLD: 7 graded, needs 30 | +0.94 (6) |
| tail: sharp C / nba | 15 (0) | -0.8% (-39 to +37) | -0.04 | +49% / -25% / -27% | HOLD: 15 graded, needs 30 | +1.78 (15) |
| tail: sharp C / nfl | 11 (0) | +6.5% (-43 to +57) | 0.21 | +100% / +21% / -58% | HOLD: 11 graded, needs 30 | +0.71 (11) |
| tail: sharp C / nhl | 6 (0) | +4.9% (-74 to +83) | 0.1 | -21% / -4% / +39% | HOLD: 6 graded, needs 30 | -0.32 (6) |
| tail: sharp watch / nba | 80 (4) | -16.5% (-35 to +3) | -1.39 | -36% / -17% / +2% | HOLD: ROI interval spans 0; CLV -0.46 pts is a lean only | -0.46 (80) |
| system lane: curve / lean C | 50 (32) | -24.2% (-46 to -2) | -1.83 | -28% / -10% / -33% | DEMOTE?: ROI interval below 0 in a steady decline | -3.59 (36) |
| system lane: curve / paper P | 93 (0) | -13.7% (-29 to +2) | -1.37 | -25% / -3% / -13% | HOLD: ROI interval spans 0; CLV -1.75 pts is a lean only | -1.75 (25) |
| system lane: curve / system A | 50 (44) | -17.7% (-41 to +5) | -1.28 | -26% / -2% / -24% | HOLD: ROI interval spans 0 |  |
| system lane: curve / system B | 5 (4) | -100.0% (-100 to -100) | None | -100% / -100% / -100% | HOLD: 5 graded, needs 30 |  |
| system lane: lean C | 205 (144) | +0.9% (-9 to +10) | 0.15 | +9% / +7% / -13% | HOLD: ROI interval spans 0; CLV -1.55 pts is a lean only | -1.55 (200) |
| system lane: paper P | 315 (0) | -10.2% (-20 to -1) | -1.72 | -23% / -20% / +13% | DEMOTE?: 100+ bets and ROI at or below 0 | -2.45 (301) |
| system lane: system A | 71 (64) | +24.8% (+6 to +43) | 2.25 | +28% / +29% / +18% | PROMOTE?: ROI interval above 0 and the plateau holds | +0.15 (62) |
| system lane: system B | 73 (56) | -6.7% (-24 to +11) | -0.62 | +2% / -14% / -8% | HOLD: ROI interval spans 0; CLV -1.40 pts is a lean only | -1.40 (71) |
| system rule: cfb_day_over (cfb) | 38 (1) | -13.0% (-39 to +13) | -0.81 | -68% / +14% / +11% | HOLD: ROI interval spans 0; CLV -3.49 pts is a lean only | -3.49 (34) |
| system rule: cfb_q1_under_curve (cfb) | 55 (44) | -18.3% (-40 to +5) | -1.39 | -22% / -15% / -18% | HOLD: ROI interval spans 0 |  |
| system rule: cfb_road_dog_low_total (cfb) | 36 (7) | -24.0% (-50 to +3) | -1.49 | +15% / -19% / -68% | HOLD: ROI interval spans 0; CLV -4.17 pts is a lean only | -4.17 (31) |
| system rule: cfb_tt_under_curve (cfb) | 57 (15) | -20.3% (-41 to -1) | -1.65 | -42% / +20% / -39% | DEMOTE?: ROI interval below 0 in a steady decline | -2.99 (30) |
| system rule: nba_ats_hot_home (nba) | 31 (13) | -1.7% (-31 to +24) | -0.09 | +51% / -44% / -12% | HOLD: ROI interval spans 0; CLV -1.87 pts is a lean only | -1.87 (30) |
| system rule: nba_momentum (nba) | 80 (0) | -20.3% (-44 to +4) | -1.4 | -26% / -61% / +23% | HOLD: ROI interval spans 0; CLV -1.51 pts is a lean only | -1.51 (79) |
| system rule: nhl_p3_under_curve (nhl) | 52 (5) | -32.1% (-53 to -10) | -2.43 | -50% / -35% / -12% | DEMOTE?: ROI interval below 0 in a steady decline |  |
| system rule: xch_homedog_fade (cfb) | 43 (18) | -3.7% (-20 to +12) | -0.37 | -12% / +1% / -0% | HOLD: ROI interval spans 0; CLV -0.92 pts is a lean only | -0.92 (43) |
| system rule: xch_homedog_fade (nba) | 47 (18) | -4.1% (-19 to +10) | -0.44 | +9% / +2% / -21% | HOLD: ROI interval spans 0; CLV -1.50 pts is a lean only | -1.50 (47) |
| system rule: xch_homedog_fade (nhl) | 64 (35) | +7.1% (-7 to +20) | 0.88 | +19% / -3% / +6% | HOLD: ROI interval spans 0; CLV -0.63 pts is a lean only | -0.63 (64) |

### D. Systems: ROI at the flag price, by time to the start, and the cost of waiting

| Lane | n | ROI at flag price | under 1h | 1-3h | 3-12h | 12-24h | 24h+ | Same rows at the close price | Cost of waiting to the close (ROI pts) | Price drift to close (c) | A 1c+ better price showed up later |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all system rows | 862 | -6.5% (-12 to -1) | 52: -23% | 379: -9% | 79: +6% | 68: +9% | 284: -8% | -1.4% (-8 to +5) | -1.6% (-2 to -1) | -1.11 | 54% of 746 |
| curve / lean C | 50 | -24.2% (-46 to -2) | 7: +39% | 38: -35% | 5: -34% | 0 | 0 | -23.1% (-46 to +0) | -0.7% (-2 to +0) | -0.67 | 44% of 46 |
| curve / paper P | 93 | -13.7% (-30 to +3) | 8: +12% | 79: -17% | 6: -8% | 0 | 0 | +0.6% (-27 to +26) | -1.2% (-3 to +0) | -0.5 | 47% of 36 |
| curve / system A | 50 | -17.7% (-40 to +3) | 4: -100% | 40: -6% | 6: -38% | 0 | 0 |  |  |  |  |
| lean C | 205 | +0.9% (-9 to +10) | 5: +40% | 103: -2% | 16: -17% | 22: +23% | 59: +0% | +4.1% (-6 to +14) | -2.2% (-3 to -1) | -1.04 | 46% of 205 |
| paper P | 315 | -10.2% (-20 to +0) | 28: -48% | 112: +2% | 20: +15% | 30: -8% | 125: -17% | -5.8% (-16 to +4) | -2.8% (-4 to -2) | -1.82 | 61% of 315 |
| real-money system rows | 344 | +5.7% (-3 to +14) | 15: +11% | 134: -6% | 42: +9% | 32: +34% | 121: +9% | +9.6% (+0 to +19) | +0.1% (-1 to +1) | -0.03 | 45% of 294 |
| system A | 71 | +24.8% (+6 to +42) | 0 | 2: +100% | 15: +45% | 13: +36% | 41: +10% | +22.1% (+3 to +40) | +2.4% (+1 to +4) | 0.63 | 46% of 71 |
| system B | 73 | -6.7% (-24 to +10) | 0 | 0 | 11: +24% | 3: -34% | 59: -11% | -7.3% (-25 to +10) | +0.5% (-1 to +2) | -0.45 | 63% of 73 |
