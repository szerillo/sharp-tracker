# Second weekend of Bet Labs pulls, Sun 11/29/2026

Pre-registration: none (descriptive check of the scheduled pulls). Checked 9:35 PM ET from the scheduled-task run records, main's
commit history, `data/state/betlabs_watch.json` and the board audit. Read only on Bet Labs; nothing changed.

## The pulls

| Pull | Task (fired, ET) | Run record | Commit on main | Pulled (UTC) | Screens | Picks | Duplicates | Errors |
|---|---|---|---|---|---|---|---|---|
| 12:25 AM (off schedule) | unknown, not a scheduled slot | | 396d8d6ca7 | 05:25:41 | 32 | 47 | 0 | none |
| 6:55 AM daily | 6:55 | succeeded | 3a71792e5b | 11:58:43 | 32 | 48 | 0 | none |
| **11:15 AM Sat/Sun** | **11:15:52** | **succeeded, 16:15 to 16:23Z** | **none** | | | | | |
| 2:55 PM Sat/Sun | 2:55:43 (and the 6:55 AM daily task at 2:55:17) | both succeeded | 5c09ad48fe (one commit for the two runs) | 19:58:12 | 32 | 49 | 0 | none |
| 5:25 PM daily | 5:25:52 | succeeded | 929e5de338 | 22:29:35 | 32 | 44 | 0 | none |

Saturday for comparison: 70 to 73 picks per pull. Sunday's 44 to 49 fits a Sunday slate with no college football.

## Findings

1. **The 11:15 AM pull did not land.** The task fired and the scheduler marks it succeeded (it marks every run succeeded, whatever the
   run reported), but no pull reached main. The missed-pull watch caught it: `betlabs_watch.json` went to `ok: false` for the 11:15
   slot at about 17:03Z (35 minutes past the slot), with an alert sent. The run's own report is not visible from here. It took 7.5
   minutes (other pulls 2.5 to 6), which fits the "Chrome not reachable after 3 tries" path in the task's own instructions, but that is
   not confirmed. The board ran on the 6:58 AM list until 2:58 PM.
2. **Two runs at one slot.** On both weekend days the 6:55 AM daily task also fired at 2:55 PM, 26 seconds before the 2:55 PM task
   (its last fire 19:55:17Z on 11/28 and on 11/29). Mon, Wed, Fri and Sat also show two pull commits a minute apart at 5:27 to 5:31
   PM. Something other than the schedule starts a second run at the slot. Two runs share one signed-in Chrome: on 11/28 both landed
   (identical picks), on 11/29 at 2:55 PM only one did.
3. Duplicates and dropped rows: none. Every pull that landed has 32 of 32 screens, no screen errors and no duplicate picks. The
   pull files are snapshots (each replaces the list); `records_history.jsonl` is a row log under the 11/27 merge rule.

## Saturday's 11:20 PM row audit

Ran on schedule (fired 11/28 11:20 PM ET, committed 4485c0693a 11:28 PM): 0 rows lost in all 9 audited logs over 11/28 04:10Z to
11/29 04:10Z (`docs/validation/append_guard_2026-11-27.md`, next-day verification).

## Not changed (for Kirk)

- Who starts the second run at a slot (the 6:55 AM task fired at 2:55 PM, the doubled 5:25 PM runs)? If it is an on-demand refresh
  fired at each slot as a backup, it should wait until after the slot's own run finishes, so the two never share Chrome.
- The 11:15 miss was alerted but not retried. A catch-up (fire the pull once when the watch flags a slot) would close it. That needs
  a new or changed scheduled task, so it is not done here.
