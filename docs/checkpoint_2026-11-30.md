# Weekly checkpoint, 2026-11-30 (Monday)

Rules applied: docs/checkpoint_rules_2026-11-02.md, including the 11/2 amendment (watch signals that are not bet are not retired before
300+ settled; Sean decides) and the 11/24 amendment (profit only: CLV never decides). Unchanged during this read. Graded through Sunday 11/29
(games starting before 2026-11-30 05:00 UTC). Records are cumulative from the start of each log.

Method. "Chance at break-even" = the share of 20,000 simulations (4,000 for the sharp flags) in which every bet wins at its price-implied
probability (1 / decimal price; Kalshi bets at the ask, plus the taker fee where stated) and the simulated units come out at or below
(this bad) or at or above (this good) the actual units. Halves = ROI on the first and second half of the graded bets in start order.
Every script used here reproduces the 11/23 tables when cut at 2026-11-23 05:00 UTC (systems exactly; steam_rev exactly; snapshot signals
exactly; move tape within a few late-settled rows; Pinnacle-close sharp CLV within a few rows, see that section).

## Systems (paper fills, data/state/fills.jsonl)

Units = stake x (decimal - 1) on wins, -stake on losses. ROI = units / staked. ROI z = mean return per unit staked / its standard error.
CLV = 100 x (fair_at_close - implied), fills with a recorded close and not late; information only under the 11/24 amendment. Voided fills
(trigger lapsed, or graded void) excluded. Open = logged, not yet graded. Tier now = sharp/systems.py EVIDENCE today (the 11/24 and 11/25
moves, Sean's).

| Rule | Tier now | Record | Units | ROI (z) | Halves ROI | Chance at break-even: this bad / this good | CLV (info only) | Open | Rule outcome |
|---|---|---|---|---|---|---|---|---|---|
| xch_homedog_fade | C | 104-39 | +1.84 | +3.3% (z +0.43) | +3.1% / +3.5% | 71.5% / 28.5% | -0.36 on 143 | 0 | keep. Already live (tier C), so the paper-to-live line does not apply; a 72% chance of a result this bad, nowhere near retire |
| nba_momentum | retired | 18-40 | -11.79 | -40.7% (z -3.27) | -33.7% / -47.6% | 0.1% / 100.0% | -1.49 on 58 | 0 | retired 11/9 |
| cfb_day_over | paper | 17-20 | -2.63 | -16.7% (z -0.66) | -57.0% / +37.1% | 16.1% / 83.9% | -3.21 on 37 | 1 | keep (16%) |
| cfb_road_dog_low_total | B | 14-22 | -2.31 | -14.5% (z -1.49) | -1.6% / -31.0% | 20.1% / 79.9% | -3.58 on 31 | 0 | keep (20%) |
| nba_ats_hot_home | paper | 15-12 | +0.89 | +8.4% (z +0.30) | +16.5% / -4.7% | 64.7% / 35.3% | -1.59 on 26 | 1 | keep |
| nhl_early_home_fav_qual | B | 13-13 | -2.12 | -17.0% (z -1.03) | -5.1% / -29.9% | 15.3% / 84.7% | -1.24 on 26 | 0 | keep (15% chance at break-even; review is 10%) |
| cfb_wind14 | A | 16-9 | +9.12 | +50.0% (z +1.39) | +66.5% / +18.3% | 98.9% / 1.1% | -0.69 on 25 | 0 | keep. A 1.1% chance of a result this good, but 25 graded (promote reads at 100) |
| wind1014 | A | 14-4 | +5.05 | +37.4% (z +2.64) | +52.4% / +7.3% | 92.4% / 7.6% | +1.14 on 16 | 0 | keep |
| nhl_loss_streak_over | paper | 6-11 | -2.97 | -40.9% (z -1.48) | -75.9% / +2.1% | 5.1% / 94.9% | -7.43 on 17 | 0 | **review**: 15+ graded with a 5.1% chance of a result this bad at break-even (line: 10% or less). Flagged on the page, no change. Retire needs 25+ graded and 1% or less |
| nba_roadtrip_over | paper | 7-10 | -1.19 | -21.5% (z -0.90) | -11.3% / -36.4% | 16.3% / 83.9% | -7.03 on 16 | 0 | keep (16%) |
| nba_under_good_home_over | A | 10-5 | +1.99 | +27.4% (z +1.21) | +39.4% / +16.2% | 83.0% / 17.1% | +0.67 on 13 | 1 | keep |
| cbb_under_good_over_drop | B | 10-4 | +1.20 | +24.1% (z +1.54) | +0.7% / +67.5% | 78.4% / 21.6% | -0.11 on 13 | 0 | keep |
| wind1014_1h | B | 10-3 | +2.79 | +50.7% (z +2.10) | +63.5% / +35.4% | 96.0% / 4.0% | -0.55 on 13 | 0 | keep |
| cfb_homefav_7510_under | C | 5-8 | -1.38 | -24.0% (z -0.94) | -4.0% / -45.8% | 18.8% / 81.4% | -2.16 on 13 | 2 | keep (13 graded, under the 15 needed for review). 11/24 calendar item: no profit line met |
| nba_bigfav_over | paper | 6-6 | +0.11 | +2.0% (z -0.09) | +29.8% / -35.1% | 50.7% / 49.4% | -1.26 on 12 | 0 | keep |
| vrest8_1h | B | 5-6 | -0.56 | -11.2% (z -0.35) | +18.8% / -41.1% | 39.1% / 61.0% | -1.03 on 11 | 1 | keep |
| nhl_skid_fade_road | paper | 9-2 | +3.61 | +76.0% (z +2.09) | +135.7% / +9.6% | 98.4% / 1.6% | -2.17 on 11 | 0 | keep (paper, WATCH re-read at 25 graded paper bets since 11/24: 2 so far) |
| bounce15_1h | B | 3-7 | -2.20 | -48.8% (z -1.58) | -62.6% / -31.6% | 4.8% / 95.3% | -1.09 on 9 | 0 | keep (10 graded; a 4.8% chance this bad, review reads from 15) |
| nhl_pl_dog_bigml | A | 4-5 | -0.64 | -16.1% (z -0.42) | -54.5% / +22.4% | 33.7% / 66.5% | -1.91 on 9 | 2 | keep |
| cfb_road_streak_dog | B | 5-4 | -0.01 | -0.3% (z +0.15) | -52.1% / +45.7% | 51.6% / 48.6% | -5.46 on 6 | 0 | keep |
| nfl_fade_fav_bye | paper | 5-4 | +0.10 | +2.8% (z +0.45) | -3.3% / +11.0% | 54.5% / 45.7% | -3.67 on 8 | 7 | keep |
| nhl_pl_fav_strong_opp | A | 3-5 | -0.07 | -1.7% (z +0.10) | -13.8% / +12.0% | 53.1% / 48.1% | -1.60 on 8 | 0 | keep |
| nba_badteams_under | paper | 6-2 | +1.19 | +39.6% (z +1.33) | +36.5% / +46.0% | 83.7% / 16.9% | +1.69 on 8 | 0 | keep |
| nba_1h_under_hot_over | B | 5-1 | +1.53 | +55.6% (z +1.84) | +27.3% / +89.5% | 95.7% / 6.0% | +0.35 on 6 | 0 | keep |
| nfl_road_dog_7510 | paper | 2-4 | -1.04 | -41.6% (z -0.85) | -35.3% / -51.0% | 22.1% / 79.3% | -1.92 on 6 | 1 | keep |
| nhl_bounce_home_ml | paper | 2-4 | -1.32 | -44.0% (z -1.24) | -100.0% / +12.1% | 14.1% / 87.4% | -3.23 on 6 | 1 | keep (paper, WATCH re-read at 25: 0 so far) |
| nfl_home_dog_7510 | C | 0-4 | -2.00 | -100.0% (z +0.00) | -100.0% / -100.0% | 4.6% / 100.0% | -5.21 on 4 | 0 | keep (4 graded). 11/24 calendar item: no profit line met |
| awfuldog | A | 0-4 | -2.00 | -100.0% (z +0.00) | -100.0% / -100.0% | 5.5% / 100.0% | -1.29 on 3 | 0 | keep (4 graded) |
| nba_under_good_home_over_small | A | 1-2 | -0.52 | -51.9% (z -0.56) | -100.0% / -3.7% | 23.9% / 88.6% | -2.45 on 3 | 0 | keep |
| nhl_pl_fav_gap | A | 0-1 | -0.50 | -100.0% (z +0.00) | - / -100.0% | 66.5% / 100.0% | -1.64 on 1 | 0 | keep |
| **All** | | 315-261 | -5.84 | -2.2% (z -1.00) | -1.1% / -3.9% | 28.5% / 71.5% | -1.63 on 558 | 17 | |

Retire (50+ graded at 5% or less with both halves negative, or 25+ at 1% or less): none. The closest at 25+ are nhl_early_home_fav_qual
(15.3%), cfb_day_over (16.1%) and cfb_road_dog_low_total (20.1%), all far from 1%.
Review (15+ graded at 10% or less): **nhl_loss_streak_over** (17 graded, 6-11, -40.9%, 5.1%). Flagged on the page, no change.
Promote, paper to live (100+ graded at 10% or less this good, both halves positive): no paper rule has 100 graded.
11/24 calendar items: cfb_homefav_7510_under (5-8, -24.0% on 13) and nfl_home_dog_7510 (0-4 on 4) meet no profit line; both stay tier C.

## steam_rev (paper, data/kalshi/steam_rev_paper.jsonl, graded on Kalshi settlement)

Logging resumed 11/24 (retirement undone). 1u to risk at the logged ask. CLV = 100 x (Kalshi close mid on the bet side - entry price), from
data/state/closes.jsonl.gz (information only). Recorded = flow_live's grading (matches data/state/flow_live.json steam.record: n 934, won 456,
units -38.32; -38.33 here before per-bet rounding). Corrected = graded on the side's own outcome in closes.jsonl (the spread grading fault
found 11/23 is still in sharp/flow_live.py; 110 graded bets now disagree, up from 82). 36 logged bets are open.

| Slice | Record | Units | ROI | Halves ROI | Chance at break-even: this bad | CLV vs Kalshi close (z) | Rule outcome |
|---|---|---|---|---|---|---|---|
| **All, recorded** | 456-478 | -38.33 | -4.1% | -0.1% / -8.1% | 11.8% | -0.74 on 930 (z -4.35) | keep. **Near the retire line**: both halves are now negative; the chance (11.8%) is above the 5% line |
| All, corrected | 460-474 | -39.30 | -4.2% | -1.9% / -6.5% | 11.3% | same | same reading |
| Moneyline (recorded / corrected) | 156-149 / 154-151 | +3.07 / -4.13 | +1.0% / -1.4% | | 57.5% / 43.5% | -1.21 on 302 (z -3.17) | |
| Spread (recorded / corrected) | 140-160 / 146-154 | -20.05 / -13.81 | -6.7% / -4.6% | | 12.4% / 21.8% | -0.13 on 300 (z -0.45) | |
| Total | 160-169 | -21.35 | -6.5% | +5.6% / -18.5% | 11.9% | -0.87 on 328 (z -4.41) | |
| Steam 5+ pts (recorded / corrected) | 85-76 / 82-79 | -3.79 / -8.45 | -2.4% / -5.2% | | 38.3% / 24.9% | -0.63 on 160 | |
| Games 11/23 to 11/29 (recorded / corrected) | 91-118 / 89-120 | -22.44 / -27.24 | -10.7% / -13.0% | | 6.9% / 3.7% | -1.85 on 208 (z -3.71) | one week, not a reason on its own |

## Tennis first-set favourites (tier C, data/tennis/fs_graded.json, matches tennis_watch.json record)

| Rule | Graded | Record | Units (1u) | ROI (z) | CLV | Rule outcome |
|---|---|---|---|---|---|---|
| tennis_fs_fav | 50 | 34-16 | +3.01 | +6.0% (z 0.57) | none scored | keep (first read at 300; early retire only at 100+). No new matches since 11/23 |

## Watch signals (not bet)

### Snapshot signals (sharp/signal_grade.py, data/research/signal_log.jsonl; CLV = Pinnacle no-vig from first seen to the start)

W-L at the snapshot line against final scores; CLV only where recorded. ROI only on moneylines where the snapshot logged a Kalshi ask.
Promote line (watch to sized paper): 150+ graded, a 10% or smaller chance of a result this good at break-even after fees, both halves positive.

| Signal | W-L-P | CLV (z), info only | Priced moneylines at the ask | Rule outcome |
|---|---|---|---|---|
| Kalshi 4+ movers (kmove) | 1140-907 | +0.58 on 387 (z 4.86) | 578 at +0.2% (halves -2.8% / +3.2%); after the taker fee -2.8% (-5.5% / -0.0%), 73.5% chance at break-even | keep, watch. Not near the promote line |
| Steam bet-back (back) | 548-561 | +0.27 on 220 (z 1.95) | 399 at -7.2% (-3.9% / -10.5%) | keep |
| Big vs small money (big) | 439-478 | +0.15 on 468 (z 2.13) | none logged | keep |
| Sharp move snapshot (move) | 399-342-11 | +0.00 on 594 (z 0.06) | none logged | keep |
| All snapshot signals | 2526-2288-11 | +0.21 on 1,669 (z 4.50) | 977 at -2.8% | |

### Move tape (data/state/moves.jsonl.gz, settled rows with clv_pts)

Notable = origin Pinnacle, or Kalshi big_n > 0 with big_net > 0. The tape logs no price taken, so there is no ROI to test (W-L only).

| Slice | Settled | W-L | CLV (z), info only | Rule outcome |
|---|---|---|---|---|
| **Notable moves** | 2,027 | 1021-1006 | -0.47 (z -8.14) | not bet; past 300 settled, so the call is Sean's (flagged since 11/9). No profit test possible without a price |
| Notable, Pinnacle origin | 1,623 | 825-798 | -0.34 (z -5.60) | |
| Notable, Kalshi big money | 404 | 196-208 | -0.99 (z -6.47) | |
| All settled moves | 6,178 | 3210-2968 | -0.66 (z -13.37) | |
| Exchange-led, Pinnacle followed | 686 | 359-327 | +0.40 (z 3.03) | not a defined signal |
| Exchange-led, Pinnacle did not follow | 3,869 | 2026-1843 | -0.98 (z -13.98) | |

## Polymarket sharp accounts (568 graded flags)

data/state/sharp_paper.jsonl. 1u = 1 unit to risk at the Polymarket price; sized = the units the board tracked (soccer grade A / B live from
11/21, NBA grade B live at 0.25u from 11/24 19:00Z; the rest paper since 11/10). CLV vs Polymarket's close as logged (information only).
19 flags open.

| Slice | Record | Units 1u (sized) | ROI 1u | Halves ROI | Chance at break-even: this bad / this good | CLV vs Polymarket close (z) |
|---|---|---|---|---|---|---|
| **All** | 274-294 | -18.79 (-12.89) | -3.3% | -16.6% / +10.0% | 25.3% / 74.8% | -0.25 on 414 (z -1.13) |
| Grade A | 183-205 | -23.49 (-12.64) | -6.1% | -23.9% / +11.8% | 14.3% / 85.7% | -0.06 on 293 |
| Grade B | 68-51 | +20.77 (+1.84) | +17.5% | +11.9% / +22.9% | 95.5% / 4.5% | -0.87 on 87 (z -1.27) |
| Watch | 23-38 | -16.07 (-2.09) | -26.3% | -45.2% / -8.1% | 2.9% / 97.2% | -0.32 on 34 |
| Moneyline | 127-123 | +7.35 | +2.9% | | | -0.03 on 149 |
| Spread | 80-84 | -8.30 | -5.1% | | | -0.27 on 145 |
| Total | 67-87 | -17.84 | -11.6% | | 7.5% / 92.4% | -0.51 on 120 |
| NBA | 96-104 | -11.50 | -5.8% | | | -0.52 on 119 |
| CFB | 60-60 | +1.84 | +1.5% | | | -0.11 on 99 |
| NFL | 30-40 | -12.88 | -18.4% | | 11.3% / 88.7% | +0.70 on 51 (z 2.27) |
| NHL | 20-37 | -17.38 | -30.5% | | 1.1% / 98.9% | -0.12 on 55 |
| CBB | 15-16 | -3.22 | -10.4% | | | -3.17 on 16 |
| Soccer (EPL, UCL, MLS, Bundesliga; all A / B) | 53-37 | +24.35 (+5.55) | +27.1% | +12.4% / +41.8% | 96.7% / 3.3% | -0.14 on 74 |
| Soccer A / B from 11/21 (live) | 29-18 | +18.64 (+3.25) | +39.7% | | | -0.02 on 40 |
| NBA B from 11/24 19:00Z (live, 0.25u) | 5-5 | +0.72 (+0.22) | +7.2% | | | +0.52 on 6 |
| Games 11/23 to 11/29 | 78-81 | +7.22 (+3.74) | +4.5% | | | +0.03 on 120 |

Sport x grade slices with 50+ graded:

| Slice | Record | Units 1u | ROI | Halves ROI | Chance this bad / this good | Rule outcome |
|---|---|---|---|---|---|---|
| CFB A | 51-56 | -8.80 | -8.2% | -21.9% / +5.2% | 18.9% / 81.1% | paper, keep |
| NBA A | 36-33 | +0.97 | +1.4% | -18.8% / +21.1% | 54.7% / 45.3% | paper, keep |
| NBA B | 37-33 | +3.59 | +5.1% | -13.3% / +23.5% | 65.2% / 34.7% | live 0.25u; re-read at 100 graded (70 now) |
| NBA watch | 23-38 | -16.07 | -26.3% | -45.2% / -8.1% | 2.9% / 97.2% | paper. Numbers meet the 50+ retire line, but the slice is not bet: flagged for Sean, no change |
| NFL A | 23-39 | -17.28 | -27.9% | -59.8% / +4.0% | 4.4% / 95.6% | paper, keep (second half positive) |
| NHL A | 19-34 | -17.23 | -32.5% | -43.0% / -22.4% | 0.7% / 99.3% | paper. Numbers meet both retire lines, but the slice is not bet: flagged for Sean, no change |

Rule outcome for the flags: **no change.** No sport x grade slice meets the promote line (100+ graded). Grade B pooled across sports
(119 graded, 4.5% chance this good, both halves positive) meets the numbers of the promote line, but the 11/24 rule promotes sport x grade
slices only, so it is flagged for Sean. The live slices (soccer A / B, NBA B) are nowhere near a retire line.

**Vs Pinnacle's no-vig close** (closes.jsonl.gz Pinnacle rows; the two sides at the flag's line devigged multiplicatively from the last Pinnacle
quote of each before the start; CLV = 100 x (Pinnacle fair - Polymarket price)). Matched on the flag's own event_id and our schedule's team
names, which leaves a few more flags unmatched than the 11/23 read (cut at 11/23 this method scores 220 of 409 vs 227 then; -0.42 on 167 at
the close vs -0.51 on 174). 308 of 568 scored; not scored: 169 no Pinnacle quote at the flag's line, 62 no event id, 29 soccer three-way or no side.

| Slice | Scored | CLV vs Pinnacle close (z) |
|---|---|---|
| Pinnacle quote at that line within 60 minutes of the start (the close) | 237 | -0.43 (z -2.19) |
| of which moneyline / spread / total | 170 / 31 / 36 | -0.26 / -0.98 / -0.78 |
| of which grade A / B / watch | 149 / 47 / 41 | -0.15 / -0.49 / -1.37 |
| of which NBA / NHL / NFL / CFB | 121 / 50 / 24 / 28 | -0.83 / +0.02 / +0.50 / -0.18 |
| Games 11/23 to 11/29 | 70 | -0.45 (z -1.27) |
| Same 153 flags with a Polymarket CLV too: Pinnacle vs Polymarket | 153 | -0.26 vs -0.11 |
| Any last quote at that line (includes lines Pinnacle had moved off) | 308 | -0.92 (z -5.26) |

**System bets with sharps on the same side vs against** (data/state/sys_sharp_tags.jsonl joined to fills.jsonl by fill_id; 212 of 217 tags
found, 29 open or void; no new tags since the 11/23 read):

| Sharps on the system bet | Record | Units | ROI | CLV |
|---|---|---|---|---|
| With only | 31-36 | -5.29 | -16.3% | -1.38 on 62 |
| Against only | 44-31 | +2.64 | +8.7% | -2.86 on 72 |
| Both sides | 17-24 | -6.51 | -34.7% | -0.99 on 41 |

Sharps on the same side still have not helped system bets (183 graded).

## Changes

1. **nhl_loss_streak_over flagged for review** (11/24 review line: 17 graded, 6-11, -2.97u, -40.9%, a 5.1% chance of a result this bad at
   break-even). sharp/systems.py REVIEW_1130 adds a REVIEW note to its paper_why (shown on the page) and EVIDENCE review. No status change; it
   stays paper.
2. Nothing retired or promoted. No rule line was changed.
3. Not changed, for Sean: notable moves (past 300, not bet); Polymarket NHL A and NBA watch flags (meet the retire numbers, not bet); grade B
   flags pooled across sports (meet the promote numbers, but the rule is sport x grade); the steam_rev spread grading fault (110 disagreements).

## Worth watching

- steam_rev: both halves now negative (-0.1% / -8.1%), 11.8% chance at break-even; a 5% reading would retire it. -10.7% in the week since
  logging resumed.
- nhl_loss_streak_over: in review. Retire at 25+ graded needs a 1% chance.
- cfb_wind14 (16-9, +50.0%, 1.1% chance this good) and wind1014 (14-4, +37.4%, 7.6%) are the strongest live records; small samples.
- Polymarket grade B: +17.5% on 119 across sports while CLV is negative on both yardsticks (-0.87 Polymarket, -0.49 Pinnacle). NHL A flags
  -32.5% on 53 with both halves negative.
- Soccer sharp flags: +27.1% on 90 (A / B), live since 11/21 at +39.7% on 47.
- 12/8: Kalshi-move-against re-read (docs/decisions_2026-11-24.md calendar).
