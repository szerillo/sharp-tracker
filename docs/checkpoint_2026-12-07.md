# Weekly checkpoint, 2026-12-07 (Monday)

Rules applied: docs/checkpoint_rules_2026-11-02.md, including the 11/2 amendment (watch signals that are not bet are not retired before
300+ settled; Sean decides), the 11/24 amendment (profit only: CLV never decides) and the 12/2 amendment (no KILL: the retire line reads as
DEMOTE TO PAPER; decisions on the full sample, fee-inclusive, flat 0.25u; no rule or status change without Sean). Unchanged during this read.
Graded through Sunday 12/6 (games starting before 2026-12-07 05:00 UTC). Records are cumulative from the start of each log; "Week" = games
11/30 to 12/6.

Method. Same as 11/30. "Chance at break-even" = the share of 20,000 simulations (4,000 for the sharp flags) in which every bet wins at its
price-implied probability (1 / decimal price; Kalshi at the ask, plus the taker fee where stated) and the simulated units come out at or below
(this bad) or at or above (this good) the actual units. Halves = ROI on the first and second half of the graded bets in start order. Each
script was first cut at 2026-11-30 05:00 UTC and reproduces the 11/30 tables (systems, steam_rev, sharp flags, Pinnacle-close CLV and the
system/sharp join exactly; snapshot signals and the move tape within a few late-settled rows).

**New this week: the flat 0.25u basis.** The 12/2 amendment decides on flat 0.25u, so the systems table now shows two views. Units and ROI
"as logged" use each fill's own stake (0.5u before the 11/25 re-tier, 0.25u after for most rules), as in earlier checkpoints. The deciding
columns (flat ROI, flat halves, flat chance) re-stake every graded bet at 0.25u. The two differ wherever a rule's stake changed mid-sample,
and it moves three review calls this week (below). Fills are graded at the logged price (Kalshi fills are logged at the ticket cost).

## Systems (paper fills, data/state/fills.jsonl)

Units = stake x (decimal - 1) on wins, -stake on losses. ROI z = mean return per unit staked / its standard error (the same on both bases).
CLV = 100 x (fair_at_close - implied), fills with a recorded close and not late; information only. Voided fills excluded. Open = logged, not
yet graded. Tier now = sharp/systems.py EVIDENCE today (nba_momentum logs again on paper since 12/2, Sean).

| Rule | Tier now | Record | Units as logged | ROI as logged | Flat 0.25u ROI (z) | Flat halves ROI | Flat chance at break-even: this bad / this good | CLV (info only) | Week W-L, units | Open | Rule outcome |
|---|---|---|---|---|---|---|---|---|---|---|---|
| xch_homedog_fade | C | 119-48 | +1.20 | +1.9% | +0.4% (z +0.08) | +5.4% / -4.5% | 53.3% / 46.7% | -0.43 on 167 | 15-9, -0.64 | 0 | keep. Live tier C; 167 graded, flat +0.4%, a 53% chance this bad. Second half negative (-4.5%) but nowhere near the demote line |
| nba_momentum | paper | 25-44 | -10.55 | -33.2% | -27.0% (z -2.13) | -40.0% / -14.3% | 1.4% / 98.6% | -1.42 on 69 | 7-4, +1.24 | 0 | keep on paper. Meets the 50+ demote-to-paper line (1.4%, both halves negative) and is already paper (12/2). 7-4 since it resumed |
| cfb_day_over | paper | 17-21 | -2.88 | -18.0% | -13.0% (z -0.81) | -49.3% / +23.4% | 23.7% / 76.3% | -3.25 on 38 | 0-1, -0.25 | 0 | keep (24%) |
| cfb_road_dog_low_total | B | 14-22 | -2.31 | -14.5% | -24.0% (z -1.49) | -1.6% / -46.3% | 8.1% / 91.9% | -3.58 on 31 | 0-0, +0.00 | 0 | **review** (new): 36 graded, an 8.1% chance this bad on flat 0.25u (line 10%). Flag only; demote needs 25+ at 1% or 50+ at 5% |
| nba_ats_hot_home | paper | 16-15 | +0.39 | +3.4% | -1.7% (z -0.09) | +13.7% / -16.0% | 43.5% / 56.5% | -1.98 on 30 | 1-3, -0.50 | 0 | keep |
| nhl_early_home_fav_qual | B | 13-13 | -2.12 | -17.0% | -17.3% (z -1.03) | -5.1% / -29.4% | 14.3% / 85.7% | -1.24 on 26 | 0-0, +0.00 | 0 | keep (14%) |
| cfb_wind14 | A | 16-9 | +9.12 | +50.0% | +27.1% (z +1.39) | +66.5% / -9.1% | 93.0% / 7.0% | -0.69 on 25 | 0-0, +0.00 | 0 | keep. A 7.0% chance this good on flat (1.0% on logged stakes); promote reads at 100 |
| wind1014 | A | 16-5 | +5.27 | +37.0% | +49.1% (z +2.63) | +37.2% / +59.9% | 98.6% / 1.4% | +1.19 on 19 | 2-1, +0.22 | 1 | keep (1.4% chance this good, 21 graded) |
| nhl_loss_streak_over | paper | 9-12 | -2.54 | -30.8% | -18.8% (z -0.89) | -62.2% / +20.6% | 18.6% / 81.4% | -6.74 on 21 | 3-1, +0.43 | 2 | keep; **11/30 review flag cleared**: 18.6% on flat 0.25u (9.4% on logged stakes) |
| nba_roadtrip_over | paper | 10-11 | -0.68 | -10.4% | -7.6% (z -0.35) | +14.8% / -27.9% | 37.4% / 62.6% | -6.26 on 20 | 3-1, +0.51 | 0 | keep |
| nba_under_good_home_over | A | 12-5 | +2.51 | +32.3% | +38.3% (z +1.72) | +45.8% / +31.7% | 93.0% / 7.0% | +0.83 on 15 | 2-0, +0.52 | 0 | keep |
| cbb_under_good_over_drop | B | 12-5 | +1.46 | +25.4% | +36.8% (z +1.66) | +18.7% / +52.8% | 92.5% / 7.5% | -0.31 on 16 | 2-1, +0.26 | 0 | keep |
| wind1014_1h | B | 13-3 | +3.47 | +55.6% | +57.6% (z +2.94) | +46.2% / +69.0% | 98.9% / 1.1% | -0.24 on 16 | 3-0, +0.68 | 0 | keep (1.1% chance this good, 16 graded) |
| cfb_homefav_7510_under | C | 5-10 | -1.88 | -30.1% | -35.5% (z -1.45) | +11.5% / -76.5% | 6.5% / 93.5% | -1.43 on 15 | 0-2, -0.50 | 0 | **review** (new): 15 graded, a 6.5% chance this bad on flat 0.25u. Flag only |
| nba_bigfav_over | paper | 7-7 | +0.10 | +1.8% | -2.5% (z -0.09) | +11.3% / -16.2% | 45.5% / 54.6% | -0.86 on 14 | 1-1, -0.00 | 0 | keep |
| nhl_skid_fade_road | paper | 10-4 | +3.42 | +62.2% | +44.9% (z +1.54) | +100.4% / -10.5% | 95.5% / 4.5% | -2.47 on 14 | 1-2, -0.18 | 0 | keep (paper, WATCH re-read at 25 graded paper bets since 11/24: 5 so far) |
| vrest8_1h | B | 5-8 | -1.06 | -19.2% | -24.5% (z -0.89) | -1.0% / -44.6% | 23.4% / 76.6% | -1.50 on 13 | 0-2, -0.50 | 3 | keep (13 graded) |
| nhl_pl_dog_bigml | A | 5-7 | -0.90 | -19.0% | -19.3% (z -0.67) | -38.2% / -0.3% | 27.6% / 72.6% | -2.57 on 12 | 1-2, -0.26 | 0 | keep |
| nfl_fade_fav_bye | paper | 7-5 | +0.13 | +3.0% | +13.6% (z +0.45) | -35.6% / +62.8% | 68.2% / 31.8% | -9.04 on 11 | 2-1, +0.03 | 5 | keep |
| bounce15_1h | B | 3-8 | -2.45 | -51.5% | -49.6% (z -1.91) | -62.6% / -38.8% | 2.6% / 97.5% | -0.85 on 10 | 0-1, -0.25 | 0 | keep (11 graded; 2.6% this bad, review reads from 15) |
| nhl_bounce_home_ml | paper | 6-4 | -0.63 | -15.7% | +1.3% (z +0.05) | -32.8% / +35.3% | 52.1% / 48.1% | -3.04 on 10 | 4-0, +0.69 | 1 | keep (paper, WATCH re-read at 25: 4 so far) |
| cfb_road_streak_dog | B | 5-4 | -0.01 | -0.3% | +5.1% (z +0.15) | -52.1% / +50.9% | 63.7% / 36.5% | -5.46 on 6 | 0-0, +0.00 | 0 | keep |
| nba_badteams_under | paper | 7-2 | +1.42 | +43.7% | +46.8% (z +1.68) | +36.5% / +55.1% | 90.3% / 10.0% | +1.62 on 9 | 1-0, +0.23 | 0 | keep |
| nhl_pl_fav_strong_opp | A | 3-5 | -0.07 | -1.7% | +5.4% (z +0.10) | -13.8% / +24.6% | 56.5% / 44.7% | -1.60 on 8 | 0-0, +0.00 | 0 | keep |
| nfl_road_dog_7510 | paper | 2-5 | -1.29 | -46.9% | -44.2% (z -1.23) | -35.3% / -51.0% | 19.0% / 82.3% | -5.88 on 7 | 0-1, -0.25 | 0 | keep |
| nba_1h_under_hot_over | B | 5-1 | +1.53 | +55.6% | +58.5% (z +1.84) | +27.3% / +89.7% | 98.0% / 3.8% | +0.35 on 6 | 0-0, +0.00 | 0 | keep |
| nfl_home_dog_7510 | C | 0-4 | -2.00 | -100.0% | -100.0% (z +0.00) | -100.0% / -100.0% | 4.8% / 100.0% | -5.21 on 4 | 0-0, +0.00 | 1 | keep (4 graded) |
| awfuldog | A | 0-4 | -2.00 | -100.0% | -100.0% (z +0.00) | -100.0% / -100.0% | 5.6% / 100.0% | -1.29 on 3 | 0-0, +0.00 | 0 | keep (4 graded) |
| nba_under_good_home_over_small | A | 1-2 | -0.52 | -51.9% | -35.8% (z -0.56) | -100.0% / -3.7% | 24.0% / 88.5% | -2.45 on 3 | 0-0, +0.00 | 0 | keep |
| nhl_pl_fav_gap | A | 0-1 | -0.50 | -100.0% | -100.0% (z +0.00) | -% / -100.0% | 67.2% / 100.0% | -1.64 on 1 | 0-0, +0.00 | 0 | keep |
| **All** | | 363-294 | -4.37 | -1.6% | -2.4% (z -0.68) | -7.7% / +2.8% | 24.7% / 75.3% | -1.74 on 639 | 48-33, +1.47 | 13 | |

Demote to paper (the old retire line: 50+ graded at 5% or less with both halves negative, or 25+ at 1% or less): only **nba_momentum** meets
it (69 graded, 1.4%, -40.0% / -14.3%), and it is already paper. No live rule is near it: the closest at 25+ are cfb_road_dog_low_total
(8.1%) and nhl_early_home_fav_qual (14.3%), far from 1%.
Review (15+ graded at 10% or less this bad, flat 0.25u): **cfb_road_dog_low_total** (new, 8.1%; 20.5% on logged stakes) and
**cfb_homefav_7510_under** (new, 6.5%; 12.5% on logged stakes). **nhl_loss_streak_over** (11/30 flag) no longer meets it: 9-12 now, 18.6% on
flat (9.4% on logged stakes), so its flag is cleared.
Promote, paper to live (100+ graded at 10% or less this good, both halves positive): no paper rule has 100 graded (nba_momentum 69).

## steam_rev (paper, data/kalshi/steam_rev_paper.jsonl, graded on Kalshi settlement)

1u to risk at the logged ask. CLV = 100 x (Kalshi close mid on the bet side - entry price), from data/state/closes.jsonl.gz (information only).
Recorded = flow_live's grading (matches data/state/flow_live.json steam.record: n 1169, won 588, units -6.34; -6.36 here before per-bet
rounding). Corrected = graded on the side's own outcome in closes.jsonl (the spread grading fault found 11/23 is still in sharp/flow_live.py;
132 graded bets now disagree, up from 110). 28 logged bets are open (26 start after Sunday, 2 not yet settled).

| Slice | Record | Units | ROI | Halves ROI | Chance at break-even: this bad | CLV vs Kalshi close (z) | Rule outcome |
|---|---|---|---|---|---|---|---|
| **All, recorded** | 588-581 | -6.36 | -0.5% | +0.1% / -1.1% | 44.3% | -0.65 on 1,165 (z -4.52) | keep. Off the 11/30 "near the line" reading: the first half is back to positive and the chance is 44% (line 5%) |
| All, corrected | 588-581 | -14.74 | -1.3% | -0.8% / -1.7% | 35.6% | same | keep. Both halves negative on this grading, but 35.6% is far from 5% |
| Moneyline (recorded / corrected) | 198-184 / 196-186 | +16.11 / +8.90 | +4.2% / +2.3% | | 76.4% / 66.2% | -1.08 on 379 (z -3.42) | |
| Spread (recorded / corrected) | 183-190 / 185-188 | -9.23 / -10.40 | -2.5% / -2.8% | | 32.0% / 29.8% | -0.14 on 373 (z -0.57) | |
| Total | 207-207 | -13.24 | -3.2% | +6.2% / -12.6% | 26.0% | -0.73 on 413 (z -4.11) | |
| Steam 5+ pts (recorded / corrected) | 104-84 / 100-88 | +4.07 / -2.59 | +2.2% / -1.4% | | 62.4% / 43.3% | -0.41 on 187 | |
| Week 11/30 to 12/6 (recorded / corrected) | 132-103 / 128-107 | +31.97 / +24.56 | +13.6% / +10.4% | | | -0.33 on 235 (z -1.34) | one week, not a reason on its own |

## Tennis first-set favourites (tier C, data/tennis/fs_graded.json, matches tennis_watch.json record)

| Rule | Graded | Record | Units (1u) | ROI (z) | CLV | Rule outcome |
|---|---|---|---|---|---|---|
| tennis_fs_fav | 56 | 39-17 | +5.84 | +10.4% (z 1.03) | -0.01 on 1 | keep (first read at 300; early retire only at 100+). 6 new matches this week, 5-1 |

## Watch signals (not bet)

### Snapshot signals (python3 sharp/signal_grade.py, data/research/signal_log.jsonl; CLV = Pinnacle no-vig from first seen to the start)

signal_grade.py run today: 4,485 snapshots, 4,452 with a final score. Rolled up by signal below, W-L-P at the snapshot line against final
scores; CLV only where recorded. ROI only on moneylines where the snapshot logged a Kalshi ask. Promote line (watch to sized paper): 150+ graded,
a 10% or smaller chance of a result this good at break-even after fees, both halves positive.

| Signal | W-L-P | CLV (z), info only | Priced moneylines at the ask | Week W-L, CLV | Rule outcome |
|---|---|---|---|---|---|
| Kalshi 4+ movers (kmove) | 1337-1090 | +0.59 on 470 (z 5.67) | 696 at -2.0% (halves -0.5% / -3.4%); after the taker fee -5.0% (-3.4% / -6.5%), an 89.3% chance this good at break-even | 197-181, +0.60 on 83 | keep, watch. Not near the promote line (ROI negative both halves after the fee) |
| Steam bet-back (back) | 668-659 | +0.18 on 269 (z 1.41) | 476 at -3.1% (-4.5% / -1.8%); after the fee -6.2%, 87.8% | 119-98, -0.24 on 49 | keep |
| Big vs small money (big) | 508-552 | +0.21 on 558 (z 3.20) | none logged | 69-73, +0.53 on 90 | keep |
| Sharp move snapshot (move) | 502-433-15 | -0.03 on 758 (z -0.46) | none logged | 103-91, -0.15 on 164 | keep |
| All snapshot signals | 3015-2734-15 | +0.20 on 2,055 (z 4.84) | 1,172 at -2.5% (after the fee -5.5%) | 488-443, +0.16 on 386 | |

### Move tape (data/state/moves.jsonl.gz, settled rows with clv_pts)

Notable = origin Pinnacle, or Kalshi big_n > 0 with big_net > 0. The tape logs no price taken, so there is no ROI to test (W-L only).

| Slice | Settled | W-L | CLV (z), info only | Week: settled, W-L, CLV | Rule outcome |
|---|---|---|---|---|---|
| **Notable moves** | 2,514 | 1265-1249 | -0.47 (z -9.38) | 476, 237-239, -0.46 | not bet; past 300 settled, so the call is Sean's (flagged since 11/9). No profit test possible without a price |
| Notable, Pinnacle origin | 2,025 | 1025-1000 | -0.36 (z -6.83) | 392, 194-198, -0.43 | |
| Notable, Kalshi big money | 489 | 240-249 | -0.92 (z -6.86) | 84, 43-41, -0.59 | |
| All settled moves | 7,533 | 3895-3638 | -0.67 (z -15.58) | 1,334, 671-663, -0.71 | |
| Exchange-led, Pinnacle followed | 841 | 440-401 | +0.39 (z 3.50) | 152, 79-73, +0.39 | not a defined signal |
| Exchange-led, Pinnacle did not follow | 4,667 | 2430-2237 | -0.99 (z -16.13) | 790, 398-392, -1.05 | |

## Polymarket sharp accounts (676 graded flags)

data/state/sharp_paper.jsonl. 1u = 1 unit to risk at the Polymarket price; sized = the units the board tracked (soccer grade A / B live from
11/21, NBA grade B live at 0.25u from 11/24 19:00Z; the rest paper since 11/10). CLV vs Polymarket's close as logged (information only).
24 flags open.

| Slice | Record | Units 1u (sized) | ROI 1u | Halves ROI | Chance at break-even: this bad / this good | CLV vs Polymarket close (z) |
|---|---|---|---|---|---|---|
| **All** | 329-347 | -23.03 (-14.93) | -3.4% | -12.7% / +5.8% | 22.2% / 77.8% | -0.24 on 491 (z -1.21) |
| Grade A | 208-244 | -37.96 (-15.64) | -8.4% | -17.3% / +0.5% | 5.1% / 94.9% | -0.13 on 341 (z -0.65) |
| Grade B | 88-59 | +28.01 (+2.79) | +19.1% | +14.7% / +23.4% | 98.5% / 1.6% | -0.67 on 106 (z -1.15) |
| Watch | 33-44 | -13.07 (-2.09) | -17.0% | -30.9% / -3.4% | 7.8% / 92.2% | -0.03 on 44 (z -0.05) |
| Moneyline | 153-153 | +0.99 | +0.3% | -6.2% / +6.8% | 52.8% / 47.2% | -0.11 on 183 |
| Spread | 95-97 | -9.20 | -4.8% | -17.2% / +7.6% | 26.7% / 73.3% | -0.14 on 167 |
| Total | 81-97 | -14.81 | -8.3% | -18.9% / +2.3% | 12.6% / 87.4% | -0.52 on 141 |
| NBA | 116-123 | -13.03 | -5.5% | -15.1% / +4.1% | 22.7% / 77.3% | -0.36 on 138 |
| CFB | 62-60 | +3.62 | +3.0% | +0.5% / +5.5% | 62.6% / 37.4% | -0.07 on 101 |
| NFL | 37-44 | -7.37 | -9.1% | -33.9% / +15.1% | 25.8% / 74.2% | +0.46 on 60 (z 1.63) |
| NHL | 28-46 | -19.71 | -26.6% | -49.0% / -4.2% | 1.1% / 98.9% | -0.02 on 70 |
| CBB | 27-21 | +0.84 | +1.7% | -14.0% / +17.5% | 55.0% / 45.0% | -1.94 on 28 |
| Soccer (EPL, UCL, MLS, Bundesliga; all A / B) | 59-53 | +12.62 (+2.55) | +11.3% | +21.9% / +0.6% | 83.2% / 16.9% | -0.36 on 94 |
| Soccer A / B from 11/21 (live) | 35-34 | +6.91 (+0.25) | +10.0% | +56.2% / -34.8% | 77.2% / 22.8% | -0.41 on 60 |
| NBA B from 11/24 19:00Z (live, 0.25u) | 13-9 | +2.94 (+1.17) | +13.4% | +13.4% / +13.3% | 73.0% / 27.0% | +1.47 on 13 |
| Games 11/30 to 12/6 | 55-53 | -4.24 (-2.04) | -3.9% | | | -0.17 on 77 |

Sport x grade slices with 50+ graded:

| Slice | Record | Units 1u | ROI | Halves ROI | Chance this bad / this good | Rule outcome |
|---|---|---|---|---|---|---|
| CFB A | 53-56 | -7.02 | -6.4% | -23.4% / +10.2% | 23.6% / 76.5% | paper, keep. First slice past 100: a 76.5% chance this good, nowhere near promote |
| Soccer A | 55-50 | +11.87 | +11.3% | +26.7% / -3.8% | 83.8% / 16.2% | live, keep. Past 100 graded; second half now negative (soccer A / B went 6-16 this week) |
| NBA B | 45-37 | +5.81 | +7.1% | -5.4% / +19.6% | 72.8% / 27.2% | live 0.25u; re-read at 100 graded (82 now) |
| NBA A | 38-42 | -5.77 | -7.2% | -10.8% / -3.6% | 26.9% / 73.2% | paper, keep |
| NBA watch | 33-44 | -13.07 | -17.0% | -30.9% / -3.4% | 7.8% / 92.2% | paper, keep. No longer meets the 50+ line (7.8%, line 5%); flagged 11/30 |
| NFL A | 29-42 | -11.06 | -15.6% | -49.6% / +17.5% | 14.4% / 85.6% | paper, keep |
| NHL A | 27-41 | -17.55 | -25.8% | -48.9% / -2.8% | 1.9% / 98.1% | paper. Still meets the 50+ demote numbers (1.9%, both halves negative); not bet, so flagged for Sean, no change |

Rule outcome for the flags: **no change.** No sport x grade slice meets the promote line (CFB A and Soccer A have 100+, neither is close).
Grade B pooled across sports (147 graded, a 1.6% chance this good, both halves positive) again meets the promote numbers, but the 11/24 rule
promotes sport x grade slices only, so it stays flagged for Sean. The live slices (soccer A / B, NBA B) are not near a demote line.

**Vs Pinnacle's no-vig close.** Pinnacle game-line closes come from data/state/closes.jsonl.gz (built from data/<sport>/ticks and ticks5,
venue Pinnacle): the two sides at the flag's line devigged multiplicatively from the last Pinnacle quote of each before the start;
CLV = 100 x (Pinnacle fair - Polymarket price). Matched on the flag's event_id and our schedule's team names, as 11/30. 376 of 676 scored; not
scored: 192 no Pinnacle quote at the flag's line, 71 no event id, 37 soccer three-way or no side.

| Slice | Scored | CLV vs Pinnacle close (z) |
|---|---|---|
| Pinnacle quote at that line within 60 minutes of the start (the close) | 293 | -0.40 (z -2.23) |
| of which moneyline / spread / total | 211 / 39 / 43 | -0.30 / -0.91 / -0.40 |
| of which grade A / B / watch | 182 / 59 / 52 | -0.12 / -0.57 / -1.15 |
| of which NBA / NHL / NFL / CFB / CBB | 149 / 65 / 32 / 28 / 10 | -0.74 / +0.04 / +0.12 / -0.18 / -0.20 |
| Games 11/30 to 12/6 | 56 | -0.25 (z -0.60) |
| Same 189 flags with a Polymarket CLV too: Pinnacle vs Polymarket | 189 | -0.18 vs +0.01 |
| Any last quote at that line (includes lines Pinnacle had moved off) | 376 | -0.86 (z -5.32) |

**System bets with sharps on the same side vs against** (data/state/sys_sharp_tags.jsonl joined to fills.jsonl by fill_id; 249 of 254 tags
found, 43 open or void):

| Sharps on the system bet | Record | Units | ROI | CLV |
|---|---|---|---|---|
| With only | 36-40 | -5.15 | -14.8% | -1.02 on 71 |
| Against only | 49-35 | +2.57 | +7.8% | -3.03 on 81 |
| Both sides | 19-27 | -6.79 | -33.9% | -1.43 on 46 |

Sharps on the same side still have not helped system bets (206 graded). The board holds system bets with sharps against (no units); on this
record those held bets did better than the ones it let through.

## Changes

1. **Review flags moved to the 12/2 flat 0.25u basis** (sharp/systems.py REVIEW_1207 / CLEAR_1207, EVIDENCE review). New: cfb_road_dog_low_total
   (14-22, flat -24.0% on 36, 8.1%) and cfb_homefav_7510_under (5-10, flat -35.5% on 15, 6.5%). Cleared: nhl_loss_streak_over (18.6% on flat).
   No status change for any of them. Both new flags are on live rules; the page prints review text for paper rules only, so for these two the
   flag is in EVIDENCE and here.
2. Nothing demoted or promoted. No rule line was changed.
3. Not changed, for Sean: notable moves (past 300, not bet); Polymarket NHL A flags (meet the demote numbers, not bet); grade B flags pooled
   across sports (meet the promote numbers, rule is sport x grade); the steam_rev spread grading fault (132 disagreements); whether review
   calls should use flat 0.25u (the 12/2 text) or logged stakes (11/30 practice). This read used flat.

## Worth watching

- steam_rev: +13.6% in the week; all-time back to -0.5% (44% chance at break-even). On the corrected grading both halves are still negative.
- cfb_road_dog_low_total (tier B, real money): in review on flat 0.25u; its season is nearly over (0 fires this week).
- Soccer sharp flags: 6-16 this week; Soccer A's second half has turned negative (-3.8%). Live slice since 11/21 is +10.0% on 69.
- NBA B sharp flags (live 0.25u): 13-9 since going live, 82 graded of the 100 needed for the re-read.
- Polymarket grade B pooled: +19.1% on 147 while CLV is negative on both yardsticks (-0.67 Polymarket, -0.57 Pinnacle).
- wind1014_1h (13-3, 1.1% this good) and wind1014 (16-5, 1.4%) are the strongest live records; small samples.
- 12/8: Kalshi-move-against re-read (docs/decisions_2026-11-24.md calendar).
