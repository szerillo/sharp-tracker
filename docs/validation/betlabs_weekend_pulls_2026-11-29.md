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

## Update 11/29 9:55 PM ET: the second run is Kirk's backup click

Kirk (11/29 9:47 PM): four OpenClaw automations each click "Run now" on one claude.ai task, "Bet Labs pull 6:55 AM daily"
(trig_012HeaPQM3HBQMW9tobGCgFb), at 6:55 AM daily (a153a4a0), 11:15 AM Sat/Sun (840c2654), 2:55 PM Sat/Sun (d7790e54) and 5:25 PM
daily (5dfa2be1). Sunday's 11:15 miss: Chrome was down on Sean's side most of Sunday; the 5:25 PM click timed out (Chrome down, 300 s).

**Every double matches one of those four times, and nothing else doubles.** Checked against every pull commit on main from 11/22 to
11/29 (the Claude-Session trailer on each commit names the run that made it; each slot task's own last run is in its run record):

| Slot | Days with two pull commits 1 to 2 minutes apart | Days with one, or none |
|---|---|---|
| 5:25 PM daily (5dfa2be1) | Mon 11/23, Wed 11/25, Fri 11/27, Sat 11/28 | Tue 11/24 one; Thu 11/26 none (the missed slot the watch alerted on); Sun 11/29 one (the slot task, 929e5de338; the click timed out) |
| 11:15 AM Sat/Sun (840c2654) | Sat 11/28 (slot task 11:18, d4485bc9a1; click 11:19, 32880d3c3c) | Sun 11/29 none |
| 2:55 PM Sat/Sun (d7790e54) | Sat 11/28 (15:01:08 and 15:01:31; the slot task is 4f8e6810ec) | Sun 11/29 one (the slot task, 5c09ad48fe; the click run made no commit) |
| 6:55 AM daily (a153a4a0) | none | the click and the schedule start the same task, so it never doubles |

Pulls outside all slots (single, not doubles): Sun 11/22 12:16 PM and Mon 11/23 4:40 PM (this session, on-demand), Sun 11/22 2:38 PM,
Thu 11/26 8:36 and 10:42 PM (catch-ups after the missed 5:25), Fri 11/27 10:37 PM, Sat 11/28 2:53 AM, Sun 11/29 12:25 AM. None
collides with a slot run.

In 7 days the backup click never saved a slot: when the slot task failed (Thu 11/26 5:25 PM, Sun 11/29 11:15 AM), the click failed
too, because both need the same Chrome at the same minute. When the slot task worked, the click only added a second pull of the same
list and a second run in Chrome at the same time.

## Options for Sean (no scheduler change made)

**(a) Drop the backup clicks at slots that have their own task; keep them only as a catch-up.** At 6:55, 11:15, 2:55 and 5:25 the
slot's own task runs alone. Kirk's automation fires the pull only when a slot did not land: either when the missed-pull watch flags it
(`data/state/betlabs_watch.json` turns `ok: false`, 35 minutes after the slot) or, faster, on its own check at slot + 15 minutes
(fire if `data/state/betlabs_picks.json` "pulled" is older than slot - 5 minutes). One run in Chrome at a time; a miss gets one retry
15 to 35 minutes later, when Chrome may be back.

**(b) Keep the clicks, but have run_task.sh skip if the slot's pull already committed in the last 10 minutes.** At slot + 0 the slot
task is still running (a pull takes 2.5 to 7.5 minutes), so a 10-minute check at click time finds nothing yet and still fires: the two
runs still share Chrome. It works only if the click also moves later (slot + 10 or more), and then it is option (a) with a fixed delay.

**Recommendation: (a)**, with the slot + 15 minute check: one run per slot, so the two never fight over Chrome, and a retry that comes
after the slot run has had time to finish. The watch's phone alert then means "the slot and its retry both failed". The 6:55 AM click
(a153a4a0) starts the same task the schedule does, so under (a) it simply goes away.

## Still open

- Chrome on Sean's side: both of Sunday's misses (11:15 AM pull, 5:25 PM click) were Chrome down. A retry helps only if Chrome comes
  back within the retry window.
