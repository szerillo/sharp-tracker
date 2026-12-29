# Board: actionable layout + 90/60-minute prop pre-check (Dec 20)

Sean, Dec 20 ~1 AM: "Make the board more actionable; a lot of stuff we aren't betting gets left up there. Maybe instead of individual
flags we sort Systems + Sharp by flags so it's clearer. Queue up the B2B props and other time-limited props ahead of time so at the
first check we see the curve right away. Precheck them 90 mins out, then confirm 60 mins out."

## Decisions

1. **One rule decides what is a bet.** The page now runs the same verdict as `tools/betting/rec_filter.py` (the Dec 18 board-rec rule):
   BET / WATCHING / HELD / PAPER / BLOCKED / STARTED. It is a line-by-line port in `portal/act_now.js` (hard flags, soft flags,
   alert_filter.classify, lane_gate). Only the player-line Kalshi read for props cannot run in a browser; the placer still runs it
   before every order, and the row says so.
2. **Today's bets page, top to bottom:**
   - **ACT NOW** (always open): only rows with verdict BET that are not held and have not started, plus live-lane prop rows on
     `props_live.json` (not scratched, not placed yet) and pending expert picks (private page only since 12/26). Grouped **Systems / Sharp / Props /
     Experts**, each sorted by start. Every row: the bet, stake, best venue and price, good-to price, minutes to start, what is
     against it in plain words. Solid blue BET flag. Empty state: "Nothing to bet right now" and the next scheduled check.
   - **COMING UP** (always open): queued time-limited props. Every NBA game today is listed with its back-to-back / underdog
     status and the live prop lanes that can fire on it. From 105 minutes out the props job takes ONE pre-check per game
     (about T-90): Pinnacle fair, best book price, edge, which books list the line, Pinnacle quote age, and whether the row would
     qualify right now. The bet itself is still decided at the T-60 flag (CONFIRM), unchanged: the timing study
     (research/process/TIMING_WINDOWS_2026-12-19.md) says the 1-hour flag is right and placement stays at the flag.
     The pre-check is information only: it writes its own file and no placer reads it.
   - **NOT BETTING** (collapsed): one line per lane, split Systems / Sharp / Props / Market watch, with today's count and the reasons
     (paper lane, tracked only, Kalshi moved the other way, a system on the other side, not fillable, scratched, watching only...).
     Tap a lane to see its rows. Rows that have started or settled are gone (the Bet tracker keeps them).
   - Already placed: one line with the count, link to the Bet tracker.
   - The old detailed board (Card / Not betting right now / offers) is one tap away ("Detailed view"), unchanged.
3. **Flags carry the meaning, not color** (Dec 15 colorblind spec + Dec 17 racing flags): BET = solid blue flag + word BET; WATCHING /
   PAPER / TRACKED = hollow flag + word; NO / BLOCKED = black flag + word. Blue, orange, black, grey only. Every flag has its label.
4. **Phone first:** ACT NOW rows are cards (one column under 700 px), no wide tables, tap targets 40 px+.

## What does NOT change
- No field any placer reads is changed or removed. `props_live.json`, `bet_log.json`, `curve_live.json` keep every field; the only
  new data file is `data/state/props_precheck.json` (new, read by the page only).
- No lane, window, stake, cap or record rule changes. The T-60 flag and placement timing are unchanged.
- `sharp/board_check.js` keeps its promise ("every sized open bet has a row on the page"): a BET row must be visible in ACT NOW; a
  sized row the page does not bet must be listed under NOT BETTING with its reason (counted as shown, not bet).

## Pre-check (sharp/props_precheck.py)
- Called at the end of `sharp/props_live.main()` inside try/except, after the board is written; a failure cannot change the board.
- Queue: from `data/nba/schedule.json` only (no API cost): today's NBA games in the next 18 hours, which team is on the second night of
  a back-to-back (same rule as the live lane: `props_paper_1217.played_day_before`).
- Pre-check: once per game when it is 61-105 minutes out. One Pinnacle game-line call per pass (only when a game is due) and one event
  odds call per game (threes, rebounds, points; Pinnacle + FD / Caesars / DK). Same lane filters as the live lanes
  (`props_paper_1217.LANES[lane]['when']`, `player_tags`, `context`). Roughly 1 + 1 per NBA game per day in credits x markets.
- Writes `data/state/props_precheck.json` only. Asserts it never writes props_live / bet_log / any log the placers read.
- Exchange depth (Novig / Kalshi / Polymarket / ProphetX) is not readable from GitHub Actions without keys; the placer checks it at
  T-60. The pre-check lists the sportsbooks that hang the line.

## Dec 23 update (Sean)
- **Today / All is back** on the Action view, above the summary line. Default All; one tap to Today (games starting before the next
  6 AM ET, the same cut as the Detailed view). The choice is kept per device (localStorage key `awc-an-when`; if storage is blocked it
  holds for that tab). It filters Act now, Coming up and Not betting (Already placed and Skipped too). Display only. board_check loads
  the page fresh, so it always sees All.
- **"Paper signals we're watching"** is a section at the bottom of both views: one collapsed line per paper signal, tap for the full
  numbers. The System + expert agreement summary (and its "Show them first / Normal order" toggle) moved there from the top. The
  per-row EXPERT AGREES badge is unchanged. To add a new signal, push `{id, line, body}` to `PAPER_SIGNALS` in index.html.
