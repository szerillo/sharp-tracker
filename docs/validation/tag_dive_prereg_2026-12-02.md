# Tag deep dive: pre-registration (12/2/2026)

Written after looking at the TRAIN rows only (game start before 2026-11-18T00:00Z) and BEFORE any holdout number (start from
2026-11-18T00:00Z) was computed. Script: `sharp/research/tag_dive.py`, input `data/state/bet_log.json` built 2026-12-02T16:19:34Z.
Method in the script's docstring: one row per position, flat 0.25u, fee-inclusive, held / paper / pass / bet rows, dropped excluded.

Caveat stated up front: the board's tag_stats (which suggested several of these) mix both periods, so the hypotheses were not formed blind
to the holdout rows. The test below is still only run once, on the holdout, with these five filters and directions fixed here.

## The five filters (direction fixed)

| # | Universe | Filter | Predicted direction | Train (n, ROI, 95% range, two-sided p) | Action if it survives |
|---|---|---|---|---|---|
| F1 | system rows | Kalshi move against | loses (ROI < 0) | 111, -20.3% (-36.5 to -4.8), p 0.018 | keeps the existing Kalshi-against cancel |
| F2 | system rows | sharp flag also (stacking) | loses | 104, -22.5% (-40.1 to -5.1), p 0.013 | warn on system rows a sharp flag also backs |
| F3 | sharp rows | big money with | loses | 72, -36.6% (-58.3 to -15.6), p 0.013 | warn or block sharp flags with big money on the same side |
| F4 | system rows | clean (no tag at all) | loses | 392, -8.6% (-16.3 to -1.1), p 0.033 | warn: a system row no other signal touches |
| F5 | system rows | big money against | wins (ROI > 0) | 137, +10.2% (-4.1 to +23.8), p 0.16 | candidate tier upgrade |

## Test

- Holdout only. For each filter, a one-sided p in the predicted direction: the share of 20,000 break-even simulations (each bet won with
  probability = its price, same fees) at least as extreme as the holdout result.
- Multiple comparisons across the five: Holm (family-wise 5%) and Benjamini-Hochberg (FDR 10%). A filter "survives" on Holm at 0.05.
- Reported but not tested: the holdout tag tables, two-tag combos with 25+ rows, Kalshi against vs non-Kalshi sharp move against.
- No live change follows from this; any survivor goes to Sean as block/warn or an upgrade.
