# Live props: scratched and not-fillable rows leave the official record (Sean, Dec 19 ~8:45 PM ET)

Sean: "Reaves shouldn't be on the system tracker if Kalshi moved against the prop - that needs fixing. And LaRavia threes and the other
minimal-liquidity stuff we've come across shouldn't count for tracking - note why (limited market or whatever) but don't count toward the
official record."

## What changed

1. **Scratched: Kalshi moved against.** When our placer's Kalshi check on the player's own Kalshi line (tools/betting/kalshi_prop_move.decide:
   first vs latest tight two-sided price, 4+ points toward the other side) scratches a live prop row before we bet it, the tracker:
   - takes it off the live bet list (props_live `live: false`, `scratched: true`; bet log status `dropped`);
   - keeps it on paper with the reason in plain words ("scratched: Kalshi moved against this player's own line before we bet it (...)");
   - leaves it out of the official record. It is still graded on paper so the scratch rule itself can be checked later.
   The decision is the placer's own, at the moment it decides (at the flag, before placement). A Kalshi move after we placed never removes
   the bet: a fill always wins, and a decision dated after the game start is ignored.
2. **Not fillable (limited market).** A live prop row we did not get down because of the market (no venue at or inside the price limit,
   the -250 heavy-favorite skip, DraftKings only with its low limits and no exchange fill) goes out of the official record with the reason.
   It stays listed on the board (a later fill still counts).
3. **What counts stays simple:** any fill we hold on the row (placed.jsonl, partials and top-ups included), or Sean marking it `counts`
   (he bet it himself at a book), keeps the row in the record. Injury holds, exposure blocks and other skips are NOT touched: they still count.
4. Backtests and paper-lane numbers are unchanged; this reads only the bet log's live prop rows.

## How it works

- `data/state/placer_outcomes.jsonl` (new): one line per placer decision, `{pick, outcome, why, t, src}`; outcome is `scratched_kalshi`,
  `not_fillable`, `filled` or `counts`. Latest line per pick wins.
- Mac side: `tools/betting/record_outcome.py` appends the line and pushes it (own sparse worktree `repos/sharp-tracker-outcomes`, SSH deploy key,
  same pattern as record_fill.py). The fast placer (props_fastplace.py) records its Kalshi-own-line scratches, heavy-favorite skips and
  "no exchange fill at or better than the book price" watches automatically and pushes at the end of each run; the AI props job does the
  same by playbook line. The push also writes a `filled` line for any pick we hold a fill on locally, so a fill not yet in the repo's
  placed.jsonl still beats an older scratch / not-fillable line. The tool refuses a scratch / not-fillable line on a pick we already hold.
- Tracker side: `sharp/record_outcomes.py` stamps `record_off` on props rows in bet_log (after board_status); `lane_tiers.in_record` then
  returns not-in-record with the reason; props_live applies the same call to its board copy. Every new path fails toward the old behaviour
  (unreadable file = nothing stamped).
- Page: the props card shows "scratched, not in the record" (PASS, no size) or "not fillable so far, not in the record" with the reason;
  bet-tracker rows show "not counted: scratched, Kalshi moved against ..." / "not counted: not fillable (limited market)" in the paper tab.

## Backfill (Dec 10-19), from the placer notes

Fills checked against placed.jsonl, the local placed_outbox (11 fills were not in the repo yet) and the memory notes (Sean's own book bets).
12 rows moved; each line in placer_outcomes.jsonl names the note it came from.

| Date (ET) | Row | Outcome | Result (1u flat) |
|---|---|---|---|
| 12/10 | Jackson LaCombe U1.5 SOG | not fillable (Novig full size past limit, ProphetX thin) | L -1.72 |
| 12/11 | Artemi Panarin U2.5 SOG | not fillable (DK only, low limits) | L -1.00 |
| 12/12 | Brandin Podziemski U2.5 threes | not fillable (every exchange past FD price) | L -1.11 |
| 12/14 | Tari Eason U1.5 threes | not fillable | L -1.28 |
| 12/17 | Dylan Holloway O0.5 assists | not fillable (DK only, exchanges past limit) | L -1.00 |
| 12/17 | Adam Fantilli O0.5 assists | not fillable (past limit) | L -1.00 |
| 12/17 | Jack Roslovic U1.5 SOG | not fillable (order got no fill) | L -1.00 |
| 12/18 | Trae Young U2.5 rebounds | not fillable | W +1.04 |
| 12/18 | Alex Sarr U6.5 rebounds | not fillable (no exchange line) | W +1.02 |
| 12/19 | Wendell Carter Jr U0.5 threes | not fillable (DK only, Novig past limit) | pending |
| 12/19 | Jake LaRavia U1.5 threes | not fillable (heavy favorite, every venue past -250) | pending |
| 12/19 | Austin Reaves U2.5 threes | scratched: Kalshi moved toward the Over 6.5 pts on his line | pending |

Left counted on purpose: Blake Coleman O0.5 assists (12/10; review: the 'books emptied at puck drop' note is after the real 7:00 start, so the call came too late to count). Not one of Sean's two cases: Cutter Gauthier (12/10), John Collins (12/16), R.J. Barrett and AJ Dybantsa (12/18)
were scratched by the OLD whole-game Kalshi rule, not a move on their own line (retired 12/19 1:30 AM); Kevin Huerter (12/16) was an
injury hold; Onyeka Okongwu (12/18) has no note. Sean can move any of them with `record_outcome.py <pick> --outcome ...`.
Rows Sean bet himself at a book (Kent Johnson, Ryan Hartman, Blake Coleman SOG, Maxim Shabanov, Charlie Coyle SOG 12/17, Drew Commesso,
Frank Nazar) and partial fills (Jake Guentzel $14 on Novig, Ace Bailey, Kyle Kuzma, Jake LaRavia rebounds) stay counted.
Independent review (disprove): the code fails toward the old record everywhere and no placed bet can drop out; it asked for Guentzel, Kuzma,
Nazar and Kirk Cousins to be added - checked, all four stay counted (Guentzel and Kuzma have fills, Sean bet Nazar at FanDuel, Cousins' lane is
paper). Fixed from the review: Coleman line removed, times compared after clean-up, place-journal fills joined by id, a failed outcome push
sends Sean one DM per 30 min. Known gap: three research scripts (record_card, weekly_rerank, tier_recheck) still read board status 'bet'.

## Effect on the live prop record (graded rows, 1u flat)

| | Before | After | Moved out |
|---|---|---|---|
| Dec 10-19, all live prop lanes | 25-36, -10.22u (61) | 23-29, -4.16u (52) | 2-7, -6.06u (9) |
| Tonight (Dec 19) | 3 rows ungraded | same 3 ungraded rows, now out | - |

Whole-history lane records that change: NHL shots on goal 33-37 -0.02u -> 33-34 +3.70u; NHL assists 5-9 -1.73u -> 5-7 +0.27u;
NBA threes (gap) 26-21 +6.33u -> 26-19 +8.72u; NBA rebounds pilot 5-4 +1.13u -> 3-4 -0.93u. The underdog back-to-back threes lane is
unchanged until tonight's three rows grade.

## Honest caveat

Dropping the rows we could not fill **flattered** the record here: they went 2-7 (-6.06u), so removing them adds about 6 units. That is
not random. A row is "not fillable" mostly because the exchanges had already moved past the book price, which is the market disagreeing
with us; those rows are adversely selected, so the record of what we actually bet now looks better than the signal as flagged. The record
now answers "how did the bets we could actually make do", not "how good is the flag". Keep reading the paper rows (still graded, labelled
not counted) when judging a lane, and watch whether the not-fillable rows keep losing: if they do, a lane's flagged record overstates what
is bettable.

## Tests and review

- tracker: tests/test_record_outcomes_1219.py (14: scratch out + dropped, not-fillable out with status kept, fill always wins, later
  filled/counts line wins, decision after the start ignored, no start, props rows only, bad lines / missing file, stale stamp cleared,
  paper lane keeps its own reason, board rows, backfill file well formed, latest line by cleaned time). Full suite: same 6 pre-existing environment errors as main
  (data/ not checked out locally), nothing new.
- Mac: tools/betting/tests/test_record_outcome_1219.py (6) + props_fastplace tests 35/35.
