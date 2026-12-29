# Wallet grading per wallet x sport (12/5)

Paper research only. Nothing on the board, tiers, sizes or auto-bettor changed.

## Setup

- **Rules:** fixed before any out-of-sample number in `docs/research/WALLET_GRADES_PREREG_2026-12-05.md` (commit cd55ac515a).
- **Script and test:** `sharp/research/wallet_grades.py`, `tests/test_wallet_grades.py`.
- **Inputs (origin/main 387b2d0fbe):**
  - `data/polymarket/sharp_fills.jsonl`: 31,733 fills from 117 wallets since 10/10.
  - ESPN finals.
  - `closes.jsonl.gz` Pinnacle closes, ml / spread / total.
  - `bet_log.json` built 2026-12-06T03:19Z.
- **Mapping:**
  - 30,759 fills mapped to our games before start (115 wallets). Games start 11/02 to 12/08.
  - These form 10,484 wallet positions; 6,538 are graded (final plus a Pinnacle row at the exact line).

## In-sample check (all wallets, before 11/16)

- 2,808 graded positions, 1,429-1,379.
- Lift +0.77 pts over the no-vig close, -0.68 after vig, t -0.55.
- Flat ROI at the vigged Pinnacle close: -2.3%.

This matches Sharp Flow's raw result (52.8% WR, -0.3% ROI): the leaderboard as a whole has no edge.

## Walk-forward

Expanding window. Fold k grades wallets (and applies exclusions) only on games before Dk, and scores only games in [Dk, Dk+1).

| Cutoff D | Latest fitting game | First scored game | Wallets in fit | Excluded (MM / clear trader / arb) | Qualified (20+) | Good | OOS graded signals |
|---|---|---|---|---|---|---|---|
| 2026-11-16 | 2026-11-15T23:00Z | 2026-11-16T00:00Z | 100 | 6 / 6 / 9 | 13 | 8 | 81 |
| 2026-11-23 | 2026-11-22T23:30Z | 2026-11-23T00:00Z | 105 | 7 / 9 / 8 | 14 | 7 | 73 |
| 2026-11-30 | 2026-11-29T23:30Z | 2026-11-30T01:20Z | 110 | 9 / 11 / 7 | 26 | 10 | 58 |

**The leak check is a script check, not a statement.** `check_no_leak` runs inside the script and fails the run if any fitting row starts on or after its cutoff, or any scored row falls outside its window.
- The run passed.
- `WG_FOLDS=<out>_folds.json python3 -m unittest tests.test_wallet_grades` re-checks the saved folds (5 tests, OK).
- The test also proves the check catches a planted future game.

## Out-of-sample signal: good wallets' net dollar margin, 40% cap

| Slice | N | Games | Record | Lift vs no-vig | Lift after vig (95% CI) | t | ROI at Pinnacle close |
|---|---|---|---|---|---|---|---|
| **Primary (pre-registered)** | **212** | 170 | 114-98 | +3.49 | **+2.04** (-4.6 to +8.7) | **0.60** | +5.6% |
| Fold 11/16 | 81 | 64 | 43-38 | +2.41 | +1.01 | 0.19 | +1.9% |
| Fold 11/23 | 73 | 59 | 36-37 | -1.37 | -2.74 | -0.44 | -2.7% |
| Fold 11/30 | 58 | 47 | 35-23 | +11.12 | +9.50 | 1.50 | +21.3% |
| NBA / NHL / CFB / CBB | 105 / 63 / 27 / 17 | | | +2.6 / +4.9 / +3.5 / +3.7 | +1.3 / +3.5 / +1.9 / +1.5 | 0.26 / 0.55 / 0.22 / 0.11 | |
| 2+ good wallets on the side (secondary) | 19 | 17 | 13-6 | +20.0 | +18.7 | 1.90 | +37.5% |
| Count margin >= 2 (secondary, Sharp Flow's cut) | 14 | 13 | 9-5 | +16.7 | +15.4 | 1.22 | +31.5% |
| Good = lift t >= 1 (secondary) | 147 | 126 | 76-71 | +0.92 | -0.58 | -0.14 | -0.2% |
| Ungraded: every non-excluded wallet, same cap | 717 | 512 | 388-329 | +2.99 | +1.46 | 0.76 | +3.3% |

**The comparison with "sharp accts with" on the same games:**
- Paired, on the 198 game-markets where both the graded signal and the ungraded all-wallet margin fire:
  - graded +1.80 pts after vig, ungraded +2.35;
  - difference -0.55 pts (t -0.23);
  - they took the same side on 177 of 198.
- Board rows tagged "sharp accts with" on the same OOS games: 91 positions, -5.63 pts lift, -13.4% ROI. Since 11/16, all such rows: 210 positions, -2.04 pts, -4.8%.

## The bar

| Requirement | Result | Pass |
|---|---|---|
| Walk-forward, no grade uses later games | Script check passed (table above) | Yes |
| 100+ out-of-sample bets | 212 | Yes |
| Beats the Pinnacle close by 2+ pts after vig with t >= 3 | +2.04 pts, t 0.60 | **No** |
| Beats "sharp accts with" on the same games | Beats the board's tagged rows (+2.0 vs -5.6, unpaired), but not the ungraded dollar margin (paired -0.55, t -0.23) | **No** |

## Reading it

- **Grading adds nothing measurable.** Our graded wallets and the whole cleaned leaderboard pick the same side 89% of the time, with the same result.
- **What the 20-bet floor shows about Sharp Flow's number.** Sharp Flow reports +9.7 pts for whitelisted wallets after only 2 bets each, inside their own sample. With a 20-bet floor and a true walk-forward, the edge drops to +3.5 pts before vig, and the fold-to-fold swing (-1.4 to +11.1) is mostly noise.
- **The "2+ good wallets" cut (13-6) is too small to read** and was not the pre-registered test.
- **Where the board's tag loses ground.** The cleaned Polymarket dollar margin itself is about +1.5 pts after vig at the close (t 0.76). The board's "sharp accts with" rows lose -2 to -6 pts on the same window. Part of the gap is likely when and at what price the board follows, not which wallets it follows. This is a hypothesis for a later test, not a finding.

**Caveats:**
- The signal uses every fill up to game start, which is more than a live tag would see.
- Lift and ROI are measured at the Pinnacle closing price, which a real bet may not get.

## Recommendation (not applied)

- **No paper lane for the wallet score.** It fails the t >= 3 bar and does not beat the ungraded margin.
- Keep the script and re-run it unchanged on the 1/4 read date with 4 more weeks. If it is re-run sooner, the result is context only.
- **Not recommended:** tuning the "good" definition until it passes. Five variants have been looked at already (see the joint signal report for the count of rules tried).
