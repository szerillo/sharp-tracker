## Replay diff (before pushing)

bet_log built 2026-12-10T00:48:53Z by the code on main before the reset; rows starting from 2026-11-10T01:15:00Z (last 30 days) plus every upcoming game: 7756 rows compared, 46 changed, **0 unintended**.

| Lane | After | Fields changed | Rows |
|---|---|---|---|
| cfb_q1_under_curve | paper | board_status, cat | 22 |
| cfb_q1_under_curve | paper | board_status, cat, size, units | 17 |
| cfb_q1_under_curve | paper | board_status, cat, size | 1 |
| nhl_p3_under_curve | paper | board_status, cat | 3 |
| nhl_p3_under_curve | paper | board_status, cat, size, units | 3 |

Real-money units in the window before: +3.21u; graded units on rows that leave real money: -3.92u.

## Full-pipeline check (the real bet_log.py, main's code vs this branch, same inputs)

Both run on main's data as of 2026-12-10 01:08 UTC (state, tennis, Kalshi flow, MMA, schedules, season logs; no raw tape, so new price
paths are blank in both). 9,617 rows each, same ids. Rows whose category, size, units or board call differ:

| Lane | After | Last 30 days + upcoming | Older |
|---|---|---|---|
| cfb_q1_under_curve | paper (every row) | 40 | 11 |
| nhl_p3_under_curve | paper (every row) | 6 | 2 |

**0 unintended changes**: every pre-reset live lane and every paper lane comes through identical. The NHL props rows carry their split lane
(`nhl_sog_under_gap` 53 rows, `nhl_saves_under_gap` 5) with no change to their call. Promotions start at 2026-12-10 15:00 UTC, so no promoted
row exists yet in this data; a dry run with the reset time at 01:30 UTC turned 2 Kalshi flow rows and 1 ATP-main 1st-set-favourite row into
0.25u bets and left a non-ATP-main 1st-set-favourite row on paper.
