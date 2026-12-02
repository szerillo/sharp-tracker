# Weekly profit re-rank, 12/2/2026

For Sean (via Kirk). Source: `data/state/bet_log.json` built 2026-12-02T15:30:27Z (origin/main 93605ff6e6). Script:
`sharp/research/weekly_rerank.py` (local branch `rerank-1202`, not pushed). Paper research only. Nothing on the board, the tiers,
the schedules or the automations was changed. Every recommendation below waits for Sean.

Offline window: nothing was placed 11/30 6pm to 12/2 10:30am ET. Grading kept running, so rows in that window are graded flags,
not bets.

## How the numbers are built

- **Two views per rule.**
  - **All flags** counts every row of the rule with status bet, held, paper or pass. Dropped rows are left out. This view measures the rule's edge, and it is the view Kirk's first pass used.
  - **Live bets** counts only rows with status `bet`, which is what was actually staked.
- **Flat 0.25u** from the logged price. Favourites bet to win 0.25u; even or plus money risks 0.25u. The loss is capped at 19x, as in `sharp/bet_log.units`.
- **Fees.** Kalshi prices already include its fee. This is my reading of Kirk's note, so check it:

  | Venue | Fee charged | Applies to |
  |---|---|---|
  | Novig | 0.03 x contracts x p(1-p) | rows flagged from 12/1 05:00Z |
  | Polymarket | 0.11 x contracts x p(1-p) | all rows |
  | ProphetX | 1% of winnings | all rows |

  Contracts are to-win / (1-p) for favourites and risk / p for dogs. If the Polymarket fee is really 0.11% of notional, it is close to zero, and the gross column is the right one. Gross and net are both shown wherever they differ.
- **Windows** are set by game start: all-time, the last 14 days and the last 7 days before the build.
- **ROI** is net units divided by units risked.
- **Chance-at-break-even** comes from 20,000 simulations in which each bet wins with probability equal to its price, with the same fees charged.
  - p_bad is the share of simulations that came out this bad or worse.
  - p_good is the share that came out this good or better.
- **Halves** split the rule's graded rows into the first and second half by start time. ROI is shown for each half.
- **CLV** is the mean of the logged `clv`. It is a secondary check only and decides nothing.

## The bars

**Pre-registered** (Sean's 11/24 amendment in `docs/checkpoint_rules_2026-11-02.md`; profit only):

- **RETIRE line:** either
  - 50+ graded, ≤5% chance at break-even, and negative ROI in both halves; or
  - 25+ graded, ≤1% chance.

  For a rule picked on a Bet Labs backtest, the live 90% ROI range must also sit entirely below the backtest ROI.
- **REVIEW line:** 15+ graded, ≤10% chance. This flags the rule and changes nothing.
- **PROMOTE line (paper to live C, 0.25u):** 100+ graded, ≤10% chance of a result this good after fees, and positive ROI in both halves.
- **Watch signals** are not retired before 300+ settled. One week is never enough. Nothing changes without Sean.

**Not pre-registered:** there is no registered DEMOTE line. In the tables below I use one, which is my proposal for Sean to accept or reject: a live rule moves to paper when the all-flags view is on the REVIEW line AND ROI is negative in both halves. Everything that is losing but sits above that line stays live.

## 1. Live rules (10+ graded on either view)

The tables are sorted by all-flags net units. The 90% range shown in the "90% ROI" column (bootstrap) is for the all-flags view.

| Rule | All flags: n, rec, units net (gross), ROI | 14d | 7d | Live bets: n, units net | p_bad / p_good (all flags) | Halves | 90% ROI | CLV | Line |
|---|---|---|---|---|---|---|---|---|---|
| sharp A soccer, all labels | 84, 49-35, +4.48 (+5.91), +16.5% | 45, +2.78 | 24, +2.31 | 58, +0.50 (+1.48) | 0.95 / 0.047 | +11.8 / +20.7 | | -0.13 | none |
| sharp A soccer, "top-200 also top-50" | 75, 45-30, +4.47 (+5.74), +18.5% | 37, +2.50 | 19, +0.89 | 52, +1.43 (+2.31) | 0.96 / 0.043 | +20.2 / +17.0 | | -0.01 | none |
| xch_homedog_fade (nhl) | 54, 41-13, +3.38, +11.6% | 26, +0.99 | 17, +0.42 | 26, +1.72 | 0.90 / 0.096 | +14.8 / +8.4 | | -0.02 | none |
| tennis_fs_fav | 53, 37-16, +2.89, +11.4% | 8, +0.93 | 3, +0.83 | 44, +1.71 | 0.88 / 0.12 | +21.3 / +4.6 | | +2.59 | none |
| wind1014 | 16, 12-4, +2.01, +47.6% | 4, +1.03 | 4, +1.03 | 15, +2.26 | 0.99 / 0.015 | +71.1 / +24.1 | +11 to +83 | +1.75 | none |
| sharp B nba | 65, 37-28, +1.93 (+3.01), +8.4% | 25, +1.53 | 12, +0.52 | 9, +1.38 | 0.87 / 0.13 | +5.2 / +12.9 | | -0.45 | none |
| nba_threes_under_gap | 34, 20-14, +1.85, +19.9% | 22, +1.33 | 11, +0.45 | 34, +1.85 | 0.87 / 0.13 | +7.2 / +32.1 | | n/a | none |
| nba_under_good_home_over | 17, 12-5, +1.74, +39.2% | 4, +0.51 | 3, +0.77 | 16, +1.48 | 0.97 / 0.030 | +46.4 / +32.6 | +5 to +73 | +2.14 | none |
| cfb_wind14 | 25, 16-9, +1.71, +26.5% | 9, -0.81 | 2, +0.51 | 22, +1.46 | 0.89 / 0.11 | +65.8 / -9.3 | | -0.11 | none |
| cbb_under_good_over_drop | 14, 10-4, +1.48, +38.9% | 8, +1.50 | 6, +1.00 | 6, +0.97 | 0.96 / 0.045 | +12.0 / +66.3 | -1 to +75 | +1.62 | none |
| wind1014_1h | 12, 9-3, +1.47, +45.7% | 3, +0.23 | 3, +0.23 | 11, +1.72 | 0.93 / 0.074 | +61.6 / +29.9 | | +0.26 | none |
| nhl_prop_under_gap | 46, 24-22, +1.13, +9.3% | 22, +1.06 | 11, +0.58 | 44, +1.63 | 0.72 / 0.28 | -3.0 / +21.9 | | n/a | none |
| nhl_p1_spread_curve | 15, 10-5, +0.85, +14.0% | 6, +0.28 | 5, +0.03 | 10, +0.75 | 0.76 / 0.25 | +19.7 / +7.9 | | +0.28 | none |
| nba_ats_hot_home | 29, 15-14, -0.09, -1.1% | 14, -0.71 | 9, -0.38 | 13, +0.59 | 0.53 / 0.47 | +23.2 / -23.7 | | -1.16 | none |
| xch_homedog_fade (nba) | 42, 30-12, -0.82, -2.7% | 16, -0.88 | 6, -0.59 | 14, -0.53 | 0.37 / 0.63 | -1.3 / -4.1 | | -0.56 | none |
| cfb_homefav_7510_under | 13, 5-8, -0.83, -24.1% | 3, -0.25 | 3, -0.25 | 12, -0.57 | 0.24 / 0.76 | -2.5 / -43.0 | -69 to +21 | -1.84 | none |
| vrest8_1h | 12, 5-7, -0.69, -21.1% | 4, -0.09 | 3, -0.35 | 10, -0.67 | 0.17 / 0.83 | -4.0 / -37.5 | -69 to +28 | -0.85 | none |
| tennis_serve_dog | 133, 61-72, -0.98 (-0.96), -2.9% | 57, -2.49 | 28, -1.55 | 61, -1.94 | 0.39 / 0.61 | +8.6 / -14.3 | -19 to +12 | -1.61 | none |
| cfb_day_over | 37, 17-20, -1.26, -12.5% | 19, +1.62 | 10, +0.41 | 1, +0.25 | 0.19 / 0.81 | -58.1 / +31.8 | | -2.68 | none |
| nhl_early_home_fav_qual | 26, 13-13, -1.46 (-1.38), -14.5% | 4, -1.30 | 1, -0.41 | 16, -0.49 | 0.19 / 0.81 | -4.7 / -21.5 | -42 to +11 | -0.97 | none |
| xch_homedog_fade (cfb) | 42, 29-13, -1.52, -5.3% | 21, +0.67 | 10, -1.19 | 17, -0.49 | 0.28 / 0.72 | -15.2 / +4.7 | | -0.26 | none |
| cfb_tt_under_curve | 51, 23-28, -1.99, -13.5% | 21, -0.04 | 13, -1.03 | 11, -0.96 | 0.16 / 0.84 | -30.7 / +3.6 | | -1.38 | none |
| sharp A cfb, all labels | 107, 51-56, -3.90 (-2.33), -13.1% | 46, +1.25 | 32, -0.57 | 17, -0.73 | 0.20 / 0.80 | -26.0 / +0.2 | | +0.77 | none |
| cfb_q1_under_curve | 55, 23-32, -2.47, -16.7% | 24, -0.58 | 13, -0.91 | 44, -1.11 | 0.12 / 0.88 | -25.9 / -7.7 | -38 to +6 | n/a | none (closest: halves both negative, p 0.12) |
| nhl_loss_streak_over | 17, 6-11, -1.68 (-1.60), -34.9% | 7, +0.14 | 3, -0.34 | 2, +0.51 | 0.067 / 0.93 | -79.4 / +1.0 | -69 to +1 | -7.36 | REVIEW |
| cfb_road_dog_low_total | 36, 14-22, -2.42, -25.2% | 13, -1.94 | 6, -1.63 | 7, -1.34 | 0.047 / 0.95 | -3.5 / -46.5 | -52 to +2 | -3.35 | REVIEW |
| tennis_hot_fav | 57, 36-21, -4.83, -10.9% | 22, +0.09 | 8, -1.75 | 6, -2.46 | 0.081 / 0.92 | -22.8 / +0.5 | -24 to +2 | -2.12 | REVIEW |
| sharp A nfl, all labels | 55, 20-35, -3.99 (-3.00), -23.0% | 24, -0.57 | 12, -1.56 | 6, -1.11 | 0.14 / 0.86 | -45.1 / 0.0 | | +0.99 | none |
| sharp A nfl, "top-200 also top-50" | 33, 7-26, -4.25 (-3.62), -47.2% | 16, -0.66 | 6, -1.19 | (in the 6 above) | 0.053 / 0.95 | -90.6 / -9.0 | | +0.67 | REVIEW |
| nhl_p3_under_curve | 56, 14-28-14, -4.34, -35.4% | 24, -1.04 | 13, -0.09 | 5, -1.85 | 0.008 / 0.99 | -42.1 / -29.5 | | n/a | RETIRE |
| sharp A nhl, all labels | 58, 23-35, -4.80 (-3.90), -27.5% | 36, -1.11 | 20, +0.01 | 3, -0.81 | 0.042 / 0.96 | -51.1 / -4.1 | | +0.40 | RETIRE |
| sharp A nhl, "top-200 also top-50" | 56, 22-34, -4.85 (-3.98), -28.6% | 34, -1.16 | 18, -0.04 | (in the 3 above) | 0.035 / 0.97 | -49.4 / -7.9 | | +0.41 | RETIRE |
| sharp watch nba | 66, 26-40, -6.54 (-5.40), -26.2% | 34, -2.20 | 21, -1.53 | 4, -0.24 | 0.030 / 0.97 | -34.7 / -15.6 | | -0.02 | RETIRE |

Rules with fewer than 10 graded on both views are too small to judge and stay as they are. Each is listed with its live record and net units:

- nhl_skid_fade_road: 8-1, +2.40. It went to paper on 11/24 and these are its pre-demotion bets.
- mma_steam_fav: 5-0, +1.25.
- sharp B soccer: 3-0, +1.19.
- nba_badteams_under: 4-1, +0.73.
- nba_bigfav_over: 4-5, -0.34.
- nhl_pl_dog_bigml: 1-2, -0.44.
- awfuldog: 0-3, -0.80.
- Plus 1 to 5 bets each on several others.

### Backtest and holdout checks

Sources: `docs/validation/PUSHBACK.md` and `docs/deriv_curve_2026-11-06.md`.

| Rule | Bet Labs all-time | To 2020 | 2021 on | Our rebuild | Our holdout | Live 90% range contains the backtest ROI? |
|---|---|---|---|---|---|---|
| wind1014 | +13.1% (917) | +10.1% | +21.8% | +14.7% (211) | +57.0% (22) | yes; live sits above it |
| nba_under_good_home_over | +9.8% (1,337) | +10.6% | +7.1% | +5.4% (246) | -38.6% (16) | yes |
| cbb_under_good_over_drop | +5.4% (1,467) | +7.3% (pre-2021) | +2.1% | | | yes |
| wind1014_1h | +9.2% | +11.9% | +6.6% | -8.9% (82), did not reproduce | +8.4% (25) | yes |
| cfb_wind14 | +12.2% | +12.6% | +10.9% | +0.1% (186), partly reproduced | | yes |
| nhl_early_home_fav_qual | +3.7% (1,948) | +3.0% | +6.0% | +10.1% (328) | +17.9% (65) | yes (-42 to +11), so the retire condition would fail even on the line |
| cfb_homefav_7510_under | +4.0% (1,146), mined | +2.0% | +9.5% | +10.8% (212) | +35.8% (37) | yes (-69 to +21) |
| vrest8_1h | +6.8% (823) | +4.5% | +14.5% | -1.7% (79), did not reproduce | +37.4% (24) | yes (-69 to +28) |
| nba_ats_hot_home | -1.5%, mined | -4.0% | +6.1% | +11.1% (432) | -1.8% (12) | yes |
| cfb_q1_under_curve | none (curve study): gap 5+ unders 242-176, +8.8%; 2023 +14.6, 2024 +9.3, 2025 +3.0 | | | | | yes (-38 to +6) |
| xch_homedog_fade, the curve rules, props gap rules, tennis_serve_dog, nhl_p3_under_curve | no backtest found in the docs | | | | | n/a |

### Recommendation per live rule

| Rule | Call | Why (one line) |
|---|---|---|
| sharp A soccer ("top-200 also top-50") | KEEP LIVE | +4.47u net on 75 flags, both halves positive, p_good 0.043. n is under 100, so it is not on the promote-style line yet. |
| xch_homedog_fade (nhl) | KEEP LIVE | +3.38u on 54, both halves positive. |
| tennis_fs_fav | KEEP LIVE | +2.89u on 53 flags, +1.71u on 44 live bets. It is already live. First read is at 300. |
| wind1014, wind1014_1h, cfb_wind14 | KEEP LIVE | All positive. wind1014 is the strongest live result on the board (p_good 0.015). |
| nba_under_good_home_over, cbb_under_good_over_drop | KEEP LIVE | Positive, backed by a long Bet Labs history. |
| nba_threes_under_gap, nhl_prop_under_gap, nhl_p1_spread_curve | KEEP LIVE | Positive, no line. |
| sharp B nba | KEEP LIVE | +1.93u net on 65 flags. |
| tennis_serve_dog | KEEP LIVE (watch) | -0.98u on 133 flags, p_bad 0.39, no line. The second half is -14.3% and the last 14 days are -2.49u, so this is the strongest form-based demote candidate, but it does not reach any bar. |
| cfb_q1_under_curve | KEEP LIVE (watch) | -2.47u on 55 with both halves negative, but p_bad 0.12, so it is above the 5% retire line and the 10% review line. The CFB regular season is ending, so it has few games left. |
| nhl_early_home_fav_qual | KEEP LIVE | -1.46u on 26, p_bad 0.19. The live 90% range still contains the +3.7% backtest. |
| cfb_homefav_7510_under, vrest8_1h | KEEP LIVE | 12 to 13 flags and p_bad 0.17 to 0.24: too few to call. vrest8_1h did not reproduce in our rebuild, which is worth knowing but is not a bar. |
| xch_homedog_fade (nba), (cfb) | KEEP LIVE, report by sport | -0.82u and -1.52u on 42 each, no line. Splitting by sport after the fact picks the winner in hindsight, so I would report the split weekly but not change the NBA or CFB legs until one of them reaches a line. |
| nba_ats_hot_home, cfb_day_over, cfb_tt_under_curve, sharp A cfb | KEEP LIVE | No line. |
| nhl_loss_streak_over | KEEP, flagged REVIEW | p 0.067 on 17, but the second half is flat (+1.0%) and there are only 2 live bets. |
| tennis_hot_fav | Already paper in practice (no bet since 11/16), stays paper | REVIEW line (p 0.081), second half flat. |
| cfb_road_dog_low_total | DEMOTE TO PAPER | REVIEW line (p 0.047 on 36) and both halves negative; live 1-6. Uses my demote bar, not a registered one. |
| sharp A nfl, "top-200 also top-50" | DEMOTE TO PAPER | REVIEW line (p 0.053 on 33, 7-26), both halves negative. Uses my demote bar. The other NFL labels are 13-9 and stay. |
| sharp A nhl (both views) | DEMOTE TO PAPER | On the pre-registered RETIRE line (58 flags, p 0.042, both halves negative). This is a sharp grade slice, so I propose dropping the slice to paper rather than killing the signal. Only 3 were live bets. |
| nhl_p3_under_curve | KILL | RETIRE line: 56 graded, p 0.008, so it passes the 25+ at ≤1% test outright. It has no Bet Labs backtest, so the extra condition does not apply. Live 0-5. |
| sharp watch nba | KILL (stop showing as a watch flag) | RETIRE line: 66 flags, -6.54u, p 0.030, both halves negative. |

Kirk's "tier too high?" question: **yes for NHL**, where the slice is on the retire line. **Probably for NFL**, which sits on the review line about 0.3 points above 5%.

## 2. Paper rules with 20+ graded

| Rule | n, rec | Units net (gross) | ROI | 14d | 7d | CLV | Halves | p_bad / p_good | Line | Call |
|---|---|---|---|---|---|---|---|---|---|---|
| watch: Kalshi move | 2086, 1152-934 | +13.24 | +1.6% | 997, +15.90 | 472, +8.03 | -0.03 | -0.4 / +3.8 | 0.81 / 0.19 | none | KEEP ON PAPER (fails promote: p_good 0.19, first half negative) |
| kalshi_nhl_flow | 486, 264-222 | +3.19 | +1.8% | 246, -3.38 | 135, -4.16 | -1.66 | +6.2 / -3.5 | 0.67 / 0.33 | none | KEEP ON PAPER (the second half has turned negative) |
| watch: sharp move | 725, 379-338-8 | +2.15 | +0.9% | 396, +3.62 | 213, +3.74 | +0.91 | +0.6 / +1.4 | 0.61 / 0.39 | none | KEEP ON PAPER |
| sharp C cbb | 43 | +1.17 | +9.0% | 38, +1.05 | 35, +0.85 | +0.73 | +30.4 / -12.8 | 0.75 / 0.25 | none | KEEP ON PAPER |
| tennis_serve_dog (paper era) | 72, 36-36 | +0.96 | +5.3% | 0 | 0 | -1.70 | +9.2 / +1.3 | 0.66 / 0.34 | none | (already counted in the live rule above) |
| sharp A nba | 59 | +0.82 (+1.79) | +4.2% | 39, -0.13 | 23, -0.32 | +0.09 | +21.8 / -13.4 | 0.77 / 0.23 | none | KEEP ON PAPER |
| sharp B nba | 33 | +0.77 (+1.31) | +7.5% | 13, +1.01 | 0 | -0.45 | -1.4 / +17.3 | 0.76 / 0.24 | none | KEEP ON PAPER |
| tennis_serve_fav | 77, 59-18 | +0.59 | +0.9% | 33, +3.94 | 16, +0.69 | -0.77 | -12.2 / +13.6 | 0.55 / 0.45 | none | KEEP ON PAPER (a 77% hit rate at heavy prices is about break-even) |
| cfb_tt_under_curve (paper rows) | 33 | +0.37 | +3.8% | 14, +0.84 | 8, -0.19 | -0.85 | -2.5 / +9.6 | 0.58 / 0.42 | none | (part of the live rule) |
| sharp A nfl | 29 | +0.25 (+0.76) | +2.8% | 24, -0.57 | 12, -1.56 | +0.51 | +39.0 / -28.4 | 0.66 / 0.34 | none | see section 1 |
| xch_homedog_fade (nba) paper | 21 | -0.19 | -1.3% | 0 | 0 | -0.50 | | 0.44 / 0.56 | none | (part of the live rule) |
| cfb_road_dog_low_total paper | 23 | -0.48 | -7.9% | 0 | 0 | -4.44 | | 0.29 / 0.71 | none | see section 1 |
| nfl_prop_under_gap | 27, 8-19 | -0.80 | -11.9% | 17, +0.24 | 8, +0.40 | n/a | -36.9 / +11.4 | 0.36 / 0.64 | none | KEEP ON PAPER |
| wncaab_move_follow | 46 | -1.13 | -8.9% | 16, +0.33 | 0 | n/a | -9.1 / -8.7 | 0.27 / 0.73 | none | KEEP ON PAPER |
| cfb_day_over paper | 36 | -1.51 | -15.4% | 18, +1.37 | 10, +0.41 | -2.73 | -58.1 / +28.4 | 0.14 / 0.86 | none | KEEP ON PAPER |
| nhl_p3_under_curve paper | 48 | -2.02 | -21.7% | 21, -0.52 | 13, -0.09 | n/a | -23.2 / -20.4 | 0.11 / 0.89 | (all flags: RETIRE) | KILL, see section 1 |
| sharp A cfb paper | 79 | -2.16 (-1.00) | -9.8% | 46, +1.25 | 32, -0.57 | +0.76 | -26.5 / +7.5 | 0.34 / 0.66 | none | KEEP |
| tennis_hot_fav paper | 51 | -2.37 | -5.9% | 22, +0.09 | 8, -1.75 | -2.18 | -8.8 / -3.1 | 0.23 / 0.77 | none | KEEP ON PAPER |
| tennis_hot_dog | 49, 16-33 | -2.57 | -20.9% | 17, -0.29 | 6, +1.15 | -0.69 | -44.1 / +1.3 | 0.13 / 0.87 | none | KEEP ON PAPER |
| sharp A nhl paper | 51 | -2.79 (-2.00) | -18.0% | 36, -1.11 | 20, +0.01 | +0.44 | -34.3 / -2.5 | 0.16 / 0.84 | (all flags: RETIRE) | see section 1 |
| stale_book | 119, 48-71 | -3.77 (-3.69) | -12.4% | 119, -3.77 | 118, -4.03 | -0.10 | -15.4 / -9.5 | 0.12 / 0.88 | none on the generic lines | KILL if these are the verifiable rows: Sean's 11/24 rule for stale_book was to kill it if the first 100 checkable rows are not positive in both halves. These 119 are negative in both halves. I did not re-check which rows count as verifiable. 118 of the 119 are from the last 7 days. |
| sharp watch nba paper | 45 | -4.10 (-3.31) | -24.5% | 34, -2.20 | 21, -1.53 | -0.52 | -22.7 / -26.5 | 0.083 / 0.92 | REVIEW (all flags: RETIRE) | KILL, see section 1 |
| nba_momentum | 58, 18-40 | -6.18 | -32.3% | 0 | 0 | -1.18 | -35.5 / -30.0 | 0.004 / 0.996 | RETIRE | KILL, Sean's call |
| watch: bet back | 1155, 576-579 | -13.60 | -3.3% | 581, -8.12 | 273, -4.31 | -0.02 | -2.4 / -4.2 | 0.11 / 0.89 | none | KEEP ON PAPER (close to the review line) |
| watch: big money | 908, 431-477 | -17.37 | -6.4% | 469, -4.36 | 228, -5.68 | +0.59 | -10.1 / -2.9 | 0.024 / 0.98 | RETIRE (past 300 settled) | KILL as a watch flag |

stale_book by sport (paper, gross): CBB 69, -1.76; CFB 9, -1.23; NFL 5, -0.76; NHL 13, -0.17; NBA 23, +0.23.

nba_momentum: Sean asked for 1 to 2 months of tracking before retiring it (METHODOLOGY.md). The rule has had no flags in the last 14 days.

**No paper rule clears the PROMOTE line.** The only paper rules with 100+ graded are four. None of them reaches p_good ≤ 0.10 with both halves positive:

- Kalshi move
- kalshi_nhl_flow
- sharp move
- stale_book

## 3. Kirk's first pass: confirmed or corrected

All of Kirk's numbers match the all-flags view at flat 0.25u gross: every flag with dropped rows left out, and no fees. Corrections:

- **Soccer sharp A ("top-200 also top-50")**: confirmed at 75 flags, +5.74u gross, +23.8% gross ROI on risk. After the Polymarket fee as read above, it is **+4.47u net, +18.5%**. Of those flags, only **52 were live bets: +2.31u gross, +1.43u net**. The rest were held, paper or pass rows, which won +3.43u gross that was never staked. The "z about 2.0" agrees with p_good 0.043.
- **tennis_fs_fav is already live** (44 live bets, +1.71u), so it is not a promote candidate.
- **cbb_under_good_over_drop**: 14 flags, but only 6 live bets (+0.97u).
- **wind1014**: 16 flags, +2.01u; 15 live bets, +2.26u.
- **tennis_serve_dog**: CLV -1.61 on all flags (-1.50 on live bets); Kirk's -2.1 was likely a different window. The rest is confirmed: 14d 57 flags, -2.49u.
- **kalshi_nhl_flow**: CLV -1.66, not -2.0. The rest is confirmed.
- **stale_book is mostly CBB, not CFB or NFL**: 69 of 119 paper rows are CBB. CFB and NFL are 14 together, -1.99u.
- **Sharp NFL / NHL "top-200 also top-50"**: confirmed at -3.62u and -3.98u gross. Net is -4.25u and -4.85u.
- **nhl_p3_under_curve**: confirmed at -4.34u on 56 graded. p_bad 0.008 is the pre-registered retire line, a stronger reading than z -2.1 alone.
- **Not in Kirk's list but on a line**:
  - sharp watch nba: RETIRE.
  - watch "big money": RETIRE.
  - cfb_road_dog_low_total: REVIEW, both halves negative.
  - nhl_loss_streak_over: REVIEW.
  - tennis_hot_fav: REVIEW.

## 4. Batched decisions for Sean

1. Approve or reject the non-registered DEMOTE bar (REVIEW line plus both halves negative).
2. If it is approved, demote to paper:
   - cfb_road_dog_low_total;
   - sharp A NFL, the "top-200 also top-50" label.
3. Sharp A NHL is on the registered RETIRE line. Should the slice drop to paper?
4. Kill nhl_p3_under_curve (RETIRE line).
5. Kill nba_momentum (RETIRE line), which overrides the 1-2 month tracking note.
6. stale_book: 119 paper rows, both halves negative. This meets Sean's own 11/24 kill condition if these rows count as verifiable; confirm and kill.
7. Kill the watch flags "sharp watch nba" and "big money" (both on the RETIRE line).
8. (answered 12/2: 0.11 x p(1-p) per contract) The Polymarket fee: is it 0.11 x p(1-p) per contract, or 0.11% of notional? It moves soccer sharp A by about 1.3u.
9. Nothing to promote.
10. tennis_serve_dog and cfb_q1_under_curve stay live under the registered bars. Their form is poor, so flag them for the next re-rank.

## 5. Addendum (12/2, after Sean's decisions): tennis by level

Kirk confirmed the Polymarket fee is 0.11 x p(1-p) per contract (tools/betting/fees.py, the 11/30 test fill), as used above, so the net
column stands: soccer sharp A "top-200 also top-50" is +4.47u net on 75 flags.

Sean paused tennis because the serve-dog rows were Challenger matches. The bet log has no level field, so each serve-profile row was matched to
its event in 69 snapshots of `data/tennis/events.json` since 10/30 (all 232 serve events found) and classed by tournament name. Same flat
0.25u, fee-inclusive method, every flag minus dropped, bet_log built 15:30Z.

| Rule | Level | n | Record | Units | ROI | Live bets | p_bad / p_good |
|---|---|---|---|---|---|---|---|
| tennis_serve_dog | tour (named ATP/WTA event, ATP/WTA Finals, BJK Cup) | 11 | 9-2 | +2.18 | +78.4% | 1 | 0.99 / 0.007 |
| tennis_serve_dog | Challenger / WTA 125 / ITF (named) | 28 | 14-14 | +0.38 | +5.3% | 10 | 0.60 / 0.40 |
| tennis_serve_dog | no tournament: Pinnacle-only, not on the ESPN tour schedule | 94 | 38-56 | -3.53 | -14.8% | 50 | 0.089 / 0.91 |
| tennis_serve_fav | tour | 16 | 13-3 | +1.03 | +7.6% | 0 | 0.65 / 0.35 |
| tennis_serve_fav | Challenger / WTA 125 / ITF | 9 | 5-4 | -1.79 | -23.6% | 0 | |
| tennis_serve_fav | no tournament | 52 | 41-11 | +1.35 | +3.1% | 0 | 0.65 / 0.35 |

- **Sean's read holds: 60 of the 61 live serve-dog bets were not tour level.** The rule's backtest is slams 2015-23 (+7.4% vs the close),
  so the live sample never tested it.
- The "no tournament" rows are inferred, not confirmed, to be below tour level: ESPN lists ATP/WTA tour main draws, these events came only
  from Pinnacle, and the names seen (Cadenasso, Clarke, Overbeck, Samrej) are Challenger regulars. WTA 125 names (Angers, Lima, Bogota,
  Quito, Buenos Aires) are classed from the tournament name.
- **Cause (a bug, not a rule call):** `sharp/tennis_watch.py ta_group()` labels any event with no tournament name as `atp_tour`, so
  Challenger matches priced only at Pinnacle passed the serve rule's level gate as tour matches. 113 of the 153 logged serve dogs carry
  `level='atp_tour'`. Fix for when Sean resumes: an event with no tournament name gets level unknown and stays paper. Not changed here.
- The tour-level slice (11, 9-2) is far too small to judge; it is the slice to collect on paper.
