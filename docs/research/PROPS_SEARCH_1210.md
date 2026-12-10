# Props search 12/10: summary for Sean

Bar: `docs/research/PROPS_SEARCH_PREREG_1210.md` (committed 669efc5380, amended 9c7f4b4e10, both before any real cell was scored).
Full tables: `data/research/props_search_1210.md` and `.json`. Research only: nothing live was touched.

## Data snapshots
| Pass | main commit | What changed | Leagues scored |
|---|---|---|---|
| 1 | eb0650a1e2 | start | all five |
| 2 | 57ae51fd56 | backfill added MLB 2026 T-10, NBA and NHL `core_t60m` | all five re-scored |
| 3 (final, the tables) | dd83b77526 | backfill added MLB `core_t60m` | MLB rebuilt, all five re-scored |

The backfill run (48475894576) was still in progress at the final pass. The `*_props_extra` files (alternates, never-pulled markets) were
still empty, so alt-market cells are not in this search. NBA, NHL and NFL rows did not change between pass 2 and pass 3.

## Answer
1. **Nothing passes.** 22,260 cells in the universe (11,819 with a bet, 2,425 with test n >= 100). Discover survivors: 0. Confirm-family
   passes: 0 of 4. No PROMOTE LIVE call.
2. **The best real cell looks like noise.** Best test t = 2.80. Under the no-edge null (N1, 50 runs) the best t averages 2.50 with a 95th
   percentile of 3.20, so a 2.80 is what a search this size produces with no edge anywhere.
3. **The only coherent cluster is NBA threes unders** (already live): positive in train, test and at T-60, with positive CLV.
   Main-line cell EV>=2%, best of FD/DK/Caesars, T-10: train 1,416 bets +5.3%, test 600 bets +8.1% net (CI +0.2 to +16.1, p 0.023, fails
   Holm across 4 which needs 0.0125), fresh holdout 72 bets +2.5% (CI -20.2 to +25.2). CLV at T-60: +1.14 pts, beat 78% (n 485).
   With the stricter power no-vig the test ROI is +5.5% (CI -0.9 to +11.9). Call: PAPER by the bar; it is the one lane the data supports.
4. **The 3 lanes that went live 12/10 are not supported at their sample sizes** (table below). None is shown to be a loser either; the
   intervals are wide.

## Forward check (live rule unit: every Pinnacle line, best of FD / DK / Caesars, net of the Novig fee)
| Lane | Train | Test | Fresh holdout | CLV, same rule at T-60 | Verdict |
|---|---|---|---|---|---|
| nhl_assists_gap (EV 4%+, either side) | 393, +10.5% (CI -3.6 to +24.5) | 37, +29.6% (CI -19.0 to +78.1) | 240, +7.3% (CI -11.1 to +25.6) | fresh +2.11 pts, beat 99% (n 221); T-60 ROI fresh +4.1% | Positive in all three spans and CLV clearly positive, but no span is significant. Weak-to-moderate; keep at minimum size. |
| nba_points_under_gap (EV 2%+, unders) | 1,573, +0.9% (CI -3.9 to +5.6) | 536, +2.7% (CI -5.4 to +10.8) | 112, -8.3% (CI -26.3 to +9.7) | test +0.58 pts, beat 71% (n 413) | Raw edge about +2 to +4%, the fee takes about 1.5 pts. Edge is about the size of the fee. Fails plateau. Weakest of the three. |
| nfl_pass_td_gap (EV 2%+, either side) | 139, +3.1% (CI -16.4 to +22.5) | 65, +11.3% (CI -16.4 to +38.9) | 12, -50.1% (CI -101.4 to +1.2) | test +1.36 pts, beat 96% (n 54); T-60 test ROI -4.2% | About 9 bets a month. Cannot be judged at this volume for a year or more. |

Reconcile: the forward rows match `sharp/props_paper_lanes.flag()` replayed on the same T-10 snapshots: assists 670 vs 671 (-0.15%),
points 2,221 vs 2,209 (+0.54%), pass TDs 216 vs 212 (+1.89%). n is unique props (one row per game x player x line x side).

## Controls
| Control | Runs | Mean survivors | Best t (mean, 95th pct) | Gate |
|---|---|---|---|---|
| N1 no-edge null (no bet +EV at its price) | 50 | 0.00 | 2.50, 3.20 | PASS |
| N2 shuffle within market x side | 20 | 407.9 | 9.16, 10.66 | FAIL |
| N2b shuffle within market x side x 2-point price band (added after N2 failed; not pre-registered) | 20 | 0.00 | 2.60, 3.15 | not a gate |
| N3 results drawn from Pinnacle's no-vig (Kirk's ask) | 10 | 50.8 | 4.48, 5.17 | not a gate |

- N2 fails for the same reason the 12/9 scramble did: inside one market and side, prices run from heavy favorites to longshots, and a
  shuffle hands longshots the average win rate. It is a broken control, not evidence of leakage; with price bands (N2b) it is clean.
  By the letter of the bar a failed control blocks promotion; nothing was up for promotion.
- N3 is the useful one: if Pinnacle's no-vig were exactly right, this pipeline would show about 51 survivors and a best t near 4.5.
  The real data show 0 and 2.80. The gap to Pinnacle's fair is worth less than its face value at T-10.

## Why "big enough backtest samples" were not enough
Power, stated in the prereg: at n 1,000 a cell needs about +7.7% true ROI to be detectable alone and about +14% inside a search this size.
Prop edges here are +2 to +8% raw and the fee takes about 1.5 to 1.9 pts. The earlier counts were also inflated (one prop counted once
per book) and gross of the fee.

## Worth a paper logger (not a promotion; each failed the correction)
| Idea | Evidence | Caveat |
|---|---|---|
| NHL anytime goal, DraftKings price EV 10%+ vs Pinnacle | test 221 bets +62.5% (CI +6.2 to +118.7), fresh 104 bets +42.2%, T-60 CLV +6.6 pts, beat 100% | Train 72 bets -0.2%. Longshot prices, huge variance. A 100% beat rate suggests the two books may define the market differently; check that first. |
| NBA unders at T-60 across markets (new core T-60 file), DK EV 3-4%+ | test 558 bets +9.7% (EV 3%); 321 bets +12.8% (EV 4%), CLV +0.9 to +1.2 pts, beat 75-78% | Train +1.3% / +7.8%; fresh 131 bets -4.8% / 80 bets +8.9%. |
| MLB home runs, Caesars price EV 4%+ | T-10 test 265 bets +34.0% (CI +0.4 to +67.6); T-60 test 110 bets +52.8% | Train 2,738 bets -5.7%. Looks like a 2026-only effect or noise. |

## Drivers
459 driver cells, 0 pass. Largest test-span gaps (z about 2 to 2.7) do not repeat in train often enough to act on: NBA rebounds overs by
team total (z 2.69, opposite in train), NBA assists unders home vs away (z 2.20, same direction in train), NBA rebounds overs after a Pinnacle move
with us (z 1.98, opposite in train), NBA points unders in low team totals (z 1.97, same direction in train). Timing: threes unders hold at T-180, T-60 and T-10 with CLV positive at each; no timing clearly
pays more. Line move, role change and back-to-back show nothing consistent.

## What else we missed (not yet testable)
- Alternates and never-pulled markets (`*_props_extra`): backfill had not written them. Re-run when it has.
- Ungradable markets dropped at build: MLB total bases 133,325 quotes (no doubles/triples in the box), NHL power-play points 62,590, NBA
  double-double 45,567, MLB pitcher win 11,239.
- Markets Pinnacle does not quote (combos, blocks, steals, MLB batter hits/runs/RBIs) were tested against the median of the other US
  books (CONS). Best: NBA rebounds either side at FanDuel EV 3%+, test 292 bets +11.3% (CI -0.7 to +23.3), train +1.0%. Not significant.
- WNBA: box scores stop 2025-10-11, so the 2026 season cannot be graded.
- Exchange prices (Novig, Kalshi, ProphetX) are not in the archive; every bet here is a book price minus the Novig fee.

## Unrelated problems noticed (not fixed)
- `props_test.stat` returns None, so the bet is void, when a player has no rushing or receiving line (NFL anytime TD 10,416 quotes, rush
  yards 555, receptions 416). A player who played with zero carries would really settle as an under win. Live grading shares this.
- 300 of 1,278 NFL T-10 games and 393 of 1,207 WNBA games have no box score match.
- A shell one-liner of the form `cd X && (A) & (B) & wait` runs B outside X; two of my builds silently failed that way and were rerun.

## Rerun
See the Rerun block at the bottom of `data/research/props_search_1210.md` (data pinned to dd83b77526). Controls are seeded (1210 + run).
