# Joint signal test (12/5)

Paper research only. Nothing on the board, tiers, sizes or auto-bettor changed.

- Script: `sharp/research/joint_signals.py`. Input: `bet_log.json` built 2026-12-06T03:19:15Z (origin/main 387b2d0fbe).
- Unit: one graded board position (event, market, side, line), dropped rows excluded. A position's tags are the union over every row on it. Watch rows count as "<rule> with" on their own side.
- Outcome: lift = won minus the Pinnacle no-vig close, in win-probability points (nv close = price + clv_nv/100).
  - Correction 12/8: bet_log's close is Pinnacle for about 59% of rows and a Novig mid for the rest. On Pinnacle-sourced closes only, the results below hold (docs/research/FABLE_REVIEW_2026-12-08.md).
- Model: OLS on all 16 features at once. Controls are the no-vig close and sport. Standard errors are clustered by game.
- Second model: flat 1u ROI at the best logged price.
- p is two-sided (normal). Holm runs across the 16 features.
- Sample: 6,195 positions on 2,478 games. Baseline lift +0.19 pts.
  - cbb 2,453, nba 1,046, cfb 871, nhl 863, tennis 379, nfl 309, soccer 230, mma 44.

## Each tag, controlling for the others

| Feature | N | Alone: lift / ROI | Joint lift, pts (95% CI) | t | p | Holm | Joint ROI coef (t) |
|---|---|---|---|---|---|---|---|
| big money with | 1,195 | -4.2 / -9.0% | **-5.70** (-9.6 to -1.8) | -2.83 | 0.005 | 0.074 | -10.0 (-2.38) |
| Kalshi move against | 338 | -5.4 / -15.1% | **-8.59** (-15.0 to -2.1) | -2.61 | 0.009 | 0.136 | -19.7 (-2.83) |
| sharp flag against | 209 | +7.4 / +12.2% | **+10.99** (+1.8 to +20.2) | +2.34 | 0.019 | 0.270 | +21.8 (+2.18) |
| big money against | 332 | +6.0 / +11.4% | **+6.73** (+0.4 to +13.1) | +2.07 | 0.038 | 0.500 | +15.8 (+2.11) |
| system against | 159 | -4.9 / -11.2% | -6.47 (-15.1 to +2.2) | -1.47 | 0.14 | 1 | -12.4 (-1.27) |
| sharp accts with | 354 | -2.1 / -5.4% | -4.59 (-11.2 to +2.1) | -1.36 | 0.17 | 1 | -8.9 (-1.23) |
| sharp move with | 841 | -1.2 / -1.4% | -2.34 (-6.7 to +2.0) | -1.05 | 0.29 | 1 | -3.0 (-0.62) |
| system row | 1,078 | -0.5 / -5.0% | -1.81 (-6.5 to +2.9) | -0.75 | 0.45 | 1 | -7.1 (-1.47) |
| bet back with | 1,352 | -0.5 / -3.1% | -1.39 (-5.2 to +2.4) | -0.72 | 0.47 | 1 | -3.3 (-0.81) |
| bet back against | 285 | -0.3 / +0.8% | -1.24 (-8.7 to +6.2) | -0.33 | 0.74 | 1 | +0.6 (+0.07) |
| Kalshi move with | 2,410 | +1.4 / +1.5% | +0.49 (-3.0 to +4.0) | +0.28 | 0.78 | 1 | +0.2 (+0.06) |
| stale book row | 183 | -0.9 / -1.4% | +0.63 (-6.9 to +8.1) | +0.16 | 0.87 | 1 | +4.2 (+0.49) |
| sharp flag row | 722 | -0.5 / -0.9% | +0.44 (-4.4 to +5.3) | +0.18 | 0.86 | 1 | +3.1 (+0.59) |
| sharp accts against | 559 | +1.6 / +2.0% | +0.12 (-6.4 to +6.6) | +0.04 | 0.97 | 1 | +0.9 (+0.13) |
| sharp move against | 160 | +1.0 / -4.1% | -0.04 (-8.6 to +8.5) | -0.01 | 0.99 | 1 | -5.7 (-0.62) |
| middle | 54 | +4.6 / +7.4% | +0.04 (-9.2 to +9.3) | +0.01 | 0.99 | 1 | -1.4 (-0.14) |

- **Nothing passes Holm at 5%.** The closest is "big money with" (Holm 0.074).
- The four with an unadjusted CI clear of zero point the same way in both models (lift and ROI).

**Why these differ from Kirk's tag_stats.** Kirk's figures (for example sharp accts with n 121, -10.5%) come from one table each, on live rows only. Here every board position is counted once, with all tags at once.

## Same bet counted twice (phi, positions sharing both tags; pairs with |phi| >= 0.15 and 20+ shared)

| Pair | phi | Both |
|---|---|---|
| sharp accts against / sharp flag against | **0.58** | 206 |
| sharp flag against / middle | 0.39 | 42 |
| sharp accts against / bet back against | 0.36 | 158 |
| sharp accts against / sharp flag row | 0.35 | 267 |
| sharp accts with / sharp accts against | 0.34 | 174 (sharp money on both sides of one position) |
| sharp accts with / sharp flag row | 0.32 | 190 |
| sharp accts against / Kalshi move against | 0.32 | 159 |
| Kalshi move against / sharp flag against | 0.29 | 85 |
| bet back against / sharp flag row | 0.28 | 148 |
| Kalshi move with / bet back with | -0.24 | 226 |

- **sharp accts against and sharp flag against are largely one signal.** A sharp flag on the other side is usually the same Polymarket accounts.
  - In the joint model, the credit goes to "sharp flag against" (+11.0). "Sharp accts against" adds nothing (+0.1).
- Every other pair is below 0.4, so the joint coefficients are identifiable. The full list is in the script output.

## Rules and tags ever tried (lower bound)

At least **167**:
- 61 distinct rules logged in bet_log (system 30, sharp 8, tennis 5, curve 5, paper 5, watch 4, props 3, MMA 1);
- 16 features here;
- 5 pre-registered tag-dive filters (12/2);
- about 80 exploratory tag combinations in the 12/2 tag dive;
- 5 wallet-signal variants (12/5).

Retired rules no longer in bet_log are not counted.

At this many looks, an unadjusted p of 0.04 is expected by chance several times over. Only effects that replicate count.

## Recommendations (not applied; Sean decides)

| Tag | Recommendation | Why |
|---|---|---|
| big money with | **Down-weight.** Never a reason to bet or to size up; treat it as a crowding warning. Pre-reg C3 (12/4) already tests it on sharp rows. | Most negative and most consistent. Joint -5.7 pts, ROI -10%, Holm 0.074. |
| Kalshi move against | **Keep the hold** as is. | Joint -8.6 pts, ROI -19.7%, consistent with 12/2 and 12/4. |
| sharp accts with | **Drop as a confirmation** (display only, no weight). | No edge after controls (-4.6, CI spans 0). The wallet test below finds no graded version that beats it either. |
| Kalshi move with | **Display only**, no weight. | +0.5 pts once the other tags are held fixed. Kirk's +9.2% is a live-row subset. |
| bet back with / against, sharp move with / against, stale book row, system row, sharp flag row, middle | **Display only.** | All within ±2.4 pts, t under 1.1. |
| sharp accts against | **Fold into sharp flag against** (same bet, phi 0.58). | |
| sharp flag against, big money against | **Keep on paper; do not promote.** Re-read on the 1/4 read date. | Positive and consistent (+11.0 and +6.7), but Holm 0.27 and 0.50. "Big money against" is already a paper rule (+6.5%). |
