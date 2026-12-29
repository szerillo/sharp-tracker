# Props deep dive 12/9: pass bar, written and committed before any cell is scored

Research only. No live lane, no tools/betting, no props_live.json changes.

## Data
- Bets: `data/oddsapi/derivs/<sport>_props.jsonl.gz` (T-15 min snapshot, every book), NBA, NHL, NFL, MLB. Graded on ESPN box scores
  (`data/boxscores/<sport>.jsonl.gz`), same stat map as `sharp/props_test.py`. Did-not-play = void (dropped).
- CLV: earlier snapshots (`nfl_props_t360m`, `nfl_props_t180m`, `nba_props_t60m`, `nba_props_t180m`, `nhl_props_t60m`) bet early, closed against
  the T-15 Pinnacle no-vig at the same line. Markets with no earlier snapshot get CLV "n/a" and cannot be promoted live by this study.
- Context: game team totals from `<sport>_full.jsonl.gz` (NBA/NHL/NFL), rest days and minutes from the box-score history.

## Universe (every cell counts toward the correction)
sport x market x side (over, under) x EV threshold vs Pinnacle proportional no-vig at the same line (EV >= 1, 2, 3, 4, 5, 6, 8, 10 %) x
book (best of FD/DK/Caesars, FD, DK, Caesars). One bet per game x player x market x side (Pinnacle's main line; ties to the highest EV).
Plus line-gap cells (book main line differs from Pinnacle's: gap 0.5-1, 1.5-4, 4.5+; bet the side the gap favours) per market.

## Price graded
- Primary: the book price, minus the Novig taker fee (0.03 x p x (1-p) per contract, p = 1/price): this is what an exchange fill at the
  book cap costs. Also reported at the raw book price.
- Flat 1 unit per bet. Volumes quoted at 0.25u.

## Split
Per sport, bets sorted by game start; TRAIN = earliest 60 % of game days, TEST = latest 40 %.

## Bar (a cell is a CANDIDATE only if all pass)
1. TRAIN: n >= 100 and ROI > 0 (net of fee).
2. TEST: n >= 100, ROI > 0 net of fee.
3. Correction: one-sided p of TEST mean profit (t on per-bet profit), across EVERY cell in the universe (cells with too few bets count as p = 1).
   Benjamini-Hochberg q <= 0.10 = "survives BH" (primary); Holm at 0.05 = "survives Holm" (strict), both reported.
4. Plateau: the neighbouring EV thresholds (one below, one above, same sport/market/side/book) also have TEST ROI > 0 net of fee.
5. CLV (co-primary where measurable): TEST-span mean CLV > 0 and beat-close rate > 50 %. Where not measurable: "CLV n/a" -> at most paper.
6. Negative control: results scrambled within sport (prices kept), whole pipeline rerun 20 times. Control passes when the mean BH survivor
   count is < 1 and the real survivor count is above the 95th percentile of the scrambled counts. If the control fails, nothing is promoted.

## Calls
- PROMOTE LIVE: bars 1-6 pass, survives BH, CLV measured and positive, edge net of fee > 0.
- PAPER: TEST ROI > 0 net of fee with n >= 100 and plateau, but fails correction or CLV n/a.
- DEAD: everything else.
Drivers (line move, time to start, minutes/role change, back-to-back, team total and implied spread, alt lines) are reported as splits of the
base cells and tested with their own BH family; they are descriptive unless they pass the same bar.

## Forward check of the three lanes going live 12/10 (nhl_assists_gap EV 4%+, nba_points_under_gap EV 2%+, nfl_pass_td_gap EV 2%+)
Reported on the TEST span only, with the same bar, no tuning.
