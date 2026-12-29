# Weekly checkpoint, 2026-12-21 (Monday)

Rules applied: docs/checkpoint_rules_2026-11-02.md, including the 11/2 amendment (watch signals that are not bet are not retired before
300+ settled; Sean decides), the 11/24 amendment (profit only: CLV never decides) and the 12/2 amendment (no KILL: the retire line reads as
DEMOTE TO PAPER; decisions on the full sample, fee-inclusive, flat 0.25u; no rule or status change without Sean). Unchanged during this read.
Graded through Sunday 12/20 (games starting before 2026-12-21 05:00 UTC), from the repo at commit ed68ea7 (12/21 17:31 UTC). Records are
cumulative from the start of each log; "Week" = games 12/14 to 12/20.

Method. Same as 12/14. "Chance at break-even" = the share of 20,000 simulations (4,000 for the sharp flags) in which every bet wins at its
price-implied probability (1 / decimal price; Kalshi at the ask, plus the taker fee where stated) and the simulated units come out at or below
(this bad) or at or above (this good) the actual units. Halves = ROI on the first and second half of the graded bets in start order. Each
script was first cut at 2026-12-14 05:00 UTC and reproduces the 12/14 tables (systems, steam_rev recorded and corrected, snapshot signal
records, sharp flags, Pinnacle-close CLV and the system/sharp join; simulated chances within sampling noise; the move tape within 27
late-settled rows). Tennis does not reproduce: 16 older matches were graded late (below).

**Two changes in what the tables show.** (1) steam_rev now also has a fee-inclusive read, which the rules ask for and earlier checkpoints
left out; it changes that line's outcome. (2) "Status now" reads sharp/lane_tiers.py, which has decided what is live since 12/9. The 12/14
table read sharp/systems.py only and so listed cfb_road_dog_low_total as tier B; it has been paper since 12/9.

## Systems (paper fills, data/state/fills.jsonl)

Units = stake x (decimal - 1) on wins, -stake on losses. ROI z = mean return per unit staked / its standard error (the same on both bases).
CLV = 100 x (fair_at_close - implied), fills with a recorded close and not late; information only. Voided fills excluded. Open = logged, not
yet graded (all 15 start after Sunday).

| Rule | Status now | Record | Units as logged | ROI as logged | Flat 0.25u ROI (z) | Flat halves ROI | Flat chance at break-even: this bad / this good | CLV (info only) | Week W-L, units | Open | Rule outcome |
|---|---|---|---|---|---|---|---|---|---|---|---|
| xch_homedog_fade | C | 148-56 | +2.33 | +3.3% | +2.5% (z +0.57) | +9.1% / -4.0% | 70.7% / 29.3% | -0.41 on 204 | 15-4, +0.61 | 0 | keep. Second half still negative (-4.0%), nowhere near a line |
| nba_momentum | paper | 68-90 | -12.60 | -23.3% | -17.0% (z -2.14) | -21.7% / -12.2% | 1.4% / 98.6% | -1.50 on 158 | 27-31, -1.84 | 0 | **meets the demote-to-paper line again** (158 graded, 1.4%, both halves negative). Already paper, alerts off since 12/16: no change |
| cfb_day_over | paper | 17-21 | -2.88 | -18.0% | -13.0% (z -0.81) | -49.3% / +23.4% | 23.5% / 76.5% | -3.25 on 38 | 0-0, +0.00 | 0 | keep |
| nba_ats_hot_home | paper | 20-17 | +0.78 | +6.0% | +2.9% (z +0.18) | -5.3% / +10.7% | 53.1% / 46.9% | -2.12 on 36 | 4-2, +0.40 | 1 | keep |
| cfb_road_dog_low_total | paper | 14-22 | -2.31 | -14.5% | -24.0% (z -1.49) | -1.6% / -46.3% | 8.2% / 91.8% | -3.58 on 31 | 0-0, +0.00 | 0 | review flag stands (8.2%, no new fires). Already paper since 12/9 |
| nhl_loss_streak_over | paper | 17-19 | -2.49 | -20.7% | -10.4% (z -0.65) | -37.0% / +16.3% | 25.7% / 74.4% | -4.81 on 36 | 3-3, -0.03 | 3 | keep |
| nba_roadtrip_over | paper | 13-15 | -0.99 | -12.0% | -10.1% (z -0.54) | -4.4% / -15.8% | 30.8% / 69.2% | -4.96 on 27 | 1-1, -0.01 | 0 | keep |
| wind1014 | A | 20-7 | +5.76 | +36.6% | +45.4% (z +2.69) | +35.0% / +55.1% | 98.8% / 1.2% | +0.89 on 25 | 3-0, +0.76 | 0 | keep (1.2% this good, 27 graded) |
| nhl_early_home_fav_qual | B | 13-13 | -2.12 | -17.0% | -17.3% (z -1.03) | -5.1% / -29.4% | 14.3% / 85.7% | -1.24 on 26 | 0-0, +0.00 | 0 | keep |
| cfb_wind14 | A | 16-9 | +9.12 | +50.0% | +27.1% (z +1.39) | +66.5% / -9.1% | 93.0% / 7.0% | -0.69 on 25 | 0-0, +0.00 | 0 | keep. Promote reads at 100 |
| nfl_fade_fav_bye | paper | 14-7 | +0.41 | +6.4% | +13.3% (z +0.66) | +25.9% / +1.8% | 75.0% / 25.1% | -11.19 on 20 | 2-1, -0.04 | 1 | keep |
| wind1014_1h | B | 16-4 | +3.96 | +54.6% | +55.8% (z +3.12) | +56.6% / +55.0% | 99.5% / 0.5% | -0.79 on 20 | 3-0, +0.74 | 0 | keep (0.5% this good, 20 graded) |
| nhl_skid_fade_road | paper | 13-7 | +3.50 | +50.1% | +33.1% (z +1.33) | +80.3% / -14.2% | 93.2% / 6.8% | -2.82 on 20 | 2-1, +0.31 | 2 | keep (paper, WATCH re-read at 25 graded paper bets: 11 so far, 5-6) |
| cbb_under_good_over_drop | B | 13-7 | +1.20 | +18.4% | +26.0% (z +1.22) | +33.9% / +18.1% | 85.6% / 14.4% | -0.46 on 18 | 1-2, -0.26 | 1 | keep |
| vrest8_1h | B | 9-10 | -0.64 | -9.1% | -7.8% (z -0.34) | -11.7% / -4.4% | 41.0% / 59.0% | -1.03 on 19 | 1-1, -0.02 | 2 | keep |
| nba_under_good_home_over | A | 13-5 | +2.74 | +34.3% | +41.5% (z +1.95) | +51.2% / +31.8% | 95.1% / 4.9% | +0.78 on 16 | 1-0, +0.24 | 1 | keep (4.9% this good, 18 graded) |
| nhl_bounce_home_ml | paper | 10-7 | -0.74 | -12.8% | -1.8% (z -0.09) | -15.8% / +10.5% | 46.6% / 53.4% | -2.71 on 17 | 2-1, +0.09 | 0 | keep (paper, WATCH re-read at 25: 11 so far, 8-3) |
| nba_bigfav_over | paper | 7-9 | -0.40 | -6.4% | -14.7% (z -0.59) | -2.6% / -26.7% | 28.5% / 71.5% | -0.86 on 16 | 0-2, -0.50 | 1 | keep |
| bounce15_1h | B | 7-8 | -1.53 | -26.5% | -11.8% (z -0.47) | -47.6% / +19.4% | 26.7% / 73.4% | -1.16 on 13 | 3-0, +0.68 | 0 | keep. First read at 15 graded: 26.7% this bad, review needs 10% or less |
| nhl_pl_dog_bigml | paper | 7-8 | -0.77 | -14.0% | -11.9% (z -0.47) | -18.5% / -6.2% | 33.1% / 67.0% | -3.20 on 15 | 1-1, -0.05 | 1 | keep. Paper since 12/17 (Sean) |
| cfb_homefav_7510_under | C | 5-10 | -1.88 | -30.1% | -35.5% (z -1.45) | +11.5% / -76.5% | 6.1% / 93.9% | -1.43 on 15 | 0-0, +0.00 | 0 | review flag stands (6.1%, no new fires) |
| nba_badteams_under | paper | 10-2 | +2.12 | +53.0% | +58.5% (z +2.72) | +24.7% / +92.3% | 97.5% / 2.5% | +0.30 on 12 | 2-0, +0.47 | 0 | keep (paper; promote reads at 100) |
| nfl_road_dog_7510 | paper | 3-7 | -1.57 | -44.8% | -42.2% (z -1.43) | -21.9% / -62.4% | 10.8% / 89.4% | -5.58 on 10 | 0-1, -0.25 | 0 | keep (10 graded; 10.8% this bad, review reads from 15) |
| cfb_road_streak_dog | B | 5-4 | -0.01 | -0.3% | +5.1% (z +0.15) | -52.1% / +50.9% | 63.7% / 36.4% | -5.46 on 6 | 0-0, +0.00 | 0 | keep |
| nhl_pl_fav_strong_opp | A | 3-5 | -0.07 | -1.7% | +5.4% (z +0.10) | -13.8% / +24.6% | 56.5% / 44.6% | -1.60 on 8 | 0-0, +0.00 | 0 | keep |
| nfl_home_dog_7510 | C | 2-4-1 | -1.59 | -57.8% | -33.6% (z -1.02) | -100.0% / +16.1% | 15.6% / 85.8% | -8.22 on 7 | 1-0, +0.24 | 2 | keep |
| nba_1h_under_hot_over | B | 5-1 | +1.53 | +55.6% | +58.5% (z +1.84) | +27.3% / +89.7% | 97.9% / 3.8% | +0.35 on 6 | 0-0, +0.00 | 0 | keep |
| nba_under_good_home_over_small | paper | 3-2 | -0.04 | -3.0% | +16.4% (z +0.35) | -3.7% / +29.9% | 57.3% / 46.1% | -2.36 on 5 | 2-0, +0.47 | 0 | keep (5 graded). Paper since 12/18 (Sean) |
| awfuldog | A | 0-4 | -2.00 | -100.0% | -100.0% (z +0.00) | -100.0% / -100.0% | 5.8% / 100.0% | -1.29 on 3 | 0-0, +0.00 | 0 | keep |
| cbb_bigloss_vs_top5 | B | 0-2 | -0.50 | -100.0% | -100.0% (z +0.00) | -100.0% / -100.0% | 43.8% / 100.0% | -4.11 on 1 | 0-0, +0.00 | 0 | keep |
| nhl_pl_fav_gap | A | 0-1 | -0.50 | -100.0% | -100.0% (n/a) | n/a / -100.0% | 67.7% / 100.0% | -1.64 on 1 | 0-0, +0.00 | 0 | keep |
| wind1014_cold | A | 0-1 | -0.25 | -100.0% | -100.0% (n/a) | n/a / -100.0% | 49.0% / 100.0% | -0.12 on 1 | 0-1, -0.25 | 0 | keep |
| **All** | | 491-384-1 | -2.41 | -0.7% | -0.9% (z -0.30) | -5.6% / +3.7% | 39.0% / 61.0% | -1.87 on 855 | 74-52, +1.75 | 15 | |

Demote to paper (50+ graded at 5% or less with both halves negative, or 25+ at 1% or less): only **nba_momentum** (158 graded, 1.4%,
-21.7% / -12.2%), and it is already paper. **No live rule is near it:** the closest live rule at 25+ graded is nhl_early_home_fav_qual (14.3%).
Review (15+ graded at 10% or less this bad, flat 0.25u): nba_momentum, cfb_road_dog_low_total (8.2%) and cfb_homefav_7510_under (6.1%), all
flagged before. Nothing new, nothing cleared. bounce15_1h, the 12/14 near miss, went 3-0 and reads 26.7% at its first 15 graded.
Promote, paper to live (100+ graded at 10% or less this good, both halves positive): nba_momentum is the only paper rule at 100, at -17.0%: no.

Moved by Sean during the week, not by this read (sharp/lane_tiers.py): nhl_pl_dog_bigml to paper (12/17), nba_under_good_home_over_small to
paper (12/18), nba_momentum alerts off (12/16), nfl_rain_under live at 0.25u (12/18; no fills in this log yet).

## steam_rev (paper, data/kalshi/steam_rev_paper.jsonl, graded on Kalshi settlement)

1u to risk at the logged ask. CLV = 100 x (Kalshi close mid on the bet side - entry price), from data/state/closes.jsonl.gz (information only).
Recorded = flow_live's grading (matches data/state/flow_live.json steam.record: n 1559, won 776, units -35.78; -35.81 here before per-bet
rounding). Corrected = graded on the side's own outcome in closes.jsonl (the spread grading fault found 11/23 is still in sharp/flow_live.py;
180 graded bets now disagree, up from 159). After the fee = Kalshi's taker fee, 0.07 x p x (1 - p), added to the price paid. 39 logged bets
are open (36 start after Sunday, 3 never settled).

| Slice | Record | At the ask: units, ROI | Halves ROI | This bad | **After the fee: units, ROI** | **Halves ROI** | **This bad** | CLV vs Kalshi close (z) |
|---|---|---|---|---|---|---|---|---|
| **All, recorded** | 776-783 | -35.81, -2.3% | -1.6% / -3.0% | 20.1% | **-86.27, -5.5%** | **-4.9% / -6.2%** | **1.4%** | -0.61 on 1,553 (z -4.94) |
| All, corrected | 774-785 | -50.72, -3.3% | -2.0% / -4.5% | 11.1% | -100.33, -6.4% | -5.2% / -7.7% | 0.6% | same |
| Moneyline, recorded | 258-257 | -6.13, -1.2% | -2.1% / -0.3% | 41.1% | -23.01, -4.5% | -5.3% / -3.6% | 19.3% | -0.95 on 510 (z -3.51) |
| Moneyline, corrected | 255-260 | -15.08, -2.9% | -2.9% / -2.9% | 29.4% | -31.56, -6.1% | -6.0% / -6.2% | 11.1% | same |
| Spread, recorded | 250-255 | -6.91, -1.4% | -4.2% / +1.5% | 38.9% | -23.69, -4.7% | -7.4% / -1.9% | 13.5% | -0.13 on 505 (z -0.64) |
| Spread, corrected | 250-255 | -14.80, -2.9% | -2.3% / -3.5% | 25.4% | -31.05, -6.1% | -5.5% / -6.8% | 7.8% | same |
| Total, recorded | 268-271 | -22.77, -4.2% | +0.3% / -8.7% | 15.9% | -39.57, -7.3% | -3.0% / -11.7% | 3.8% | -0.75 on 538 (z -4.75) |
| Total, corrected | 269-270 | -20.85, -3.9% | +0.3% / -8.0% | 18.0% | -37.71, -7.0% | -3.0% / -11.0% | 4.6% | same |
| Steam 5+ pts, recorded | 129-101 | +11.97, +5.2% | -2.6% / +13.1% | 78.3% | +4.33, +1.9% | -5.6% / +9.4% | 61.2% | -0.38 on 229 (z -0.99) |
| Steam 5+ pts, corrected | 122-108 | -0.58, -0.3% | -2.3% / +1.8% | 48.6% | -7.84, -3.4% | -5.4% / -1.5% | 29.6% | same |
| Week, recorded | 85-102 | -25.79, -13.8% | | 3.3% | -16.5% ROI | | | -0.26 on 187 (z -0.71) |
| Week, corrected | 84-103 | -29.76, -15.9% | | 1.5% | -18.6% ROI | | | same |

Rule outcome: **after the fee, steam_rev meets the demote-to-paper line** (50+ graded, 5% or less, both halves negative) on either grading.
**It is already paper, so nothing changes.** At the bare ask, the basis used through 12/14, it does not (20.1% recorded, 11.1% corrected).
The rules say "at the price-implied win probability, after any fee" and "fee-inclusive", so the fee read is the deciding one. Re-run at the
12/14 cut it was 7.3% recorded (not met) and 4.0% corrected with both halves negative (met), so the 12/14 "keep, 40%" was too kind. The
logger has a STEAM_REV_RETIRED switch in sharp/flow_live.py; it was left alone, since the 12/2 amendment keeps paper records growing.

## Tennis first-set favourites (data/tennis/fs_graded.json, matches tennis_watch.json record_all_levels and record)

| Slice | Graded | Record | Units (1u) | ROI (z) | Halves ROI | This bad / this good | CLV | Rule outcome |
|---|---|---|---|---|---|---|---|---|
| tennis_fs_fav, all levels | 96 | 71-25 | +13.23 | +13.8% (z 1.89) | +7.1% / +20.5% | 96.6% / 3.4% | -1.31 on 6 | keep (first read at 300; early retire only at 100+) |
| ATP / WTA main draw (the live lane; the board's record since 12/20) | 44 | 30-14 | +2.06 | +4.7% (z 0.42) | +10.5% / -1.1% | 64.6% / 35.4% | none | keep. No main-draw match this week |
| Week, all levels | 17 | 10-7 | -2.96 | -17.4% | | 14.3% / 85.7% | -1.31 on 6 | none at main draw, so none in the live lane |

The 12/14 read had 63 graded (46-17, +9.88u). Since 12/19 the grader also reads Kalshi's set-1 settlements at Challenger and ITF level, which
filled in 16 older matches (15-1, +6.30u): games before the 12/14 cut are now 61-18, +16.18u on 79. 6 of 102 logged matches remain ungraded.
Most of the all-level profit is therefore below the level Sean bets; the main-draw record is close to flat.

## Watch signals (not bet)

### Snapshot signals (python3 sharp/signal_grade.py, data/research/signal_log.jsonl; CLV = Pinnacle no-vig from first seen to the start)

signal_grade.py run today: 5,713 snapshots, 5,669 with a final score. Rolled up by signal below, W-L-P at the snapshot line against final
scores; CLV only where recorded. ROI only on moneylines where the snapshot logged a Kalshi ask. Promote line (watch to sized paper): 150+
graded, a 10% or smaller chance of a result this good at break-even after fees, both halves positive.

| Signal | W-L-P | CLV (z), info only | Priced moneylines at the ask | After the taker fee | Week W-L-P, CLV | Rule outcome |
|---|---|---|---|---|---|---|
| Kalshi 4+ movers (kmove) | 1651-1361 | +0.55 on 593 (z 5.95) | 852 at -2.3% (halves -0.1% / -4.6%) | -5.3% (-3.0% / -7.5%); 7.1% this bad, 92.9% this good | 167-137, +0.28 on 64 | keep, watch. Not near promote |
| Steam bet-back (back) | 863-884 | +0.28 on 356 (z 2.49) | 622 at -7.4% (-5.1% / -9.8%) | -10.4% (-8.0% / -12.7%); 1.0% this bad, 99.0% this good | 90-118, +0.92 on 42 | not bet. Past 300 and meets the demote numbers after the fee: **flagged for Sean** |
| Big vs small money (big) | 635-651 | +0.18 on 689 (z 2.70) | none logged | none logged | 71-49, -0.08 on 70 | keep |
| Sharp move snapshot (move) | 673-589-20 | -0.08 on 1,028 (z -1.33) | none logged | none logged | 87-77-3, -0.11 on 136 | keep |
| All snapshot signals | 3822-3485-20 | +0.17 on 2,666 (z 4.59) | 1,474 at -4.5% (-2.1% / -6.9%) | -7.4% (-5.0% / -9.9%) | 415-381-3, +0.12 on 312 | |

Bet-back and steam_rev are the same idea logged two ways, and both lose after the fee while the snapshot CLV is positive: price movement in
the bet's favour has not covered the cost of the ask.

### Move tape (data/state/moves.jsonl.gz, settled rows with clv_pts)

Notable = origin Pinnacle, or Kalshi big_n > 0 with big_net > 0. The tape logs no price taken, so there is no ROI to test (W-L only).

| Slice | Settled | W-L | CLV (z), info only | Week: settled, W-L, CLV | Rule outcome |
|---|---|---|---|---|---|
| **Notable moves** | 3,308 | 1677-1631 | -0.45 (z -9.97) | 396, 212-184, -0.37 | not bet; past 300 settled, so the call is Sean's (flagged since 11/9). No profit test possible without a price |
| Notable, Pinnacle origin | 2,658 | 1349-1309 | -0.35 (z -7.20) | 298, 154-144, -0.25 | |
| Notable, Kalshi big money | 650 | 328-322 | -0.87 (z -7.53) | 98, 58-40, -0.72 | |
| All settled moves | 10,128 | 5229-4899 | -0.69 (z -18.20) | 1,347, 705-642, -0.75 | |
| Exchange-led, Pinnacle followed | 1,095 | 570-525 | +0.30 (z 3.22) | 145, 71-74, +0.04 | not a defined signal |
| Exchange-led, Pinnacle did not follow | 6,375 | 3310-3065 | -1.00 (z -18.60) | 904, 480-424, -1.04 | |

## Polymarket sharp accounts (889 graded flags)

data/state/sharp_paper.jsonl. 1u = 1 unit to risk at the Polymarket price; sized = the units the board tracked (soccer grade A / B live from
11/21, NBA grade B live at 0.25u from 11/24 19:00Z; every other sharp lane tracked at size 0). Live slices are cut on game start, as 12/14.
CLV vs Polymarket's close as logged (information only). 25 flags open (18 start after Sunday, 7 older CBB flags never settled).

| Slice | Record | Units 1u (sized) | ROI 1u | Halves ROI | Chance at break-even: this bad / this good | CLV vs Polymarket close (z) |
|---|---|---|---|---|---|---|
| **All** | 439-450 | -20.93 (-15.52) | -2.4% | -4.3% / -0.4% | 27.0% / 73.0% | -0.16 on 654 (z -0.86) |
| Grade A | 270-303 | -34.02 (-15.66) | -5.9% | -10.0% / -1.9% | 10.2% / 89.8% | +0.05 on 442 (z +0.21) |
| Grade B | 114-82 | +25.16 (+2.23) | +12.8% | +14.0% / +11.7% | 95.6% / 4.4% | -0.84 on 141 (z -1.81) |
| Watch | 55-65 | -12.07 (-2.09) | -10.1% | -28.4% / +8.3% | 16.4% / 83.6% | -0.09 on 71 (z -0.19) |
| Moneyline | 210-219 | -9.57 | -2.2% | +4.0% / -8.4% | 35.1% / 64.8% | +0.09 on 262 |
| Spread | 119-113 | -1.46 | -0.6% | -8.3% / +7.0% | 46.4% / 53.6% | -0.25 on 204 |
| Total | 110-118 | -9.90 | -4.3% | -11.8% / +3.1% | 26.4% / 73.6% | -0.42 on 188 |
| NBA | 156-168 | -18.54 | -5.7% | -8.6% / -2.9% | 16.2% / 83.8% | -0.43 on 183 |
| CFB | 67-61 | +6.96 | +5.4% | -1.3% / +12.2% | 72.7% / 27.3% | -0.03 on 106 |
| NFL | 60-58 | -2.91 | -2.5% | -12.5% / +7.6% | 43.2% / 56.8% | +0.75 on 93 (z 1.14) |
| NHL | 43-64 | -21.22 | -19.8% | -27.9% / -11.9% | 2.9% / 97.1% | -0.14 on 103 |
| CBB | 31-25 | +0.32 | +0.6% | -7.4% / +8.5% | 50.8% / 49.2% | -1.81 on 33 |
| Soccer (EPL, UCL, MLS, Bundesliga; all A / B) | 82-74 | +14.45 (+2.45) | +9.3% | +33.8% / -15.3% | 83.5% / 16.5% | -0.14 on 136 |
| Soccer A / B from 11/21 (live) | 58-55 | +8.74 (+0.14) | +7.7% | +31.8% / -15.9% | 77.5% / 22.5% | -0.10 on 102 |
| NBA B from 11/24 19:00Z (live, 0.25u) | 25-23 | -2.17 (+0.69) | -4.5% | +19.1% / -28.1% | 39.1% / 60.9% | -0.03 on 29 |
| Games 12/14 to 12/20 | 58-47 | +6.01 (-0.23) | +5.7% | | | -0.73 on 80 |

Sport x grade slices with 50+ graded:

| Slice | Record | Units 1u | ROI | Halves ROI | Chance this bad / this good | Rule outcome |
|---|---|---|---|---|---|---|
| Soccer A | 75-70 | +13.34 | +9.2% | +34.2% / -15.5% | 82.7% / 17.3% | live, keep. 145 graded; second half -15.5% |
| NBA watch | 55-65 | -12.07 | -10.1% | -28.4% / +8.3% | 16.2% / 83.8% | not bet, keep. 120 graded, nowhere near promote |
| CFB A | 57-57 | -4.47 | -3.9% | -20.4% / +12.6% | 35.1% / 64.9% | not bet, keep |
| **NBA B** | 57-51 | +0.70 | +0.6% | -3.7% / +5.0% | 53.6% / 46.4% | live 0.25u. **Re-read due (108 graded): meets neither line; Sean's call** |
| NFL A | 48-54 | -7.48 | -7.3% | -23.1% / +8.5% | 28.6% / 71.4% | not bet, keep. First read past 100: nowhere near promote |
| NHL A | 40-57 | -19.82 | -20.4% | -28.4% / -12.7% | 2.6% / 97.4% | not bet. Still meets the 50+ demote numbers (9-5 this week); flagged for Sean, no change |
| NBA A | 44-52 | -7.17 | -7.5% | -0.6% / -14.4% | 24.7% / 75.3% | not bet, keep |

**NBA grade B re-read (set for 100 graded flags on 11/24).** 57-51, +0.70u at 1u, +0.6% on 108. The promote line needs a 10% or smaller
chance of a result this good and both halves positive; it reads 46.4% with the first half at -3.7%, so it would not go live today. The demote
line needs 5% or less this bad with both halves negative; it reads 53.6%, so nothing forces it off either. It went 4-9 this week (-6.09u at
1u) and is 25-23, -4.5% at 1u since going live (+0.69u at the size bet). It stays live at 0.25u until Sean says otherwise.

Rule outcome for the flags: **no change.** No sport x grade slice meets the promote line (Soccer A, NBA watch, CFB A, NBA B and NFL A have
100+). Grade B pooled across sports (196 graded, a 4.4% chance this good, both halves positive) again meets the promote numbers, but the 11/24
rule promotes sport x grade slices only, so it stays flagged for Sean. Grade A pooled (573 graded, 10.2% this bad) no longer meets the demote
numbers it met on 12/14 (3.3%). CBB A is small and poor (6-13, -44.3%, 1.5% this bad on 19): it meets the review numbers, as it already did on
12/14 without being listed. It is not bet and had no new flags.

**Vs Pinnacle's no-vig close.** Pinnacle game-line closes come from data/state/closes.jsonl.gz (built from data/<sport>/ticks and ticks5,
venue Pinnacle): the two sides at the flag's line devigged multiplicatively from the last Pinnacle quote of each before the start;
CLV = 100 x (Pinnacle fair - Polymarket price). Matched on the flag's event_id and our schedule's team names, as 12/14. 500 of 889 scored; not
scored: 247 no Pinnacle quote at the flag's line, 92 no event id, 50 soccer three-way or no side.

| Slice | Scored | CLV vs Pinnacle close (z) |
|---|---|---|
| Pinnacle quote at that line within 60 minutes of the start (the close) | 391 | -0.44 (z -2.60) |
| of which moneyline / spread / total | 299 / 43 / 49 | -0.37 / -1.00 / -0.33 |
| of which grade A / B / watch | 235 / 78 / 78 | -0.08 / -0.93 / -1.01 |
| of which NBA / NHL / NFL / CFB / CBB | 202 / 91 / 47 / 28 / 11 | -0.78 / +0.02 / -0.18 / -0.18 / -0.04 |
| of which NBA grade B | 57 | -0.86 (z -1.60) |
| Games 12/14 to 12/20 | 54 | -1.03 (z -1.73) |
| Same 248 flags with a Polymarket CLV too: Pinnacle vs Polymarket | 248 | -0.20 vs -0.07 |
| Any last quote at that line (includes lines Pinnacle had moved off) | 500 | -0.85 (z -5.72) |

**System bets with sharps on the same side vs against** (data/state/sys_sharp_tags.jsonl joined to fills.jsonl by fill_id; 360 of 365 tags
found, 62 open or void):

| Sharps on the system bet | Record | Units | ROI as logged | Flat 0.25u ROI | CLV |
|---|---|---|---|---|---|
| With only | 58-57 | -4.68 | -10.5% | -7.3% | -1.56 on 109 |
| Against only | 63-50 | +1.35 | +3.4% | -0.7% | -3.40 on 109 |
| Both sides | 35-34-1 | -5.79 | -22.3% | -13.4% | -1.07 on 70 |

Sharps on the same side still have not helped system bets (298 graded), for the fourth straight read. The gap narrowed this week: with-only
went 14-14 and against-only 6-8, and at a flat stake the against-only bets are about even rather than ahead.

## Changes

1. **nba_momentum review note replaced** (sharp/systems.py REVIEW_1221): it meets the demote-to-paper line again (68-90, flat -17.0% on 158,
   1.4%, both halves negative). Already paper, so no status change. The 12/7 flags on cfb_road_dog_low_total and cfb_homefav_7510_under stand.
2. **docs/calendar.md:** the NBA sharp B re-read is marked read, waiting on Sean.
3. Nothing demoted or promoted. No rule line was changed.

## For Sean to decide

- **NBA grade B sharp flags (live 0.25u):** keep or move to paper. +0.6% on 108; meets neither line.
- **steam_rev and steam bet-back:** both meet the demote numbers after the Kalshi fee. Neither is bet. Keep logging, or stop.
- Carried over, not bet: Polymarket NHL A (demote numbers, 2.6%); grade B pooled across sports (promote numbers, but the rule is sport x
  grade); notable moves (3,308 settled, no price to test); the steam_rev spread grading fault (180 disagreements).

## Worth watching

- wind1014_1h (16-4, 0.5% this good) and wind1014 (20-7, 1.2%) went 6-0 this week and are the strongest live records; still 20 and 27 graded.
- Soccer A sharp flags (live): second half -15.5%; the live soccer A / B slice is +7.7% on 113 at 1u but only +0.14u sized.
- xch_homedog_fade: 148-56, flat +2.5% on 204, the largest live sample; second half -4.0%.
- nfl_road_dog_7510 (paper): 3-7, 10.8% this bad; the review line reads from 15.
- Tennis main draw: 30-14, +2.06u on 44, a long way from the 300 needed for its first read.
- Pinnacle's close keeps disagreeing with the flags: -0.44 on 391 (z -2.60), and -1.03 on this week's 54. Information only.
