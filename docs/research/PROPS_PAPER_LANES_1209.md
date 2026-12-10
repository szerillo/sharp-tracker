# Prop paper lanes (12/9): NHL assists EV 4%+, NBA points unders, NFL pass TDs

Paper only. No stake, no live flag, nothing on the live board. Rows go to `data/state/props_paper_lanes.jsonl` (tier `paper`, live false).
Code: `sharp/props_paper_lanes.py`, called at the end of `sharp/props_live.py` after the live board is written (inside try/except).
Lane ids are the ones `sharp/lane_tiers.PAPER_CANDIDATES` already names.

| Lane | Rule (same as the backtest cell in sharp/props_test.py) | Backtest, US books (PROPS_SPLIT_1209.md) |
|---|---|---|
| nhl_assists_gap | NHL player_assists, either side, FD/Caesars/DK EV 4%+ vs Pinnacle proportional no-vig at the same line | 489 bets, +19.2%, 4 of 4 seasons |
| nba_points_under_gap | NBA player_points, under only, EV 2%+ | 2,535 bets, +2.3%, 3 of 4 seasons |
| nfl_pass_td_gap | NFL player_pass_tds, either side, EV 2%+ | 234 bets, +6.9%, 3 of 4 seasons |

Per row: book price, fair, EV, the stricter power-devig EV (`ev_strict`) and Pinnacle freshness (`fresh`, not a filter, so the forward
sample matches the backtest rule), CLV vs Pinnacle's closing no-vig at our line (`clv`, `beat_fair`, `close_line`, `line_value`), ESPN
box-score grade at 0.25u.

## Checks

- Rule reproduces the backtest cells on the same snapshots (`data/oddsapi/derivs/<sport>_props.jsonl.gz`), counted per US book like the
  backtest: NHL assists 515 (backtest 489), NBA points unders 2,546 (2,535), NFL pass TDs 240 (234). The small excess is snapshots
  appended after the backtest JSON was built.
- Dry run on the 30 most recent slate days in the archive (T-10 snapshot, one row per prop at the best book):
  NFL 9/20-11/9: 24 flags on 14 of 30 days; NBA 5/1-6/14 (playoffs): 6 flags; NHL 5/2-6/15 (playoffs): 1 flag.
  Regular-season pace from the same archive: NBA points unders 50-120 a month, NFL pass TDs 10-14 a month, NHL assists 1-6 a month.
- Live rows cannot change: the new file is not read by sharp/bet_log.py, the board or tools/betting/props_scan.py; props_live.json and
  props_paper.jsonl are written before the hook runs. props_loop adds only files that exist (a missing path would fail `git add`).
- tests/test_props_paper_lanes_1209.py (7 tests).

Odds API cost: one event-odds call per game per run in the 9-60 minute window (1 market x 2 regions = 2 credits), plus 1 credit per game
at the close. About 15M credits left on 12/10.

Promotion: none from this file. Each lane needs its own forward record (and the lane gate) before anyone proposes live.
