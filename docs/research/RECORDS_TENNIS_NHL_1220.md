# Records: tennis counts ATP/WTA tour only; NHL sharp is tracked (Sean, Dec 20 ~2:30 AM ET)

Sean: "If the tennis first-set favorite wins weren't ATP or WTA matches they should be taken out of the tracked sample. Same with the other tennis systems. No Challenger matches in record." And: "Put NHL back in the sharp sample too — not fair not to have it and can monitor it easier. Any sport with a sharp sample needs to go in there."

## What changed

**1. Tennis records count ATP and WTA tour-level matches only, for every tennis lane, over the whole history** (`sharp/lane_tiers.py`).
- This covers every tennis lane: first-set favourite, serve favourite, serve dog, hot favourite, hot dog, and any sharp flag on a tennis match.
- Tour level means ATP or WTA main draw. Grand Slams and the tour finals count. These are out of the record: Challenger, WTA 125, ITF, qualifying, Next Gen and exhibitions, Davis Cup and Billie Jean King Cup, and any match whose level can't be confirmed.
- Excluded rows stay on paper. They are marked `lane_tier paper` with the reason `not ATP/WTA tour (tour level X)`, and the board labels them "not counted: not an ATP/WTA tour match".
- The level comes from the same source as before (`row_level`), checked in this order:
  1. The match's Kalshi series (`K_SERIES`, including the Dec 19 set-1 series such as `KXATPCHALLENGERSETWINNER`).
  2. The Dec 9 research rows.
  3. The event record.
  A lower level named anywhere wins.
- The named-tournament check now covers the whole history. Before, it only ran for matches from 12/10. Now a match needs a named tournament to count as ATP or WTA main. The name can come from the row, from its event record, from the same match in another record, or from the Dec 9 research row's Kalshi title.
- `in_record` excludes any tennis row whose `tour_level` is not `ATP main` or `WTA main`. `apply()` stamps `tour_level` on every tennis row, including sharp tennis flags.
- **Tennis rule-card records** (`sharp/tennis_watch.py` writes `tennis_watch.json`): `record`, `serve_record`, `hot_record` and `hotdog_record` now count tour-level matches only. These are the numbers on the board's tennis cards, such as "Tracker 71-24". The all-level numbers are kept as `*_all_levels`, for research only.
- **Bug fixed (it would have shown up when the season restarts).** The old check dropped any row whose `lane_why` text contained "tour level". The live note on a verified main-draw row reads "live 12/9 ...; tour level ATP main", so from 12/10 on, every real ATP or WTA main-draw first-set or serve-favourite row would have been left out of the record. None existed yet because of the off-season. The new level check replaces that string test.

**2. NHL sharp A/B/C are TRACKED** (`lane_tiers` section 18: `TRACKED_EXCLUDE_SPORTS = ()`).
- Tracked means the row counts in the record like a live lane: whole history, 1u flat, real-money size 0, never bet.
- `NO_ALERT_LANES` (sharp A NHL) now only stops the phone push. It no longer keeps a sharp lane out of the record.
- Every sport's sharp lanes now count in the record:
  - **Live (bet):** soccer A/B and NBA B.
  - **Tracked (counted, never bet):** NFL, college football, NBA A/C, college basketball, NHL, soccer C, and any new sport (MLB, WNBA, women's college basketball, MMA, tennis).
- Phone pushes: sharp A NHL still never pushes. Sharp B/C NHL flags still push, now with the line "TRACKED, NOT A BET (counted in the record only)".
- History labels: five Nov 7-16 hot-favourite Challenger rows that were 0.5u calls at the time now show as paper ("not ATP/WTA tour"), per Sean's "taken out of the tracked sample". That lane was already paper, so no record changes.
- Nothing new is bettable.
  - The tracked lanes are not in `LIVE_LANES`.
  - `bet_log.size_units` returns 0 for tracked rows.
  - The Mac side's `autobet_scope.is_tracked_row` refuses `lane_tier tracked`.
  - The sharp-row path (`soccer_sharp_check`) also allows only soccer sharp A/B.
  - `props_scan` and `props_fastplace` read prop lanes only (`ALLOWED_AUTO_LANES`), never sharp rows.

## Record before → after (bet_log built 2026-12-20T07:20:59Z, re-stamped with the new rules)

Bets tab (1u flat; favourite to win 1u, plus money risks 1u):

| Lane | Before | After |
|---|---|---|
| tennis_fs_fav | 30-14, +7.16u, +8.3% | 30-14, +7.16u, +8.3% (one ungraded row leaves: 12/9 Kouame vs Basile, level Unknown) |
| tennis_serve_fav | 13-2, +7.11u, +13.8% | same (all 15 are ATP/WTA tour) |
| Bets tab total | 310-173-2, +52.88u, +6.2% | same |

Tennis rule cards on the board (`tennis_watch.json`, risk 1u at the logged price):

| Card | Before (all levels) | After (ATP/WTA tour only) |
|---|---|---|
| First-set favourite | 71-24, +14.23u (95) | 30-14, +2.06u (44) |
| Serve favourite | 85-21, +4.77u (106) | 13-2, +2.23u (15) |
| Serve dog (paper) | 92-105, +1.30u (197) | 9-2, +8.68u (11) |
| Hot favourite (paper) | 40-25, -10.50u (65) | 9-3, +0.55u (12) |
| Hot dog (paper) | 19-43, -14.00u (62) | 0-6, -6.00u (6) |

The Bets tab already left out the Challenger rows (they were in `in_record` false since 12/19). What Sean saw was the rule card's "Tracker" line, which counted every level, including the 45 Challenger first-set rows graded by the 12/19 Kalshi set-1 fix.

Sharp flags tab (flat 1u a flag at the logged price):

| Lane | Before | After |
|---|---|---|
| sharp A nhl | not counted | 39-55, -18.96u, -20.2% |
| sharp B nhl | not counted | 2-7, -2.17u, -24.1% |
| sharp C nhl | not counted | 6-3, +3.59u, +39.9% |
| **Sharp tab total** | **393-355, +28.79u, +3.8%** | **440-420, +11.26u, +1.3%** |

The live rebuild after the push may move these by a row or two, because new games get graded between builds.

## To undo
- **NHL:** set `TRACKED_EXCLUDE_SPORTS = ('nhl',)`.
- **Tennis:** there is no single switch. The level check is `is_tennis_row` plus `tour_level` in `in_record`.

Tests: `tests/test_records_tennis_nhl_1220.py`. Older tests were updated where they pinned NHL as paper, or where they kept a history row with no tournament name as ATP main.
