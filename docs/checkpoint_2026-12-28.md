# Weekly checkpoint, 2026-12-28 (Monday)

Rules applied: docs/checkpoint_rules_2026-11-02.md, including the 11/2 amendment (watch signals that are not bet are not retired before
300+ settled; Sean decides), the 11/24 amendment (profit only: CLV never decides) and the 12/2 amendment (no KILL: the retire line reads as
DEMOTE TO PAPER; decisions on the full sample, fee-inclusive, flat 0.25u; no rule or status change without Sean). Unchanged during this read.
Graded through Sunday 12/27 (games starting before 2026-12-28 05:00 UTC), from the repo at commit 5d842e2 (12/28 17:33 UTC). Records are
cumulative from the start of each log; "Week" = games 12/21 to 12/27.

Method. Same as 12/21. "Chance at break-even" = the share of 20,000 simulations (4,000 for the sharp flags by slice) in which every bet wins
at its price-implied probability (1 / decimal price; Kalshi at the ask, plus the taker fee where stated) and the simulated units come out at or
below (this bad) or at or above (this good) the actual units. Halves = ROI on the first and second half of the graded bets in start order.
Each script was first cut at 2026-12-21 05:00 UTC and reproduces the 12/21 tables: systems exactly (simulated chances within sampling noise),
steam_rev recorded and corrected exactly, the move tape's notable slices within 7 late-settled rows, the snapshot signals within a few
late-final games, the sharp flags exactly, and the Pinnacle-close CLV within 2 flags (389 vs 391 scored at the close, -0.43 vs -0.44).

The repo's git history was squashed on 12/28 (about 17:07 UTC), so the week's code changes are read from the dated comments in
sharp/lane_tiers.py and sharp/systems.py, not from a diff.

## Systems (paper fills, data/state/fills.jsonl)

Units = stake x (decimal - 1) on wins, -stake on losses. ROI z = mean return per unit staked / its standard error (the same on both bases).
CLV = 100 x (fair_at_close - implied), fills with a recorded close and not late; information only. Voided fills excluded. Open = logged, not
yet graded (all 17 start after Sunday). Status now = sharp/lane_tiers.py (live rules show their tier from sharp/systems.py).

| Rule | Status now | Record | Units as logged | ROI as logged | Flat 0.25u ROI (z) | Flat halves ROI | Flat chance at break-even: this bad / this good | CLV (info only) | Week W-L, units | Open | Rule outcome |
|---|---|---|---|---|---|---|---|---|---|---|---|
| xch_homedog_fade | C | 157-61 | +1.88 | +2.5% | +1.6% (z +0.36) | +5.9% / -2.7% | 63.6% / 36.4% | -0.35 on 218 | 9-5, -0.45 | 0 | keep. Second half -2.7%, nowhere near a line |
| nba_momentum | paper | 85-121 | -17.21 | -26.1% | -22.0% (z -3.26) | -19.9% / -24.0% | 0.1% / 99.9% | -1.56 on 206 | 17-31, -4.61 | 0 | **meets the demote-to-paper line again** (206 graded, 0.1%, both halves negative; now also the 25+ / 1% line). Already paper, alerts off: no change |
| nhl_loss_streak_over | paper | 18-24 | -3.47 | -25.7% | -18.2% (z -1.23) | -18.8% / -17.7% | 10.7% / 89.3% | -4.21 on 42 | 1-5, -0.98 | 2 | keep. **Near the review line** (10.7%, line 10%) |
| nba_ats_hot_home | paper | 21-20 | +0.25 | +1.8% | -2.6% (z -0.17) | +3.9% / -8.8% | 39.1% / 60.9% | -2.36 on 40 | 1-3, -0.54 | 0 | keep |
| cfb_day_over | paper | 17-21 | -2.88 | -18.0% | -13.0% (z -0.81) | -49.3% / +23.4% | 23.1% / 77.0% | -3.25 on 38 | 0-0, +0.00 | 0 | keep |
| cfb_road_dog_low_total | paper | 14-22 | -2.31 | -14.5% | -24.0% (z -1.49) | -1.6% / -46.3% | 8.0% / 92.0% | -3.58 on 31 | 0-0, +0.00 | 0 | review flag stands (8.0%, no new fires). Already paper since 12/9 |
| nba_roadtrip_over | paper | 15-16 | -0.79 | -8.7% | -6.5% (z -0.37) | -10.7% / -2.5% | 35.7% / 64.3% | -4.65 on 30 | 2-1, +0.20 | 0 | keep |
| wind1014 | A | 21-7 | +6.00 | +37.5% | +47.2% (z +2.88) | +39.5% / +55.0% | 99.2% / 0.8% | +0.88 on 26 | 1-0, +0.24 | 0 | keep (0.8% this good, 28 graded) |
| nhl_early_home_fav_qual | B | 13-13 | -2.12 | -17.0% | -17.3% (z -1.03) | -5.1% / -29.4% | 14.6% / 85.4% | -1.24 on 26 | 0-0, +0.00 | 0 | keep |
| cfb_wind14 | A | 16-9 | +9.12 | +50.0% | +27.1% (z +1.39) | +66.5% / -9.1% | 92.8% / 7.2% | -0.69 on 25 | 0-0, +0.00 | 0 | keep |
| nhl_skid_fade_road | paper | 16-8 | +4.06 | +50.7% | +36.8% (z +1.64) | +69.1% / +4.5% | 96.1% / 3.9% | -2.55 on 24 | 3-1, +0.55 | 0 | keep (paper, WATCH re-read at 25 graded paper bets: 15 so far, 8-7, -0.46u in bet_log watch_rereads) |
| nfl_fade_fav_bye | paper | 16-7 | +0.91 | +13.1% | +20.8% (z +1.10) | +24.0% / +17.9% | 86.7% / 13.3% | -10.71 on 21 | 2-0, +0.50 | 5 | keep |
| wind1014_1h | B | 18-4 | +4.45 | +57.4% | +59.6% (z +3.62) | +42.3% / +76.9% | 99.9% / 0.1% | -0.68 on 22 | 2-0, +0.49 | 0 | keep (0.1% this good, 22 graded) |
| vrest8_1h | B | 11-11 | -0.46 | -5.9% | -3.6% (z -0.17) | -10.7% / +3.6% | 46.5% / 53.5% | -1.08 on 22 | 2-1, +0.18 | 2 | keep |
| cbb_under_good_over_drop | B | 14-8 | +1.19 | +16.9% | +23.4% (z +1.15) | +21.7% / +25.1% | 83.6% / 16.4% | -0.88 on 19 | 1-1, -0.01 | 0 | keep |
| nba_under_good_home_over | A | 14-5 | +2.99 | +36.2% | +44.4% (z +2.18) | +51.2% / +38.3% | 97.0% / 3.0% | +0.73 on 17 | 1-0, +0.24 | 0 | keep (3.0% this good, 19 graded) |
| nhl_bounce_home_ml | paper | 10-9 | -1.24 | -19.8% | -12.2% (z -0.62) | -7.4% / -16.5% | 27.3% / 72.7% | -2.31 on 19 | 0-2, -0.50 | 1 | keep (paper, WATCH re-read at 25: 13 so far, 8-5, -0.15u) |
| nba_bigfav_over | paper | 8-9 | -0.17 | -2.6% | -8.5% (z -0.35) | -2.6% / -13.6% | 36.4% / 63.7% | -0.51 on 17 | 1-0, +0.23 | 0 | keep |
| bounce15_1h | B | 7-9 | -1.78 | -29.6% | -17.3% (z -0.72) | -54.1% / +19.4% | 18.9% / 81.2% | -1.63 on 14 | 0-1, -0.25 | 2 | keep (18.9%, review needs 10%) |
| nhl_pl_dog_bigml | paper | 7-9 | -1.02 | -17.8% | -17.4% (z -0.72) | -28.7% / -6.2% | 24.8% / 75.2% | -3.11 on 16 | 0-1, -0.25 | 0 | keep. Paper since 12/17 (Sean) |
| cfb_homefav_7510_under | C | 5-10 | -1.88 | -30.1% | -35.5% (z -1.45) | +11.5% / -76.5% | 6.0% / 94.0% | -1.43 on 15 | 0-0, +0.00 | 0 | review flag stands (6.0%, no new fires) |
| nba_badteams_under | paper | 11-3 | +2.10 | +46.7% | +49.6% (z +2.28) | +34.1% / +65.1% | 96.0% / 4.0% | +0.53 on 14 | 1-1, -0.02 | 0 | keep (paper; promote reads at 100) |
| nfl_road_dog_7510 | paper | 3-8 | -1.82 | -48.5% | -47.4% (z -1.75) | -21.9% / -68.7% | 6.8% / 93.3% | -5.45 on 11 | 0-1, -0.25 | 2 | keep (11 graded; 6.8% this bad, review reads from 15) |
| cfb_road_streak_dog | B | 5-4 | -0.01 | -0.3% | +5.1% (z +0.15) | -52.1% / +50.9% | 63.7% / 36.5% | -5.46 on 6 | 0-0, +0.00 | 0 | keep |
| nhl_pl_fav_strong_opp | A | 3-5 | -0.07 | -1.7% | +5.4% (z +0.10) | -13.8% / +24.6% | 56.5% / 44.7% | -1.60 on 8 | 0-0, +0.00 | 1 | keep |
| nfl_home_dog_7510 | C | 2-5-1 | -1.84 | -61.3% | -41.9% (z -1.41) | -100.0% / +16.1% | 8.8% / 91.9% | -7.98 on 8 | 0-1, -0.25 | 2 | keep (8 graded; review reads from 15) |
| nba_1h_under_hot_over | B | 5-1 | +1.53 | +55.6% | +58.5% (z +1.84) | +27.3% / +89.7% | 97.7% / 4.2% | +0.35 on 6 | 0-0, +0.00 | 0 | keep |
| nba_under_good_home_over_small | paper | 3-2 | -0.04 | -3.0% | +16.4% (z +0.35) | -3.7% / +29.9% | 57.0% / 46.2% | -2.36 on 5 | 0-0, +0.00 | 0 | keep. Paper since 12/18 (Sean) |
| awfuldog | A | 0-4 | -2.00 | -100.0% | -100.0% (n/a) | -100.0% / -100.0% | 5.6% / 100.0% | -1.29 on 3 | 0-0, +0.00 | 0 | keep |
| cbb_bigloss_vs_top5 | B | 0-2 | -0.50 | -100.0% | -100.0% (n/a) | -100.0% / -100.0% | 44.2% / 100.0% | -4.11 on 1 | 0-0, +0.00 | 0 | keep |
| wind1014_cold | A | 1-1 | -0.03 | -5.2% | -5.2% (z -0.05) | -100.0% / +89.6% | 48.9% / 76.8% | +0.39 on 2 | 1-0, +0.22 | 0 | keep |
| nhl_pl_fav_gap | A | 0-1 | -0.50 | -100.0% | -100.0% (n/a) | n/a | 66.5% / 100.0% | -1.64 on 1 | 0-0, +0.00 | 0 | keep |
| **All** | | 536-439-1 | -7.66 | -2.1% | -3.0% (z -1.03) | +0.8% / -6.8% | 15.4% / 84.6% | -1.81 on 953 | 45-55, -5.25 | 17 | |

Demote to paper (50+ graded at 5% or less with both halves negative, or 25+ at 1% or less): only **nba_momentum** (206 graded, 0.1%,
-19.9% / -24.0%), and it is already paper. **No live rule is near it:** the closest live rule at 25+ graded is nhl_early_home_fav_qual (14.6%,
no new fires).
Review (15+ graded at 10% or less this bad, flat 0.25u): nba_momentum, cfb_road_dog_low_total (8.0%) and cfb_homefav_7510_under (6.0%), all
flagged before. Nothing new, nothing cleared. Near miss: nhl_loss_streak_over (paper, 42 graded) went 1-5 and reads 10.7%, both halves
negative.
Promote, paper to live (100+ graded at 10% or less this good, both halves positive): nba_momentum is the only paper rule at 100, at -22.0%: no.

Live lanes with no fills in this log yet: nfl_rain_under (live 0.25u since 12/18) and nfl_cold_home (live 12/28, Sean decides each bet by
reply; added to sharp/lane_tiers.py today as LIVE_1228, tier C, stop after 25 live bets). No status change came from this read.

## steam_rev (paper, data/kalshi/steam_rev_paper.jsonl, graded on Kalshi settlement)

1u to risk at the logged ask. CLV = 100 x (Kalshi close mid on the bet side - entry price), from data/state/closes.jsonl.gz (information only).
Recorded = flow_live's grading (matches data/state/flow_live.json steam.record: n 1706, won 856, units -30.53; -30.56 here before per-bet
rounding). Corrected = graded on the side's own outcome in closes.jsonl (the spread grading fault found 11/23 is still in sharp/flow_live.py;
200 graded bets now disagree, up from 180). After the fee = Kalshi's taker fee, 0.07 x p x (1 - p), added to the price paid. 25 logged bets
are open (22 start after Sunday, 3 never settled).

| Slice | Record | At the ask: units, ROI | Halves ROI | This bad | **After the fee: units, ROI** | **Halves ROI** | **This bad** | CLV vs Kalshi close (z) |
|---|---|---|---|---|---|---|---|---|
| **All, recorded** | 856-850 | -30.56, -1.8% | -3.1% / -0.5% | 24.2% | **-85.91, -5.0%** | **-6.3% / -3.8%** | **2.0%** | -0.66 on 1,700 (z -5.30) |
| All, corrected | 860-846 | -34.48, -2.0% | -3.4% / -0.7% | 21.4% | -89.31, -5.2% | -6.5% / -3.9% | 1.7% | same |
| Moneyline, recorded | 288-280 | -6.99, -1.2% | +1.1% / -3.5% | 40.1% | -25.37, -4.5% | -2.3% / -6.7% | 16.9% | -0.98 on 563 (z -3.53) |
| Moneyline, corrected | 287-281 | -12.26, -2.2% | -1.5% / -2.9% | 32.8% | -30.36, -5.3% | -4.7% / -6.0% | 12.6% | same |
| Spread, recorded | 271-276 | -8.18, -1.5% | -4.9% / +1.9% | 36.5% | -26.28, -4.8% | -8.1% / -1.5% | 12.2% | -0.19 on 547 (z -0.97) |
| Spread, corrected | 275-272 | -8.74, -1.6% | -5.3% / +2.1% | 35.8% | -26.55, -4.9% | -8.5% / -1.3% | 12.0% | same |
| Total, recorded | 297-294 | -15.40, -2.6% | -2.2% / -3.0% | 26.4% | -34.25, -5.8% | -5.4% / -6.2% | 7.1% | -0.77 on 590 (z -5.16) |
| Total, corrected | 298-293 | -13.48, -2.3% | -2.2% / -2.4% | 28.8% | -32.39, -5.5% | -5.4% / -5.6% | 8.2% | same |
| Steam 5+ pts, recorded | 137-116 | +2.95, +1.2% | -5.7% / +7.9% | 57.9% | -5.10, -2.0% | -8.6% / +4.5% | 37.4% | -0.37 on 252 (z -1.03) |
| Steam 5+ pts, corrected | 133-120 | -3.59, -1.4% | -5.4% / +2.5% | 41.6% | -11.47, -4.5% | -8.3% / -0.8% | 22.8% | same |
| Week, recorded | 80-67 | +5.25, +3.6% | | 66.5% | +0.36, +0.2% | | 51.2% | -1.10 on 147 (z -1.93) |
| Week, corrected | 86-61 | +16.24, +11.0% | | 90.5% | +11.02, +7.5% | | 82.0% | same |

Rule outcome: **after the fee, steam_rev still meets the demote-to-paper line** (50+ graded, 5% or less, both halves negative) on either
grading (2.0% recorded, 1.7% corrected). **It is already paper, so nothing changes.** At the bare ask it does not (24.2% / 21.4%). A winning
week (+5.25u recorded, +16.24u corrected) moved the bare-ask read away from the line but not the fee read. The STEAM_REV_RETIRED switch in
sharp/flow_live.py was left alone (the 12/2 amendment keeps paper records growing).

## Tennis first-set favourites (data/tennis/fs_graded.json, matches tennis_watch.json record_all_levels and record)

| Slice | Graded | Record | Units (1u) | ROI (z) | Halves ROI | This bad / this good | CLV | Rule outcome |
|---|---|---|---|---|---|---|---|---|
| tennis_fs_fav, all levels | 107 | 77-30 | +11.24 | +10.5% (z 1.50) | +8.1% / +12.8% | 91.7% / 8.3% | -12.83 on 1 | keep (first read at 300; early demote only at 100+ with 5% or less this bad: 91.7%, no) |
| ATP / WTA main draw (the live lane) | 44 | 30-14 | +2.06 | +4.7% (z 0.42) | +10.5% / -1.1% | 64.6% / 35.4% | none | keep. No main-draw match this week (off-season) |
| Week, all levels | 11 | 6-5 | -1.98 | -18.0% | | 30.5% / 70.0% | -12.83 on 1 | all below main draw, so none in the live lane |

All levels passed 100 graded this week, so the early-demote check now applies: it is nowhere near it. fs_graded.json now carries a CLV on 1
match (6 a week ago); too few to read.

## Watch signals (not bet)

### Snapshot signals (python3 sharp/signal_grade.py, data/research/signal_log.jsonl; CLV = Pinnacle no-vig from first seen to the start)

signal_grade.py run today: 6,138 snapshots, 6,124 with a final score. Rolled up by signal below (games before the cut), W-L-P at the snapshot
line against final scores; CLV only where recorded. ROI only on moneylines where the snapshot logged a Kalshi ask. Promote line (watch to
sized paper): 150+ graded, a 10% or smaller chance of a result this good at break-even after fees, both halves positive.

| Signal | W-L-P | CLV (z), info only | Priced moneylines at the ask | After the taker fee | Week W-L-P, CLV | Rule outcome |
|---|---|---|---|---|---|---|
| Kalshi 4+ movers (kmove) | 1780-1458 | +0.56 on 645 (z 6.25) | 924 at -2.8% (halves +0.4% / -6.0%) | -5.7% (-2.6% / -8.8%); 4.6% this bad, 95.4% this good | 127-94, +0.72 on 52 | not bet. **Now meets the demote numbers after the fee** (7.1% on 12/21): past 300, so **flagged for Sean**, no change |
| Steam bet-back (back) | 952-954 | +0.20 on 389 (z 1.85) | 689 at -5.4% (-3.1% / -7.6%) | -8.4% (-6.2% / -10.6%); 2.7% this bad, 97.3% this good | 86-68, -0.65 on 33 | not bet. Still meets the demote numbers after the fee: flagged for Sean (since 12/21) |
| Big vs small money (big) | 701-702 | +0.24 on 753 (z 3.69) | none logged | none logged | 62-50, +0.87 on 64 | keep |
| Sharp move snapshot (move) | 735-652-20 | -0.06 on 1,115 (z -1.10) | none logged | none logged | 53-52, +0.14 on 87 | keep |
| All snapshot signals | 4168-3766-20 | +0.19 on 2,902 (z 5.17) | 1,613 at -3.9% (-1.5% / -6.3%) | -6.8% (-4.5% / -9.2%) | 328-264, +0.35 on 236 | |

The pattern from 12/21 widens: every priced signal has positive snapshot CLV and loses after the fee. Kalshi movers and bet-back now both
meet the demote numbers after the fee; neither is bet, so under the 11/2 amendment the call is Sean's.

### Move tape (data/state/moves.jsonl.gz, settled rows with clv_pts)

Notable = origin Pinnacle, or Kalshi big_n > 0 with big_net > 0. The tape logs no price taken, so there is no ROI to test (W-L only).
Exchange-led = origin Kalshi or Novig; "Pinnacle followed" = the row records a Pinnacle follow time.

| Slice | Settled | W-L | CLV (z), info only | Week: settled, W-L, CLV | Rule outcome |
|---|---|---|---|---|---|
| **Notable moves** | 3,607 | 1826-1781 | -0.45 (z -10.24) | 292, 148-144, -0.37 | not bet; past 300 settled, so the call is Sean's (flagged since 11/9). No profit test possible without a price |
| Notable, Pinnacle origin | 2,868 | 1453-1415 | -0.34 (z -7.43) | 204, 103-101, -0.22 | |
| Notable, Kalshi big money | 739 | 373-366 | -0.85 (z -7.45) | 88, 45-43, -0.71 | |
| All settled moves | 11,131 | 5739-5392 | -0.69 (z -18.88) | 983, 503-480, -0.72 | |
| Exchange-led, Pinnacle followed | 1,197 | 635-562 | +0.29 (z 3.36) | 100, 64-36, +0.27 | not a defined signal |
| Exchange-led, Pinnacle did not follow | 7,066 | 3651-3415 | -1.00 (z -19.20) | 679, 336-343, -1.02 | |

## Polymarket sharp accounts (977 graded flags)

data/state/sharp_paper.jsonl. 1u = 1 unit to risk at the Polymarket price; sized = the units the board tracked (soccer grade A / B live from
11/21, NBA grade B live at 0.25u from 11/24 19:00Z; every other sharp lane tracked at size 0). Live slices are cut on game start, as 12/21.
CLV vs Polymarket's close as logged (information only). 17 flags open (10 start after Sunday, 7 older flags never settled).

| Slice | Record | Units 1u (sized) | ROI 1u | Halves ROI | Chance at break-even: this bad / this good | CLV vs Polymarket close (z) |
|---|---|---|---|---|---|---|
| **All** | 480-497 | -28.56 (-16.98) | -2.9% | -2.3% / -3.5% | 20.0% / 80.0% | -0.17 on 710 (z -0.95) |
| Grade A | 288-321 | -32.88 (-15.79) | -5.4% | -6.8% / -4.0% | 11.5% / 88.5% | +0.03 on 468 (z +0.16) |
| Grade B | 119-91 | +20.17 (+0.90) | +9.6% | +19.0% / +0.2% | 90.3% / 9.7% | -0.81 on 150 (z -1.84) |
| Watch | 73-85 | -15.85 (-2.09) | -10.0% | -16.2% / -3.9% | 12.7% / 87.3% | -0.13 on 92 (z -0.30) |
| Moneyline | 233-241 | -11.49 | -2.4% | +2.9% / -7.7% | 32.7% / 67.3% | +0.11 on 280 |
| Spread | 126-119 | +0.10 | +0.0% | -5.7% / +5.7% | 49.7% / 50.3% | -0.26 on 217 |
| Total | 121-137 | -17.17 | -6.7% | -9.7% / -3.6% | 14.7% / 85.3% | -0.44 on 213 |
| NBA | 179-195 | -25.01 | -6.7% | -5.1% / -8.3% | 10.9% / 89.1% | -0.40 on 208 |
| CFB | 69-63 | +7.01 | +5.3% | -1.1% / +11.8% | 72.2% / 27.8% | -0.02 on 110 |
| NFL | 68-63 | -0.32 | -0.2% | -15.1% / +14.4% | 49.8% / 50.2% | +0.63 on 103 (z 1.05) |
| NHL | 46-68 | -21.43 | -18.8% | -30.5% / -7.1% | 3.0% / 97.0% | -0.13 on 110 |
| CBB | 31-27 | -1.68 | -2.9% | -10.6% / +4.8% | 39.6% / 60.4% | -1.81 on 35 |
| Soccer (EPL, UCL, MLS, Bundesliga; all A / B) | 87-81 | +12.86 (+1.07) | +7.7% | +30.9% / -15.6% | 79.3% / 20.6% | -0.14 on 144 |
| Soccer A / B from 11/21 (live) | 63-62 | +7.15 (-1.24) | +5.7% | +22.4% / -10.7% | 70.3% / 29.6% | -0.09 on 110 |
| NBA B from 11/24 19:00Z (live, 0.25u) | 28-27 | -3.82 (+0.61) | -6.9% | +12.6% / -25.7% | 31.7% / 68.3% | -0.03 on 32 |
| Games 12/21 to 12/27 | 41-47 | -7.63 (-1.45) | -8.7% | | | -0.22 on 56 |

Sport x grade slices with 50+ graded:

| Slice | Record | Units 1u | ROI | Halves ROI | Chance this bad / this good | Week | Rule outcome |
|---|---|---|---|---|---|---|---|
| NBA watch | 73-85 | -15.85 | -10.0% | -16.2% / -3.9% | 12.7% / 87.3% | 18-20 | not bet, keep. Past 150, nowhere near promote |
| Soccer A | 80-75 | +13.75 | +8.9% | +32.7% / -14.6% | 82.0% / 18.0% | 5-5 | live, keep. Second half -14.6% |
| CFB A | 58-58 | -4.80 | -4.1% | -21.8% / +13.5% | 31.5% / 68.5% | 1-1 | not bet, keep |
| **NBA B** | 60-55 | -0.95 | -0.8% | +2.7% / -4.3% | 46.9% / 53.1% | 3-4 | live 0.25u. Meets neither line; **still waiting on Sean** (re-read done 12/21) |
| NFL A | 55-59 | -5.17 | -4.5% | -25.0% / +15.9% | 36.8% / 63.2% | 7-5 | not bet, keep |
| NHL A | 43-61 | -20.03 | -19.3% | -33.9% / -4.6% | 2.7% / 97.3% | 3-4 | not bet. Still meets the 50+ demote numbers; flagged for Sean, no change |
| NBA A | 46-55 | -8.21 | -8.1% | +1.7% / -17.7% | 22.0% / 78.0% | 2-3 | not bet, keep. Passed 100 graded |

Rule outcome for the flags: **no change.** No sport x grade slice meets the promote line. Grade B pooled across sports (210 graded, 9.4% this
good on 20,000 simulations, halves +19.0% / +0.2%) still meets the promote numbers, barely, after a 5-9 week; the 11/24 rule promotes sport x
grade slices only, so it stays flagged for Sean. Grade A pooled (609 graded, 11.4% this bad) does not meet the demote numbers. CBB A (6-13,
1.6% this bad on 19) still meets the review numbers; no new flags. NBA B, the only live slice under re-read, is now -0.8% at 1u on 115.

**Vs Pinnacle's no-vig close.** Pinnacle game-line closes come from data/state/closes.jsonl.gz (built from data/<sport>/ticks and ticks5,
venue Pinnacle): the two sides at the flag's line devigged multiplicatively from the last Pinnacle quote of each before the start;
CLV = 100 x (Pinnacle fair - Polymarket price). Matched on the flag's event_id and our schedule's team names. 549 of 977 scored; not scored:
261 no Pinnacle quote at the flag's line, 119 soccer three-way or side markets, 42 no event id, 6 side name not matched.

| Slice | Scored | CLV vs Pinnacle close (z) |
|---|---|---|
| Pinnacle quote at that line within 60 minutes of the start (the close) | 436 | -0.37 (z -2.19) |
| of which moneyline / spread / total | 337 / 46 / 53 | -0.31 / -0.91 / -0.25 |
| of which grade A / B / watch | 253 / 84 / 99 | -0.05 / -0.92 / -0.69 |
| of which NBA / NHL / NFL / CFB / CBB | 232 / 98 / 56 / 28 / 11 | -0.65 / +0.04 / -0.04 / -0.23 / -0.04 |
| of which NBA grade B | 62 | -0.76 (z -1.46) |
| Games 12/21 to 12/27 | 47 | +0.17 (z 0.25) |
| Same 270 flags with a Polymarket CLV too: Pinnacle vs Polymarket | 270 | -0.15 vs -0.01 |
| Any last quote at that line (includes lines Pinnacle had moved off) | 549 | -0.79 (z -5.31) |

**System bets with sharps on the same side vs against** (data/state/sys_sharp_tags.jsonl joined to fills.jsonl by fill_id; 413 of 418 tags
found, 69 open or void):

| Sharps on the system bet | Record | Units | ROI as logged | Flat 0.25u ROI | CLV |
|---|---|---|---|---|---|
| With only | 69-67 | -5.17 | -10.4% | -7.6% | -1.51 on 129 |
| Against only | 69-56 | +0.89 | +2.1% | -2.1% | -3.19 on 121 |
| Both sides | 40-42-1 | -6.99 | -23.9% | -17.1% | -1.08 on 83 |

Sharps on the same side still have not helped system bets (344 graded), for the fifth straight read. This week with-only went 11-10 and
against-only 6-6; at a flat stake against-only is still ahead of with-only (-2.1% vs -7.6%), both below zero.

## Changes

1. **nba_momentum review note replaced** (sharp/systems.py REVIEW_1228): it meets the demote-to-paper line again (85-121, flat -22.0% on 206,
   0.1%, both halves negative). Already paper, so no status change. The 12/7 flags on cfb_road_dog_low_total and cfb_homefav_7510_under stand.
2. Nothing demoted or promoted. No rule line was changed.

Moved by Sean during the week, not by this read (sharp/lane_tiers.py): nfl_cold_home live at 0.25u from 12/28 (tier C, Sean replies per bet,
stop after 25 live bets).

## For Sean to decide

- **Kalshi 4+ movers (new) and steam bet-back:** both now meet the demote numbers after the Kalshi fee (4.6% and 2.7%, both halves negative),
  with positive CLV. Neither is bet. Keep logging, or stop. steam_rev (paper) still meets them too (2.0%).
- **NBA grade B sharp flags (live 0.25u):** keep or move to paper. -0.8% on 115; meets neither line (open since 12/21).
- Carried over, not bet: Polymarket NHL A (demote numbers, 2.7%); grade B pooled across sports (promote numbers at 9.4%, but the rule is
  sport x grade); notable moves (3,607 settled, no price to test); the steam_rev spread grading fault (200 disagreements).

## Worth watching

- nhl_loss_streak_over (paper): 10.7% this bad on 42, both halves negative; 0.7 of a point above the review line.
- wind1014_1h (18-4, 0.1% this good) and wind1014 (21-7, 0.8%) remain the strongest live records; still 22 and 28 graded.
- Grade B sharp flags pooled: the second half has fallen to +0.2% (from +11.7%); the promote numbers now hold by 0.6 of a point.
- Soccer A (live): second half -14.6%; the live soccer A / B slice is now -1.24u at the size bet.
- nfl_road_dog_7510 (paper, 6.8% on 11) and nfl_home_dog_7510 (live C, 8.8% on 8): both under 10% before the review line reads at 15.
- Tennis main draw: 30-14, +2.06u on 44; no tour-level matches until the new season.
