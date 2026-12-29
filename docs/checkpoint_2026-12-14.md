# Weekly checkpoint, 2026-12-14 (Monday)

Rules applied: docs/checkpoint_rules_2026-11-02.md, including the 11/2 amendment (watch signals that are not bet are not retired before
300+ settled; Sean decides), the 11/24 amendment (profit only: CLV never decides) and the 12/2 amendment (no KILL: the retire line reads as
DEMOTE TO PAPER; decisions on the full sample, fee-inclusive, flat 0.25u; no rule or status change without Sean). Unchanged during this read.
Graded through Sunday 12/13 (games starting before 2026-12-14 05:00 UTC). Records are cumulative from the start of each log; "Week" = games
12/7 to 12/13.

Method. Same as 12/7. "Chance at break-even" = the share of 20,000 simulations (4,000 for the sharp flags) in which every bet wins at its
price-implied probability (1 / decimal price; Kalshi at the ask, plus the taker fee where stated) and the simulated units come out at or below
(this bad) or at or above (this good) the actual units. Halves = ROI on the first and second half of the graded bets in start order. Each
script was first cut at 2026-12-07 05:00 UTC and reproduces the 12/7 tables (systems, steam_rev recorded and corrected, snapshot signal
records, sharp flags, Pinnacle-close CLV and the system/sharp join exactly, simulated chances within sampling noise; the move tape within
11 late-settled rows). Units and ROI "as logged" use each fill's own stake; the deciding columns re-stake every graded bet at 0.25u.

## Systems (paper fills, data/state/fills.jsonl)

Units = stake x (decimal - 1) on wins, -stake on losses. ROI z = mean return per unit staked / its standard error (the same on both bases).
CLV = 100 x (fair_at_close - implied), fills with a recorded close and not late; information only. Voided fills excluded. Open = logged, not
yet graded. Tier now = sharp/systems.py EVIDENCE today (no tier changed since 12/7).

| Rule | Tier now | Record | Units as logged | ROI as logged | Flat 0.25u ROI (z) | Flat halves ROI | Flat chance at break-even: this bad / this good | CLV (info only) | Week W-L, units | Open | Rule outcome |
|---|---|---|---|---|---|---|---|---|---|---|---|
| xch_homedog_fade | C | 133-52 | +1.72 | +2.6% | +1.5% (z +0.32) | +7.1% / -4.1% | 62.0% / 38.0% | -0.48 on 185 | 14-4, +0.52 | 0 | keep. 185 graded, a 62% chance this bad; second half still negative but far from the demote line |
| nba_momentum | paper | 41-59 | -10.76 | -27.2% | -19.4% (z -1.90) | -44.9% / +6.0% | 2.6% / 97.4% | -1.48 on 100 | 16-15, -0.21 | 0 | **review** (new). No longer meets the demote numbers (second half now +6.0%); meets the review line (2.6%). Already paper. 100 graded but negative, so no promote |
| cfb_day_over | paper | 17-21 | -2.88 | -18.0% | -13.0% (z -0.81) | -49.3% / +23.4% | 23.1% / 76.9% | -3.25 on 38 | 0-0, +0.00 | 0 | keep |
| cfb_road_dog_low_total | B | 14-22 | -2.31 | -14.5% | -24.0% (z -1.49) | -1.6% / -46.3% | 8.3% / 91.7% | -3.58 on 31 | 0-0, +0.00 | 0 | review (12/7 flag stands, no new fires). Demote needs 25+ at 1% or 50+ at 5% |
| nba_ats_hot_home | paper | 16-15 | +0.39 | +3.4% | -1.7% (z -0.09) | +13.7% / -16.0% | 43.2% / 56.8% | -1.98 on 30 | 0-0, +0.00 | 1 | keep |
| nhl_loss_streak_over | paper | 14-16 | -2.46 | -23.4% | -12.1% (z -0.69) | -24.5% / +0.3% | 23.9% / 76.1% | -5.55 on 30 | 5-4, +0.08 | 0 | keep (24%) |
| nhl_early_home_fav_qual | B | 13-13 | -2.12 | -17.0% | -17.3% (z -1.03) | -5.1% / -29.4% | 14.4% / 85.6% | -1.24 on 26 | 0-0, +0.00 | 0 | keep (14%) |
| nba_roadtrip_over | paper | 12-14 | -0.97 | -12.6% | -10.6% (z -0.55) | +3.0% / -24.3% | 29.9% / 70.1% | -5.29 on 25 | 2-3, -0.30 | 0 | keep |
| cfb_wind14 | A | 16-9 | +9.12 | +50.0% | +27.1% (z +1.39) | +66.5% / -9.1% | 93.1% / 6.9% | -0.69 on 25 | 0-0, +0.00 | 0 | keep. Promote reads at 100 |
| wind1014 | A | 17-7 | +5.00 | +33.4% | +38.5% (z +2.07) | +30.0% / +47.0% | 96.4% / 3.6% | +1.20 on 22 | 1-2, -0.27 | 1 | keep (3.6% this good, 24 graded) |
| nfl_fade_fav_bye | paper | 12-6 | +0.45 | +7.8% | +16.3% (z +0.74) | +16.9% / +15.7% | 77.8% / 22.2% | -11.42 on 17 | 5-1, +0.32 | 3 | keep |
| wind1014_1h | B | 13-4 | +3.22 | +49.6% | +48.3% (z +2.35) | +46.2% / +50.2% | 97.8% / 2.2% | -0.52 on 17 | 0-1, -0.25 | 0 | keep (2.2% this good, 17 graded) |
| vrest8_1h | B | 8-9 | -0.62 | -9.5% | -8.3% (z -0.34) | -25.8% / +7.2% | 42.0% / 58.0% | -1.46 on 17 | 3-1, +0.44 | 1 | keep |
| nhl_skid_fade_road | paper | 11-6 | +3.20 | +51.2% | +31.7% (z +1.17) | +92.5% / -22.4% | 90.1% / 9.9% | -2.60 on 17 | 1-2, -0.23 | 0 | keep (paper, WATCH re-read at 25 graded paper bets since 11/24: 8 so far, 3-5, per bet_log.json) |
| nba_under_good_home_over | A | 12-5 | +2.51 | +32.3% | +38.3% (z +1.72) | +45.8% / +31.7% | 93.3% / 6.8% | +0.83 on 15 | 0-0, +0.00 | 0 | keep |
| cbb_under_good_over_drop | B | 12-5 | +1.46 | +25.4% | +36.8% (z +1.66) | +18.7% / +52.8% | 92.8% / 7.2% | -0.31 on 16 | 0-0, +0.00 | 0 | keep |
| cfb_homefav_7510_under | C | 5-10 | -1.88 | -30.1% | -35.5% (z -1.45) | +11.5% / -76.5% | 6.5% / 93.5% | -1.43 on 15 | 0-0, +0.00 | 0 | review (12/7 flag stands, no new fires) |
| nhl_bounce_home_ml | paper | 8-6 | -0.83 | -16.6% | -4.9% (z -0.21) | -26.2% / +16.5% | 41.3% / 58.8% | -2.75 on 14 | 2-2, -0.20 | 0 | keep (paper, WATCH re-read at 25: 8 so far, 6-2, per bet_log.json) |
| nba_bigfav_over | paper | 7-7 | +0.10 | +1.8% | -2.5% (z -0.09) | +11.3% / -16.2% | 46.0% / 54.1% | -0.86 on 14 | 0-0, +0.00 | 0 | keep |
| nhl_pl_dog_bigml | A | 6-7 | -0.73 | -14.5% | -12.4% (z -0.45) | -38.2% / +9.8% | 33.6% / 66.5% | -2.89 on 13 | 1-0, +0.18 | 0 | keep |
| bounce15_1h | B | 4-8 | -2.21 | -44.2% | -37.5% (z -1.41) | -68.8% / -6.2% | 6.2% / 93.8% | -0.70 on 11 | 1-0, +0.24 | 3 | keep (12 graded; 6.2% this bad, review reads from 15) |
| nba_badteams_under | paper | 8-2 | +1.65 | +47.2% | +51.5% (z +2.03) | +9.2% / +93.8% | 94.0% / 6.2% | +0.65 on 10 | 1-0, +0.23 | 1 | keep |
| cfb_road_streak_dog | B | 5-4 | -0.01 | -0.3% | +5.1% (z +0.15) | -52.1% / +50.9% | 64.1% / 36.1% | -5.46 on 6 | 0-0, +0.00 | 0 | keep |
| nfl_road_dog_7510 | paper | 3-6 | -1.32 | -40.6% | -35.8% (z -1.11) | -51.5% / -23.2% | 17.2% / 83.2% | -5.18 on 9 | 1-1, -0.03 | 1 | keep |
| nhl_pl_fav_strong_opp | A | 3-5 | -0.07 | -1.7% | +5.4% (z +0.10) | -13.8% / +24.6% | 55.6% / 45.6% | -1.60 on 8 | 0-0, +0.00 | 1 | keep |
| nba_1h_under_hot_over | B | 5-1 | +1.53 | +55.6% | +58.5% (z +1.84) | +27.3% / +89.7% | 97.8% / 4.2% | +0.35 on 6 | 0-0, +0.00 | 0 | keep |
| nfl_home_dog_7510 | C | 1-4 | -1.83 | -81.4% | -66.5% (z -1.99) | -100.0% / -44.2% | 4.7% / 98.0% | -10.36 on 5 | 1-0, +0.17 | 1 | keep (5 graded) |
| awfuldog | A | 0-4 | -2.00 | -100.0% | -100.0% (z +0.00) | -100.0% / -100.0% | 5.9% / 100.0% | -1.29 on 3 | 0-0, +0.00 | 0 | keep (4 graded) |
| nba_under_good_home_over_small | A | 1-2 | -0.52 | -51.9% | -35.8% (z -0.56) | -100.0% / -3.7% | 24.6% / 88.0% | -2.45 on 3 | 0-0, +0.00 | 0 | keep |
| cbb_bigloss_vs_top5 | B | 0-2 | -0.50 | -100.0% | -100.0% (z +0.00) | -100.0% / -100.0% | 44.2% / 100.0% | -4.11 on 1 | 0-2, -0.50 | 0 | keep (first 2 graded, this week) |
| nhl_pl_fav_gap | A | 0-1 | -0.50 | -100.0% | -100.0% (z +0.00) | n/a / -100.0% | 66.7% / 100.0% | -1.64 on 1 | 0-0, +0.00 | 0 | keep |
| **All** | | 417-332 | -4.16 | -1.4% | -2.0% (z -0.61) | -6.6% / +2.5% | 26.9% / 73.1% | -1.90 on 730 | 54-38, +0.21 | 13 | |

Demote to paper (50+ graded at 5% or less with both halves negative, or 25+ at 1% or less): **none.** nba_momentum, the only rule that met it
on 12/7, no longer does (100 graded, 2.6%, but the second half is +6.0%); it stays paper. No live rule is near it: the closest at 25+ are
cfb_road_dog_low_total (8.3%) and nhl_early_home_fav_qual (14.4%), far from 1%.
Review (15+ graded at 10% or less this bad, flat 0.25u): **nba_momentum** (new, 2.6%), plus the two 12/7 flags, which still meet it with no new
fires: cfb_road_dog_low_total (8.3%) and cfb_homefav_7510_under (6.5%). Nothing cleared.
Promote, paper to live (100+ graded at 10% or less this good, both halves positive): nba_momentum is the first paper rule at 100 graded; it is
at -19.4%, so no.

## steam_rev (paper, data/kalshi/steam_rev_paper.jsonl, graded on Kalshi settlement)

1u to risk at the logged ask. CLV = 100 x (Kalshi close mid on the bet side - entry price), from data/state/closes.jsonl.gz (information only).
Recorded = flow_live's grading (matches data/state/flow_live.json steam.record: n 1372, won 691, units -10.0; -10.02 here before per-bet
rounding). Corrected = graded on the side's own outcome in closes.jsonl (the spread grading fault found 11/23 is still in sharp/flow_live.py;
159 graded bets now disagree, up from 132). 30 logged bets are open (start after Sunday or not yet settled).

| Slice | Record | Units | ROI | Halves ROI | Chance at break-even: this bad | CLV vs Kalshi close (z) | Rule outcome |
|---|---|---|---|---|---|---|---|
| **All, recorded** | 691-681 | -10.02 | -0.7% | -3.5% / +2.0% | 40.1% | -0.67 on 1,366 (z -5.06) | keep. 40% chance this bad (line 5%) |
| All, corrected | 690-682 | -20.96 | -1.5% | -2.2% / -0.9% | 30.0% | same | keep. Both halves negative on this grading, but 30% is far from 5% |
| Moneyline (recorded / corrected) | 233-222 / 230-225 | +8.20 / -0.62 | +1.8% / -0.1% | -5.8% / +9.4% (recorded) | 63.0% / 50.2% | -1.05 on 450 (z -3.71) | |
| Spread (recorded / corrected) | 223-225 / 224-224 | -4.20 / -8.24 | -0.9% / -1.8% | -1.9% / -1.8% (corrected) | 42.8% / 34.4% | -0.15 on 448 (z -0.69) | |
| Total (recorded / corrected) | 235-234 / 236-233 | -14.03 / -12.10 | -3.0% / -2.6% | +3.1% / -9.1% (recorded) | 26.2% / 29.0% | -0.79 on 468 (z -4.71) | |
| Steam 5+ pts (recorded / corrected) | 118-90 / 112-96 | +13.18 / +2.63 | +6.3% / +1.3% | -1.1% / +13.8% (recorded) | 81.9% / 57.5% | -0.47 on 207 (z -1.13) | |
| Week 12/7 to 12/13 (recorded / corrected) | 103-100 / 102-101 | -3.67 / -6.22 | -1.8% / -3.1% | | 40.6% / 33.9% | -0.74 on 201 (z -2.35) | one week, not a reason on its own |

## Tennis first-set favourites (tier C, data/tennis/fs_graded.json, matches tennis_watch.json record)

| Rule | Graded | Record | Units (1u) | ROI (z) | CLV | Rule outcome |
|---|---|---|---|---|---|---|
| tennis_fs_fav | 63 | 46-17 | +9.88 | +15.7% (z 1.70) | +0.83 on 5 | keep (first read at 300; early retire only at 100+). 7 new matches this week, 7-0, +4.05 |

## Watch signals (not bet)

### Snapshot signals (python3 sharp/signal_grade.py, data/research/signal_log.jsonl; CLV = Pinnacle no-vig from first seen to the start)

signal_grade.py run today: 5,106 snapshots, 5,059 with a final score (5,103 start before the cut). Rolled up by signal below, W-L-P at the
snapshot line against final scores; CLV only where recorded. ROI only on moneylines where the snapshot logged a Kalshi ask. Promote line
(watch to sized paper): 150+ graded, a 10% or smaller chance of a result this good at break-even after fees, both halves positive.

| Signal | W-L-P | CLV (z), info only | Priced moneylines at the ask | Week W-L, CLV | Rule outcome |
|---|---|---|---|---|---|
| Kalshi 4+ movers (kmove) | 1484-1224 | +0.58 on 529 (z 6.06) | 774 at -1.1% (halves -0.8% / -1.5%); after the taker fee -4.2% (-3.7% / -4.6%), an 85.8% chance this good at break-even | 147-134, +0.49 on 59 | keep, watch. Not near the promote line (ROI negative both halves after the fee) |
| Steam bet-back (back) | 773-766 | +0.19 on 314 (z 1.65) | 552 at -5.4% (-7.2% / -3.7%); after the fee -8.4%, 95.6% | 105-107, +0.27 on 45 | keep |
| Big vs small money (big) | 564-602 | +0.20 on 619 (z 3.34) | none logged | 56-50, +0.17 on 61 | keep |
| Sharp move snapshot (move) | 586-512-17 | -0.07 on 892 (z -1.19) | none logged | 84-79, -0.31 on 134 | keep |
| All snapshot signals | 3407-3104-17 | +0.18 on 2,354 (z 4.68) | 1,326 at -2.9% (after the fee -5.9%) | 392-370, +0.03 on 299 | |

### Move tape (data/state/moves.jsonl.gz, settled rows with clv_pts)

Notable = origin Pinnacle, or Kalshi big_n > 0 with big_net > 0. The tape logs no price taken, so there is no ROI to test (W-L only).

| Slice | Settled | W-L | CLV (z), info only | Week: settled, W-L, CLV | Rule outcome |
|---|---|---|---|---|---|
| **Notable moves** | 2,901 | 1459-1442 | -0.46 (z -10.21) | 376, 189-187, -0.44 | not bet; past 300 settled, so the call is Sean's (flagged since 11/9). No profit test possible without a price |
| Notable, Pinnacle origin | 2,354 | 1192-1162 | -0.36 (z -7.65) | 319, 163-156, -0.41 | |
| Notable, Kalshi big money | 547 | 267-280 | -0.88 (z -7.17) | 57, 26-31, -0.57 | |
| All settled moves | 8,754 | 4507-4247 | -0.68 (z -16.80) | 1,202, 603-599, -0.73 | |
| Exchange-led, Pinnacle followed | 948 | 497-451 | +0.34 (z 3.27) | 104, 54-50, -0.08 | not a defined signal |
| Exchange-led, Pinnacle did not follow | 5,452 | 2818-2634 | -0.99 (z -17.03) | 779, 386-393, -0.94 | |

## Polymarket sharp accounts (784 graded flags)

data/state/sharp_paper.jsonl. 1u = 1 unit to risk at the Polymarket price; sized = the units the board tracked (soccer grade A / B live from
11/21, NBA grade B live at 0.25u from 11/24 19:00Z; the rest paper since 11/10). Live slices are cut on game start, as 12/7. CLV vs
Polymarket's close as logged (information only). 28 flags open.

| Slice | Record | Units 1u (sized) | ROI 1u | Halves ROI | Chance at break-even: this bad / this good | CLV vs Polymarket close (z) |
|---|---|---|---|---|---|---|
| **All** | 381-403 | -26.94 (-15.30) | -3.4% | -7.7% / +0.8% | 19.5% / 80.5% | -0.08 on 574 (z -0.40) |
| Grade A | 238-280 | -43.08 (-15.91) | -8.3% | -9.4% / -7.3% | 3.3% / 96.7% | +0.09 on 396 (z +0.37) |
| Grade B | 103-71 | +27.95 (+2.71) | +16.1% | +10.3% / +21.9% | 97.3% / 2.7% | -0.68 on 125 (z -1.36) |
| Watch | 40-52 | -11.81 (-2.09) | -12.8% | -28.9% / +3.2% | 12.8% / 87.2% | +0.06 on 53 (z +0.11) |
| Moneyline | 179-190 | -8.93 | -2.4% | -0.3% / -4.6% | 35.5% / 64.5% | +0.24 on 223 |
| Spread | 108-103 | -1.50 | -0.7% | -15.3% / +13.8% | 46.7% / 53.3% | -0.18 on 185 |
| Total | 94-110 | -16.52 | -8.1% | -9.4% / -6.8% | 10.8% / 89.2% | -0.40 on 166 |
| NBA | 134-143 | -13.31 | -4.8% | -8.5% / -1.1% | 23.6% / 76.4% | -0.34 on 157 |
| CFB | 63-60 | +4.40 | +3.6% | +0.4% / +6.7% | 64.6% / 35.4% | -0.06 on 102 |
| NFL | 48-49 | -3.64 | -3.8% | -28.7% / +20.7% | 38.3% / 61.7% | +1.11 on 74 (z 1.41) |
| NHL | 33-58 | -25.66 | -28.2% | -41.1% / -15.5% | 0.5% / 99.5% | -0.02 on 87 |
| CBB | 29-25 | -1.38 | -2.6% | -11.5% / +6.4% | 40.6% / 59.4% | -1.85 on 32 |
| Soccer (EPL, UCL, MLS, Bundesliga; all A / B) | 74-68 | +12.64 (+1.69) | +8.9% | +24.2% / -6.3% | 81.4% / 18.6% | -0.07 on 122 |
| Soccer A / B from 11/21 (live) | 50-49 | +6.94 (-0.62) | +7.0% | +34.0% / -19.4% | 73.6% / 26.4% | +0.01 on 88 |
| NBA B from 11/24 19:00Z (live, 0.25u) | 21-14 | +3.92 (+1.67) | +11.2% | +14.0% / +8.5% | 72.5% / 27.6% | +0.67 on 21 |
| Games 12/7 to 12/13 | 52-56 | -3.91 (-0.36) | -3.6% | | | +0.86 on 83 |

Sport x grade slices with 50+ graded:

| Slice | Record | Units 1u | ROI | Halves ROI | Chance this bad / this good | Rule outcome |
|---|---|---|---|---|---|---|
| Soccer A | 69-64 | +12.55 | +9.4% | +29.8% / -10.6% | 82.4% / 17.6% | live, keep. 133 graded; second half now -10.6% |
| CFB A | 53-56 | -7.03 | -6.4% | -23.4% / +10.2% | 23.4% / 76.6% | paper, keep (no new CFB A flags this week) |
| NBA B | 53-42 | +6.79 | +7.1% | -6.2% / +20.2% | 73.7% / 26.3% | live 0.25u; re-read at 100 graded (95 now) |
| NBA watch | 40-52 | -11.81 | -12.8% | -28.9% / +3.2% | 13.6% / 86.4% | paper, keep |
| NBA A | 41-49 | -8.28 | -9.2% | +2.0% / -20.4% | 20.4% / 79.6% | paper, keep |
| NFL A | 38-46 | -7.36 | -8.8% | -48.0% / +30.5% | 27.1% / 72.9% | paper, keep |
| NHL A | 31-52 | -24.53 | -29.6% | -35.4% / -23.9% | 0.4% / 99.6% | paper. Still meets the 50+ demote numbers (0.4%, both halves negative); not bet, so flagged for Sean, no change |

Rule outcome for the flags: **no change.** No sport x grade slice meets the promote line (Soccer A and CFB A have 100+, neither is close).
Grade B pooled across sports (174 graded, a 2.7% chance this good, both halves positive) again meets the promote numbers, but the 11/24 rule
promotes sport x grade slices only, so it stays flagged for Sean. **New this week:** grade A pooled (518 graded, a 3.3% chance this bad, halves
-9.4% / -7.3%) now meets the 50+ demote numbers as a pool; the rule reads sport x grade slices, and the only live A slice (Soccer A, +9.4%) is
nowhere near it, so this is flagged for Sean only. The live slices (soccer A / B, NBA B) are not near a demote line.

**Vs Pinnacle's no-vig close.** Pinnacle game-line closes come from data/state/closes.jsonl.gz (built from data/<sport>/ticks and ticks5,
venue Pinnacle): the two sides at the flag's line devigged multiplicatively from the last Pinnacle quote of each before the start;
CLV = 100 x (Pinnacle fair - Polymarket price). Matched on the flag's event_id and our schedule's team names, as 12/7. 432 of 784 scored; not
scored: 222 no Pinnacle quote at the flag's line, 83 no event id, 47 soccer three-way or no side.

| Slice | Scored | CLV vs Pinnacle close (z) |
|---|---|---|
| Pinnacle quote at that line within 60 minutes of the start (the close) | 337 | -0.34 (z -2.01) |
| of which moneyline / spread / total | 252 / 40 / 45 | -0.28 / -0.88 / -0.22 |
| of which grade A / B / watch | 209 / 68 / 60 | -0.05 / -0.50 / -1.20 |
| of which NBA / NHL / NFL / CFB / CBB | 171 / 79 / 37 / 28 / 11 | -0.72 / +0.11 / +0.08 / -0.18 / -0.04 |
| Games 12/7 to 12/13 | 44 | +0.01 (z 0.03) |
| Same 215 flags with a Polymarket CLV too: Pinnacle vs Polymarket | 215 | -0.08 vs +0.07 |
| Any last quote at that line (includes lines Pinnacle had moved off) | 432 | -0.79 (z -5.16) |

**System bets with sharps on the same side vs against** (data/state/sys_sharp_tags.jsonl joined to fills.jsonl by fill_id; 290 of 295 tags
found, 49 open or void):

| Sharps on the system bet | Record | Units | ROI | CLV |
|---|---|---|---|---|
| With only | 44-43 | -4.36 | -11.6% | -1.73 on 82 |
| Against only | 57-42 | +2.33 | +6.4% | -3.16 on 96 |
| Both sides | 24-31 | -6.93 | -31.1% | -1.39 on 55 |

Sharps on the same side still have not helped system bets (241 graded). The board holds system bets with sharps against (no units); on this
record those held bets did better than the ones it let through, for the third straight read.

## Changes

1. **Review flag added: nba_momentum** (sharp/systems.py REVIEW_1214, EVIDENCE review): 41-59, flat -19.4% on 100, a 2.6% chance this bad. It
   no longer meets the demote-to-paper numbers (second half +6.0%) and is already paper. No status change. The 12/7 flags on
   cfb_road_dog_low_total and cfb_homefav_7510_under stand (no new fires).
2. Nothing demoted or promoted. No rule line was changed.
3. Not changed, for Sean: notable moves (past 300, not bet); Polymarket NHL A flags (meet the demote numbers, not bet); grade B flags pooled
   across sports (meet the promote numbers, rule is sport x grade); grade A flags pooled (newly meet the demote numbers, rule is sport x grade);
   the steam_rev spread grading fault (159 disagreements); flat 0.25u vs logged stakes for review calls (this read used flat, as 12/7).

## Worth watching

- bounce15_1h (tier B, real money): 4-8, a 6.2% chance this bad on 12 graded; the review line reads from 15, 3 fills open.
- Soccer A sharp flags (live): second half of the sample is now -10.6%; the live soccer A / B slice since 11/21 is +7.0% on 99 at 1u but
  -0.62 sized.
- NBA B sharp flags (live 0.25u): 95 graded of the 100 needed for the re-read; +7.1% at 1u, 21-14 since going live.
- Polymarket grade A pooled: -8.3% on 518, both halves negative (3.3% this bad). NHL A is the worst slice (-29.6% on 83).
- wind1014_1h (13-4, 2.2% this good) and wind1014 (17-7, 3.6%) remain the strongest live records; small samples, NFL season ends soon.
- tennis_fs_fav went 7-0 this week; 63 of the 300 needed for its first read.
- steam_rev gave back the prior week's gain (103-100, -3.67u); all-time -0.7% recorded, -1.5% corrected.
