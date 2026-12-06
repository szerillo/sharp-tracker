# Wallet grading: pre-registration (12/5, before any out-of-sample number was computed)

Paper research only. Nothing here touches the board, tiers, sizes or the auto-bettor.

## Data
- Fills: `data/polymarket/sharp_fills.jsonl` (top-200 Polymarket sports accounts plus specialists), mapped to our games with
  `sharp_live.map_rows` (same 15-minute start window and nickname match the board uses). Only fills placed before the game start.
- Finals: ESPN scores in `data/<sport>/schedule.json` (completed games only). Pushes are left out.
- Close: Pinnacle no-vig close (`p_close`) and Pinnacle vigged close (`close_implied`) from `data/state/closes.jsonl.gz`,
  matched on event, market (ml / spread / total), side and the exact line. A position with no Pinnacle row at its line is not graded.
- Soccer 3-way moneyline (Yes / No markets) is left out (no clean 2-way close). Soccer spreads and totals stay in.

## Positions and exclusions
- Position = wallet x game x market family (ml, spread, total). Dollars are summed by direction (home / away; over / under) across
  every line the wallet bought.
- Two-sided: the smaller direction holds at least 25% of the larger direction's dollars.
- Arbitrage: a two-sided position whose average prices on the two directions sum below 1.00. Arb positions are dropped.
- Net position: direction with more dollars; net dollars = larger minus smaller; price = dollar-weighted average price on that
  direction; line = the line holding the most dollars on that direction.
- Wallets excluded (computed only from fills on games before the fold cutoff; no outcomes used):
  - market maker: 30% or more of its positions are two-sided (10+ positions);
  - clear trader (Sharp Flow's rule): two or more UTC days on which it was two-sided on 2+ games;
  - arbitrage: 2 or more arb positions.

## Grades (per wallet x sport)
- Graded bet = net position with a final and a Pinnacle row at its line.
- Lift = won minus Pinnacle no-vig close (win-probability points). Flat 1u ROI at the wallet's own average price (gross).
- Qualifies: 20 or more graded bets before the cutoff.
- Good: qualified AND lift > 0 AND ROI > 0. (Secondary, exploratory only: good = lift t-stat >= 1.)

## Walk-forward (expanding window)
- Folds: cutoffs D1 = 2026-11-16, D2 = 2026-11-23, D3 = 2026-11-30. Fold k fits grades and exclusions on games starting before
  Dk and scores only games starting in [Dk, Dk+1) (fold 3 runs to the last completed game).
- Script check (`check_no_leak`): fails the run if any fitting row starts on or after its cutoff, or any scored row starts before it.

## Signal
- Per game x market family: each good wallet's (in that sport) net dollars, signed by direction. Each wallet capped at 40% of the
  gross good-wallet dollars on that game-market. Net margin = sum of capped dollars. The signal bets the direction with margin > 0.
- Line graded: the line holding the most good-wallet dollars on that direction.
- Secondary (reported, not deciding): 2+ good wallets on the side; count margin >= 2.

## Bar for a paper lane (all must hold, else it stays a research note)
1. 100 or more out-of-sample signal bets.
2. Lift over the Pinnacle VIGGED close (after vig) >= +2.0 pts with t >= 3 (standard errors clustered by game).
3. On the same game-markets, beats "sharp accts with" (the ungraded all-account dollar margin, same cap), paired by game-market.
   Also reported: board rows tagged "sharp accts with" on the same games.
