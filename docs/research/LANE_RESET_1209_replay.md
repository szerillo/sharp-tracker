## Replay diff (before pushing)

bet_log built 2026-12-09T23:06:51Z by the code on main before the reset; rows starting from 2026-11-09T23:30:00Z (last 30 days) plus every upcoming game: 7818 rows compared, 56 changed, **0 unintended**.

| Lane | After | Fields changed | Rows |
|---|---|---|---|
| bounce15_1h | paper | board_status, cat | 1 |
| cfb_q1_under_curve | paper | board_status, cat | 22 |
| cfb_q1_under_curve | paper | board_status, cat, size, units | 17 |
| cfb_q1_under_curve | paper | board_status, cat, size | 1 |
| nfl_home_dog_7510 | paper | cat | 1 |
| nhl_p3_under_curve | paper | board_status, cat | 3 |
| nhl_p3_under_curve | paper | board_status, cat, size, units | 3 |
| sharp A soccer | paper | board_status, size | 4 |
| vrest8_1h | paper | board_status, cat | 4 |

Real-money units in the window before: +5.08u; graded units on rows that leave real money: -3.92u.

## Full-pipeline check (the real bet_log.py, old code vs new, same inputs)

Both versions of `sharp/bet_log.py` run on the same snapshot of main's data (state, tennis, Kalshi flow, MMA, schedules and season logs as of
23:06 UTC 12/9; no raw tape, so new price paths are blank in both and every older path comes from the shared cache). 9,615 rows in each, same ids.
Rows whose category, size, units or board call differ:

| Lane | After | Rows (start in the last 30 days or upcoming) | Rows (older) |
|---|---|---|---|
| cfb_q1_under_curve | paper (part 6, every row) | 40 | 11 |
| nhl_p3_under_curve | paper (part 6, every row) | 6 | 2 |
| kalshi_nhl_flow | live (3 rows: Kalshi flow on the 7:30 PM ET NHL game, ml / spread / total, now 'bet' at 0.25u) | 3 | 0 |
| sharp A soccer | paper (size 0) | 4 | 0 |
| vrest8_1h | paper | 4 | 0 |
| bounce15_1h | paper | 1 | 0 |
| nfl_home_dog_7510 | paper (category only; its board call was already 'dropped') | 1 | 0 |

Every changed row is a tier label (and the size / units / board call that follow) in a part 2 or part 6 lane, and every non-part-6 change is
on a game starting from 2026-12-10 00:30 UTC: **0 unintended changes**. The stale-book rows are unchanged apart from the new 'retired' flag.
