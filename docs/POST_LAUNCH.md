# POST_LAUNCH: queued work that waits for Sean

Items here are not started until Sean says so.

## Tag dive round 2 (from docs/TAG_DIVE_2026-12-02.md, queued 12/2/2026)

Round 1 (pre-registration dab4ee5b34) found no filter that survives Holm at 5%. The candidates below would be pre-registered on rows from
12/2/2026 on (none of those rows has been looked at), with the test at about 4 weeks or 250 positions, Holm and BH across the set.
Only Sean can start this round.

- "sharp flag also" on system rows (stacking a sharp flag on a system): loses. Round 1: train -22.5%, holdout -13.8% (Holm 0.28).
- "system also" on sharp flags: loses. Round 1 holdout -54.4% on 29, not pre-registered.
- Sharp flags with "big money with" plus any same-side tag (Kalshi move with, bet back with): loses.
- The "system against" combos on system rows (all rows -45% to -57% on 25 to 37 positions); first check why rows with an opposing
  rule were not cancelled under the 11/18 conflict rule.
- Kalshi move against on system rows, re-tested on new rows (round 1 holdout -17.8%, BH 0.078), to confirm the existing cancel.

## Stop using ESPN ids as the primary game key (queued 12/3/2026, after launch)

From Kirk's ESPN risk audit (12/3): every board game, bet and grade is keyed on the ESPN event id, so an ESPN block or an id change
orphans rows. After launch: our own game key (sport + date + home + away, from the schedule we already build), with ESPN, Odds API,
Kalshi, Novig and Pinnacle ids as aliases on it. sharp/results_backup.py's team + start-time matcher is the starting point. Not started;
only Sean can start it.
