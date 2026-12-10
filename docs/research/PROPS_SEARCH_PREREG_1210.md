# Props search 12/10: goal, universe and pass bar, committed before any cell is scored

Asked by Sean (Dec 9 23:25 ET, via Kirk; Fable run OK'd Dec 10). Research only: no live lane, tools/betting, props_live, lane tier or
sizing change. Starts from docs/research/PROPS_DIVE_PREREG_1209.md (branch props-dive-1209); every change from it is listed at the bottom.
The constants in `sharp/research/props_search_score.py` (THR, BOOKSETS, TRAIN_FRAC, MIN_N, BH_Q, HOLM_A, FRESH_FROM, CONFIRM) are this bar.

## Data (repo main; each result names the commit it read)
- T-10 (snapshot about 14 minutes before the start, every book): `data/oddsapi/derivs/<sport>_props.jsonl.gz`, NBA, NHL, NFL, MLB, WNBA.
- Early snapshots: T-60 (`nba_props_t60m`, `nhl_props_t60m`, `<sport>_props_core_t60m`), T-180 (`nba_props_t180m`, `nfl_props_t180m`),
  T-360 (`nfl_props_t360m`). Alternates / never-pulled markets: `<sport>_props_extra` when the backfill has written it.
- Results: ESPN box scores `data/boxscores/<sport>.jsonl.gz`, stat map `sharp/props_test.stat` plus NHL anytime goal (skater goals) and NFL
  anytime TD (rush + receiving TDs). Did not play = void (dropped). Push = void (0 profit, no variance).
- Context: `<sport>_full.jsonl.gz` team totals; rest days and minutes / TOI from the box history.

## Unit
One bet per game x player x market x side, at the best price across FanDuel, DraftKings and Caesars (book set `best3`), and each book alone
as its own dimension. Line = the reference's main line: the two-way line whose no-vig is nearest 50% (the only line for yes/no markets).
n is always unique props; a prop quoted by three books is one bet in `best3`.
Graded flat 1u at the book price net of the Novig taker fee (price p = 1/odds becomes p + 0.03 x p x (1-p)); raw book price also reported.
Volumes are quoted at 0.25u.

## Universe (EVERY cell below counts toward the correction, including cells with too few bets: those carry p = 1)
A. GAP cells: sport x timing (T10, T60, T180, T360 where held) x fair source x market (each market with any quote in that file, plus ALL)
   x side (over, under, both) x book set (best3, FD, DK, CZR) x EV threshold (>= 1, 2, 3, 4, 5, 6, 8, 10 %).
   - fair source PIN: Pinnacle proportional no-vig at the same line (primary). Power no-vig is a robustness column, not extra cells.
   - fair source CONS (second fair, only for player x market with NO Pinnacle two-way quote in that snapshot): median proportional
     no-vig across the other US books quoting both sides at the bet book's main line (the bet book left out; at least 2 others).
B. LINE-GAP cells (T10): a book's single two-way line differs from Pinnacle's single two-way line; bet the side the gap favours at that
   book: sport x market (+ALL) x side (over, under, both) x book set x gap bucket (0.5-1, 1.5-4, 4.5+).
The scorer prints the cell count m before it reads a result (`--count`).

## Split
Per sport, game days up to the fresh-holdout cut are sorted; TRAIN = earliest 60% of game days, TEST = latest 40%.
FRESH HOLDOUT = games after 2026-06-15 (NBA, NHL, MLB, WNBA) and after 2026-11-09 (NFL): never used for selection, scored once at the end
for the candidates and the forward-check lanes only. Note: earlier backtests (props_test, the 12/9 orientation run) have already seen the
TEST span; only the fresh holdout is unseen.

## Bar (a cell is a CANDIDATE only if all pass). Standard errors clustered by game throughout.
1. TRAIN: n >= 100 and ROI > 0 net of fee.
2. TEST: n >= 100 and ROI > 0 net of fee.
3. Correction on the one-sided p of TEST mean profit (cluster t). Two families, fixed here:
   (a) CONFIRM, Holm at 0.05 across exactly these 4 cells (T10, PIN, best3, main line):
       nba player_threes under EV>=2; nhl player_assists both EV>=4; nba player_points under EV>=2; nfl player_pass_tds both EV>=2.
       A confirm pass does not need to survive the discover correction.
   (b) DISCOVER, every other cell of A and B: Benjamini-Hochberg q <= 0.10 (primary), Holm 0.05 also reported.
4. Plateau: the neighbouring EV thresholds (one below, one above where they exist; same other dimensions) also have TEST ROI > 0 net.
   Line-gap cells: the neighbouring gap buckets.
5. CLV, co-primary: TEST-span mean CLV > 0 and beat-close > 50%. CLV = Pinnacle T-10 proportional no-vig for our side at our line minus
   1 / our price (probability points); beat = CLV > 0. Measured on early-timing cells. A T10 cell takes its CLV from the same
   market / side / book / threshold cell at the nearest early timing held for that market (T60 first); none held = "CLV n/a".
6. Negative controls (below). If a control fails, nothing is promoted.

## Power, stated before scoring (per-bet profit sd about 0.98 at even odds net of fee; clustering makes these optimistic)
Minimum TEST ROI detectable with 80% power = (t_needed + 0.84) x 0.98 / sqrt(n):

| n test | alone (t 1.645) | confirm Holm, 4 cells (t 2.24) | BH at m in the thousands (t about 3.5 to 4) | Holm at m about 10,000 (t about 4.4) |
|---|---|---|---|---|
| 100 | 24.4% | 30.2% | 42.5% to 47.4% | 51.4% |
| 300 | 14.1% | 17.4% | 24.6% to 27.4% | 29.6% |
| 1,000 | 7.7% | 9.5% | 13.4% to 15.0% | 16.2% |
| 3,000 | 4.4% | 5.5% | 7.8% to 8.7% | 9.4% |

Reading: a discover cell needs roughly a +14% true ROI at n 1,000 or +25% at n 300 to pass. Realistic prop edges (2 to 8%) can only
pass in the confirm family with n in the thousands, or by pooling (ALL-market and both-side cells exist for that reason).

## Negative controls
- N1 (primary, 50 runs): no-edge null. Each prop's result is simulated so that no bet has a positive expectation at the price it pays:
  P(over) = the no-vig of the BEST FanDuel / DraftKings / Caesars prices on each side at that line (one side only: 1/price/1.05; best
  prices summing under 100%: the gap is split; line-gap rows: that book's own no-vig at its line). One uniform draw per game x player x
  market so over/under and different lines stay consistent; real pushes stay pushes; prices kept. Whole pipeline rerun.
  (Amended 12/10 before any real cell was scored: the first draft used the median no-vig across US books, under which a best-of-three
  outlier price is truly +EV, so it was not a no-edge null either. Caught by the unit test on synthetic rows.) PASS = mean DISCOVER survivors (bars 1-3)
  < 1 and the real survivor count above the 95th percentile of the null counts (or real = 0, in which case nothing is promoted anyway).
- N2 (20 runs): results shuffled within sport x market x side x timing file (base rates kept). Same pass rule.
- N3 (reported, not a gate): Kirk's ask, results simulated from Pinnacle's no-vig. Under that model every EV>=x% cell truly earns about
  x%, so it measures how many cells WOULD pass if Pinnacle were exactly right, not a false-positive rate.

## Calls
- PROMOTE LIVE: bars 1-6, CLV measured and > 0, edge net of fee > 0.
- PAPER: TEST ROI > 0 net of fee with n >= 100 and plateau, but fails the correction or CLV n/a.
- DEAD: everything else. Where raw ROI > 0 but net <= 0 the table says "edge smaller than the exchange fee".

## Drivers (descriptive unless a split passes bars 1-2 and BH q <= 0.10 inside the driver family)
Base = each sport x market x side (over, under) at EV >= 2%, best3, PIN, T10 (T60 for line move). Splits:
1 timing (already in A); 2 Pinnacle fair move T60 -> T10 for our side (with us >= +1 pt, flat, against <= -1 pt);
3 alt lines (non-main Pinnacle lines; plus B); 4 role: last-3 minus prior-10 minutes / TOI (NBA +-4 min, NHL +-2 min; up, flat, down);
5 back-to-back (yes, no); 6 own team total tercile, implied spread sign (own TT - opp TT), home / away.
Reported ranked by TEST ROI difference between the split's levels; only the top splits are written up.

## Forward check (the 3 lanes live from 12/10)
nhl_assists_gap (either side, EV 4%+), nba_points_under_gap (under, EV 2%+), nfl_pass_td_gap (either side, EV 2%+), using the live rule's
own unit (sharp/props_paper_lanes.py: every Pinnacle two-way line, best of FD / DK / Caesars, one row per game x player x line x side):
TEST-span and fresh-holdout ROI net of fee with CI, CLV where held. Reconcile: row counts vs props_paper_lanes.flag() replayed on the same
snapshots, within 5%.

## Changes from PROPS_DIVE_PREREG_1209.md
1. Negative control replaced. The within-sport scramble mixed base rates (231 to 329 false survivors). Kirk's replacement (Bernoulli at
   Pinnacle's fair) cannot be a false-positive control: under it the EV cells are truly profitable by construction. N1 uses the books' own
   no-vig instead; the Pinnacle version is kept as N3 (informative, not a gate).
2. Two families (confirm, discover); fresh holdout; WNBA added; second fair (CONS); CLV defined in probability points like the live lanes.
3. Median-of-books fair never uses non-US books. US books and exchanges only.
