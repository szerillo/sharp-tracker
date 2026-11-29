# Append guard: no job drops rows on a rebase (11/27/2026)

Pre-registration: none (a bug fix with its tests, and descriptive row audits of main's history). First committed 1d87a6b6b6, 11/27 11:08 PM ET.

Approved by Sean 11/27 (td_append_guard). Tool and workflow change only; no rule, tier or record change.

## The bug

Every data job commits, then loops `git pull --rebase -X theirs` until its push lands. When another push touched the same row log in
between, git resolved the overlap by keeping one side: one hunk for a `.jsonl`, the whole file for a `.jsonl.gz` (binary to git).
The rows the other push had just written were gone, with no error.

Why it happened so often in prices fast: a run queued behind the previous one checks out the commit it was triggered on, not main as it
stands when it starts. Its CBB and trades jobs then appended to stale copies of the logs, and the rebase let those stale copies win.

On 11/27 (05:00Z to 05:00Z), from `sharp/research/row_audit.py` on main's history:

| File | Pushes | Pushes that dropped rows | Rows dropped | Added rows still missing at the end |
|---|---|---|---|---|
| data/cbb/ticks5/2026-11-27.jsonl.gz | 161 | 8 | 14,634 | (tape) |
| data/state/sharp_paper.jsonl | 80 | 14 | 26 | 4 |
| data/kalshi/flow_paper.jsonl | 27 | 13 | 21 | 6 |
| data/state/sys_sharp_tags.jsonl | 11 | 6 | 9 | 6 |
| data/state/stale_paper.jsonl | 33 | 4 | 4 | 4 |
| data/state/fills.jsonl | 30 | 0 | 0 | 0 |

Example: the 14:23Z CBB rows (2,061) were pushed at 14:23:12Z and dropped by the 14:30:14Z push.

## The fix

- `sharp/append_merge.py`: a git merge driver that merges row logs row by row (three-way). A row either side added is always kept.
  Ledgers that jobs rewrite in place (grading) are matched on their own id (`KEYS`), so a graded row replaces its ungraded copy. A
  `.jsonl.gz` is decompressed, merged and recompressed. If an added row would still be missing, the driver refuses and the push loop
  retries.
- `.gitattributes`: `data/**/*.jsonl` and `data/**/*.jsonl.gz` use it (`merge=rowlog`).
- All 25 workflows that pull and push (tracker.yml included) set `git config merge.rowlog.driver ...` in their commit step. `-X theirs`
  stays for the JSON state files, which are snapshots, not logs.
- prices_fast checks out `main` (not the trigger commit), so queued runs start from current data.
- Replayed on the real 11/27 14:30Z collision: 90,144 rows out, every row from both pushes kept, including the 2,061 at 14:23Z, in 1.1s.

## Tests

`tests/test_append_merge.py`: two writers in real git clones push through the workflows' own loop. Without the driver rows are lost
(control, reproduces the bug); with it every row from both writers survives, for a `.jsonl.gz` tape and two paper ledgers. Also: rule
tests, and a check that every pushing workflow configures the driver.

## Not done (Sean's call)

Rows already dropped are still in git history. Corrected 11/28: judged against main now, by row id, 9 dropped paper rows are still
missing (sharp_paper 2, flow_paper 5, stale_paper 2, sys_sharp_tags 0), not the 20 first reported. The first count was the window's last
commit compared line by line for sys_sharp_tags, and it missed rows the jobs re-logged on later runs. All 9 are for games that have
started, so no job will re-log them. Restoring them would change paper records (stale_paper feeds the stale_book kill test), so it
waits for Sean.

| Ledger | Game | Row | Logged |
|---|---|---|---|
| sharp_paper | PHI @ IND (NBA) | 76ers | 11/28 00:11Z |
| sharp_paper | DAL @ PHX (NBA) | Suns | 11/27 19:05Z |
| flow_paper | WPG @ NYI | away ML | 11/28 00:07Z |
| flow_paper | WPG @ NYI | under 6.5 | 11/28 00:07Z |
| flow_paper | LA @ ANA | over 6.5 | 11/27 20:46Z |
| flow_paper | VAN @ PHI | away -1.5 | 11/27 19:43Z |
| flow_paper | TOR @ BOS | over 6.5 | 11/27 17:55Z |
| stale_paper | TEX @ TA&M (CFB) | home +10.5 | (start 11/28 00:30Z) |
| stale_paper | SJU @ ISU (CBB) | home ML | (start 11/27 18:00Z) |

## Seven days, 11/21 05:00Z to 11/28 04:09Z (before the fix), by row id, judged against main now

From `sharp/research/row_audit.py`. "Ids missing now" = rows a push logged that are not on main now (a dropped row the job later
re-logged, usually at a newer price, is not counted).

| Paper log | Pushes | Pushes that dropped rows | Distinct ids missing now |
|---|---|---|---|
| parlays_paper (parlay maker test) | 638 | 629 | 11,102 (33,313 on file) |
| steam_rev_paper | 216 | 71 | 47 |
| flow_paper (kalshi_nhl_flow) | 111 | 41 | 12 |
| stale_paper (stale_book) | 231 | 24 | 8 (4 checkable) |
| sharp_paper | 379 | 33 | 3 |
| curve_paper | 103 | 5 | 2 |
| props_paper | 55 | 5 | 1 |
| sharp_c_paper | 396 | 11 | 0 |
| fills, sys_sharp_tags, wncaab, novig_quoter_fills, placed, expert picks, tennis (hot, hotdog, serve, fs), mma steam, Bet Labs history | | 0 | 0 |

Corrected 11/28 01:30 ET: the first version of this table (parlays 304,103, others 115) counted a row once for every push that
re-logged it. Counted once per row id, and cross-checked by a second method (`sharp/research/restore_draft.py`), the totals are
11,102 parlays and 73 rows across the other paper logs (the 9 rows of 11/27 are included). None of the 73 was graded before it was
dropped.

parlays_paper is written by both signals jobs (the 10-minute run and the on-demand fast run), each from a stale checkout, so nearly every
push clobbered the other's new rows; jobs re-log a parlay only while its trade is still in the recent-trades window, so 11,102 never
came back (5,730 two-leg, 5,372 three-leg, 4,418 same-game). All of these are paper. Every missing row is still in git history.

Restore draft (not applied): `sharp/research/restore_draft.py` writes the candidate rows, latest version main ever had, to
`data/research/restore_candidates/` (parlays as a summary; `--write-all` writes its rows) with `summary.json`. Restoring is Sean's call;
the 4 checkable stale_paper rows would enter the stale_book kill test count.

After the fix (04:09Z to 05:34Z 11/28): parlays_paper 6 pushes, one drop of 373 rows at 04:15Z by a signals run triggered before the
deploy (old workflow), since re-logged; 0 ids missing. steam_rev, sharp_paper, stale_paper: 0 drops.

## Price tapes, 11/27 (05:00Z to 05:00Z, before the fix)

Rows that were on main at some push that day and are not on main now (net, each row once):

| Tape | Rows ever on main | Net lost |
|---|---|---|
| nba ticks5 | 143,450 | 10,444 (7.3%) |
| nhl ticks5 | 170,745 | 13,253 (7.8%) |
| cbb ticks5 | about 250,000 | 14,634 dropped across 8 pushes (gross; net not computed) |

The losses come in 5-minute blocks (one job's batch per drop), so a move or close read inside a dropped block used fewer snapshots,
not wrong ones. Not checked yet: nfl, cfb, soccer and tennis ticks and the Kalshi and Novig trade tapes (the Kalshi trades tape is
855k rows; a full pass needs more disk than one session has). The 11/28 row audit covers the CBB tape after the fix.

## Follow-ups (11/28, no rule effect)

- `sharp/ledger_watch.py`: every board audit compares each paper ledger's row ids on main with the main commit the previous audit saw;
  any id that vanished shows as a warning on the banner and sends one phone alert. fs_paper is not watched (its dedupe removes rows on
  purpose). Test: tests/test_ledger_watch.py.
- Every queued workflow that pushes (18) now checks out `main` instead of its trigger commit, like prices_fast.
- The ledger watch also covers the append-only paper logs (parlays, steam_rev, tennis serve and hotdog, mma steam).
- `sharp/research/row_audit.py` now judges "still missing" against main now, matched by id for the ledgers.

## Duplicate-id check after the fix (11/28 03:30 ET)

Every keyed paper log on main, at its last versions since 04:09Z 11/28: no duplicate ids, except parlays_paper with 3. All 3 are the same
parlay ticker logged by two signals runs between 04:11Z and 04:43Z, before queued runs checked out current main (04:54Z), each with its
own trade total (for example 04:11Z at 0.113 for $18.82 and 04:25Z at 0.294 for $33.22). None since. sharp/parlay_grade.py grades the
first row per ticker, so the record is unaffected. Left as logged (removing rows is a records change).


## Next-day verification, 11/28 04:10Z to 11/29 04:10Z (scheduled run fired 11/28 11:20 PM ET; committed 4485c0693a 11:28 PM)

`sharp/research/row_audit.py` over main's history for the first full day after the fix (`docs/validation/row_audit_2026-11-28.json`):

| Log | Pushes | Rows start to end | Pushes that dropped rows | Rows missing on main now |
|---|---|---|---|---|
| cbb ticks5 2026-11-28 | 164 | 0 to 266,666 | 0 | 0 |
| polymarket sharp_fills | 132 | 26,457 to 27,508 | 0 | 0 |
| parlays_paper | 79 | 33,174 to 36,262 | 1 (373 rows at 04:15Z) | 0 |
| sharp_paper | 51 | 520 to 565 | 0 | 0 |
| steam_rev_paper | 31 | 871 to 913 | 0 | 0 |
| fills | 31 | 888 to 924 | 0 | 0 |
| stale_paper | 28 | 340 to 365 | 0 | 0 |
| flow_paper | 20 | 415 to 443 | 0 | 0 |
| sys_sharp_tags | 9 | 202 to 212 | 0 | 0 |

The one drop is the 04:15Z signals push already noted above: a run triggered before the fix, on the old workflow; its rows were
re-logged and none are missing. Against 11/27 (8 CBB tape pushes dropping 14,634 rows; paper logs losing rows on 4 to 33 pushes each),
every log only grew and every row a push wrote is still on main.

The merge driver is doing real work: signals run logs show `[append_merge]` lines on overlapping pushes, every one keeping at least as
many rows as either side (for example fills `current 906, other 907 -> 907`, sharp_paper `current 554, other 553 -> 554`). None in 12
prices_fast runs checked (no overlapping edits there since prices_fast checks out current main). prices_fast since the fix: 60
successful runs, 39 cancelled (queued runs superseded, as designed), no failures.

## All 11/27 tapes (11/29 01:30 ET; each version streamed from GitHub, distinct rows ever on main that day vs on main now)

| Tape (2026-11-27) | Pushes | Distinct rows ever | Rows lost | Lost |
|---|---|---|---|---|
| kalshi trades5 | 132 | 1,560,315 trades | 704,336 | 45.1% |
| soccer ticks5 | 163 | 388,466 | 33,678 | 8.7% |
| cfb ticks5 | 163 | 513,052 | 42,969 | 8.4% |
| mma ticks5 | 162 | 14,424 | 1,240 | 8.6% |
| nhl ticks5 | | 170,745 | 13,253 | 7.8% |
| nba ticks5 | | 143,450 | 10,444 | 7.3% |
| nfl ticks5 | 163 | 165,566 | 11,700 | 7.1% |
| novig trades5 | 132 | 158,029 trades | 17,880 | 11.3% |
| cbb ticks5 | 163 | 276,149 | 12,226 | 4.4% |
| tennis ticks5 | 163 | 109,246 | 3,862 | 3.5% |

Kalshi trades are matched on the trade itself (ticker, time, price, count, taker side), not on the logging fields (`seen`, `block`), so
a re-fetched trade is not counted twice. Kalshi was the worst because two copies of the day file alternated: 87 of 132 pushes replaced
the whole file with the other copy (no trade in common), so each push dropped everything the other had just added. Every lost row
is still in git history.

After the fix (Kalshi trades, 2026-11-28 file): 171 pushes; 32 dropped trades, the last at 04:14Z (the fix went live at 04:08Z;
188,100 trades lost before it); none in the 139 pushes after.

## All 10 tapes, 2026-11-28 files (run 11/29 2:30 AM ET; data in `docs/validation/tape_audit_2026-11-28.jsonl`)

Every version of each 11/28 file on main streamed from GitHub; the fix is counted live from 04:10Z (deploy 04:08Z). "Missing now" =
rows on main at any push that are not on main now. Kalshi trades matched on the trade (ticker, time, price, count, taker side).

| Tape | Pushes (after the fix) | Rows on main now | Rows dropped by pushes after the fix | Missing now | Of those written after the fix |
|---|---|---|---|---|---|
| cbb ticks5 | 170 (169) | 273,080 | 0 | 0 | 0 |
| cfb ticks5 | 170 (169) | 309,122 | 0 | 0 | 0 |
| nba ticks5 | 170 (169) | 83,062 | 0 | 0 | 0 |
| nhl ticks5 | 170 (169) | 122,141 | 0 | 0 | 0 |
| nfl ticks5 | 170 (169) | 176,906 | 0 | 0 | 0 |
| soccer ticks5 | 170 (169) | 330,406 | 0 | 0 | 0 |
| mma ticks5 | 170 (169) | 15,524 | 0 | 0 | 0 |
| tennis ticks5 | 170 (169) | 80,754 | 0 | 0 | 0 |
| novig trades5 | 171 (139) | 186,907 | 9,087 (one push, 04:14Z) | 9,074 | 0 |
| kalshi trades5 | 171 (139) | 1,370,917 trades | 188,100 (one push, 04:14Z) | 188,100 | 0 |

The ticks5 files are dated by US Eastern time, so their 11/28 file started at 05:00Z, after the fix: clean. The two trade tapes are
dated by UTC, so their 11/28 file began four hours before the fix. Their only post-fix drop is the 04:14Z push from a prices_fast run
triggered before the deploy (it ran the old workflow), which cost 9,074 Novig and 188,100 Kalshi trades. Every row written after the
fix is on main.

