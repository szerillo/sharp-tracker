# Lane reset, 12/9 (Sean via Kirk, Dec 9 17:53 ET)

Branch `lane-reset-1209`. Judging rule (Sean, Dec 8): tail lanes and systems on ROI at our price, 95% CI, n >= 30; CLV a diagnostic only;
props keep CLV vs Pinnacle as a primary check. Every record below is ROI at our price (the logged cost, fees in), flat 1u by the unit rule
(favourite to win 1u, plus money risk 1u), 95% bootstrap CI resampling whole games (`sharp/research/lane_stats.py`).

**Corrected 12/9 20:04 ET (Kirk).** Sean's "everything else stays paper" meant the paper rules not on his list stay paper; live lanes stay
live. The first version on this branch moved 36 live lanes to paper; that is undone.

What changes (promotions apply to games starting from **2026-12-10 15:00 UTC, 10 AM ET Thu 12/10**, after Kirk's merge; earlier games keep
the call they had):

- **Every lane live before the reset stays live with its own call** (31 lanes), except the two curves below. Tennis: live only at ATP main
  draws; no tennis lane was live before (all tennis paused since 12/2), so the only live tennis lane is the promoted 1st-set favourite.
  Serve dog stays paper at every level.
- **Promoted to live at 0.25u, existing caps:** NHL late Kalshi flow (`kalshi_nhl_flow`); tennis 1st-set favourite (`tennis_fs_fav`) at ATP main.
- **Sean's other list items keep their pre-reset tier** (listed below): home-dog fade and NBA 1H under stay live; bounce-back, bad-teams
  under and favourite vs bigger server stay paper.
- **Paper in every row (part 6):** `cfb_q1_under_curve` (was live), `nhl_p3_under_curve` (already paper). Real-money P&L on the board:
  +5.49u on 705 graded bets before; those two lanes held 49 of them at -5.52u (q1 20-24 -2.21u, p3 0-5 -3.31u); after: **+11.01u on 656**.
- **Retired:** 'stale book price' (`stale_book`, `stale_book_sb4`). No new rows; its 198 graded rows stay as paper.
- **NHL props split** into two live lanes, `nhl_saves_under_gap` and `nhl_sog_under_gap` (each bet_log row carries its lane; open rows in
  `props_live.json` carry `live: true`). Overs are not flagged. Backtest candidates (NHL assists gap, NBA points unders, NFL pass TDs) are paper.
- **Every paper lane stays paper.**

Live set after the reset (35): the 31 pre-reset live lanes kept, with `nhl_prop_under_gap` split in two, plus the 2 promotions
(`sharp/lane_tiers.py` `LIVE_LANES`; a test checks it against the pre-reset board).

Where it is enforced: `sharp/lane_tiers.py`, read by `sharp/bet_log.py` (category, size and board call, which the auto-bettor reads) and
`sharp/props_live.py`. The stale-book logger stops writing (`sharp/stale_live.py`). One engine fix from part 3: `sharp/systems.py` `prior_pending()`.

## Flag to Sean: his list items that did not pass (tier unchanged)

| Lane | Tier kept | Paper record (incl. replay rows) | Real-money rows | Why not promoted |
|---|---|---|---|---|
| fade the home dog, exchange (`xch_homedog_fade`) | live | n 167, +0.7% (CI -9.2 to +9.9) | n 77, -0.3% (CI -14.8 to +13.3) | real-money CI centered just below 0; actual fills -24.2% on 32 (slippage round) |
| NBA 1H under vs over teams (`nba_1h_under_hot_over`) | live (B) | n 6, +57.5% | n 1 | n under 30; no qualifying game since 11/22 |
| NHL home bounce-back (`nhl_bounce_home_ml`) | paper | n 26 with 16 replay rows, +5.7% (CI -26.9 to +36.6) | n 2 | n under 30 |
| NBA bad teams under (`nba_badteams_under`) | paper | n 13 with 4 replay rows, +19.0% | n 5 | n under 30 |
| tennis favourite vs bigger server (`tennis_serve_fav`) | paper | ATP main n 11, +8.1% | none | n under 30 at ATP main |

## Recommend paper (live lanes with the CI mostly below 0): Sean's call, not changed

Live lanes with 10+ graded rows and a 95% CI midpoint of -5% or lower:

| Lane | n | ROI | 95% CI |
|---|---|---|---|
| cfb_tt_under_curve | 57 | -18.5% | -42.7 to +5.7 |
| cfb_road_dog_low_total | 36 | -25.2% | -56.9 to +7.2 |
| nhl_early_home_fav_qual | 26 | -13.7% | -46.4 to +16.6 |
| cfb_homefav_7510_under | 15 | -34.1% | -73.9 to +17.1 |
| vrest8_1h | 14 | -32.5% | -74.0 to +22.2 |
| nhl_pl_dog_bigml | 12 | -23.0% | -70.6 to +29.7 |
| bounce15_1h | 11 | -45.9% | -100.0 to +6.2 |

Also live and losing on tiny samples: awfuldog 0-4, nfl_home_dog_7510 0-4, cbb_bigloss_vs_top5 0-1, nhl_pl_fav_gap 0-1.

Sharp CBB, CFB and NHL: Sean called them profitable, but none was live before the reset (no real-money board call in the 14 days before),
so they stay as they were (paper). Records: sharp B CBB and A CBB are in the lane table. Going live there is a new promotion: Sean's call.

Also for Sean: 8 of the bounce-back's 18 triggers since the rule went live were cancelled by the 11/18 conflict rule, 7 of them against the
home-dog fade (same game, other side). That is the rule working as designed, so it is not changed.

## Missed-flag audit (part 3)

`sharp/research/missed_flags.py`: each rule replayed exactly as the engine fires it today over every regular-season final of the last 60
days (stored season logs, records as of each start), matched to the fills ledger; causes read from 409 saved engine runs.

| Rule | Replay triggers | Filled | Missed | Causes |
|---|---|---|---|---|
| nhl_bounce_home_ml | 33 | 10 | 23 | 15 before the rule existed (first fired 11/5); 8 flagged then cancelled by the conflict rule (filter) |
| nba_badteams_under | 13 | 9 | 4 | 3 rule drift (definition changed 11/14 to Bet Labs exact); 1 conflict cancel (filter) |
| nba_1h_under_hot_over | 18 | 6 | 12 | 11 before the rule existed (first fired 10/30); 1 rule drift / input (HOU @ DAL 10/31, never shown by the engine) |

Why they looked quiet: bounce-back and bad-teams DID flag (bounce 4-0 since 12/1, bad-teams 2 open for 12/11), but both have been paper
since 11/24, so they sat in the paper drop-down, not on the bet list. The 1H rule has simply had no qualifying game since 11/22.
No scheduler or data-gap misses. Fixed on the branch: NHL rows fired while the team's previous game was still being played, on the stale
last result, and were voided an hour later (NYR 12/6, NYR 11/29, DAL 11/16); `prior_pending()` now blocks the fire until that game is final.
Replay rows (marked `replay: true`, priced at the voided fill's price, the Odds API US-book snapshot before the start, or the DK closing
total at -110, each labelled) join the rule's sample in the gate; the 1H replay rows have no stored 1H line and are not graded.
Full list: `docs/research/MISSED_FLAGS_1209.md`.

## Tennis by tour level (part 1)

Level source, in order: Kalshi's settled market for the match (series and match text), then the tracker's own event record (ESPN round,
tournament name); ESPN lists WTA 125 events under tour 'wta', so a WTA event counts as main only when Kalshi lists it in its WTA main-draw
series. 46 of 486 rows Unknown. Pooled across every tennis lane:

| Level | Pooled record | Eligible |
|---|---|---|
| ATP main | n 62, +13.9% (CI -1.1 to +27.3) | yes |
| WTA main | n 26, -1.4% | no: n under 30 |
| Challenger (ATP Challenger + WTA 125) | n 284, -4.5% (CI -13.4 to +4.4) | no: CI centered below 0 |
| Qualifying | n 30, -17.7% (CI -46.4 to +7.6) | no |
| Team event / Unknown | n 4 / n 27 | no |

Sean's read holds: 314 of 433 graded tennis rows were Challenger or qualifying, and that is where the losses are (serve dog: Challenger
109 bets -11.1%, qualifying 18 bets -54.7%). Surface splits are in `docs/research/TENNIS_LEVELS_1209.md` (many WTA 125 cities are not in the
surface map, so those cells say Unknown).

## Sharp signal drivers (part 4)

686 graded Polymarket flags, fit on the first 60% by flag time, test on the last 40%; 30 candidate cells (tier, sharps agreeing, time to
start, line move at the flag, market, price band, home / away, favourite / dog) tested once; Holm at 0.05. **No split survives.** By sport, all
flags: soccer +6.4% (fit +24.4%, test -18.6%), CBB +1.8%, CFB +3.7%, NBA -3.5%, NFL -4.5%, NHL -24.7% (fit -36.4%, test -6.6%). Nothing
here supports promoting a sharp slice. `docs/research/SHARP_DRIVERS_1209.md`.

## NHL props split (part 5)

| Rule | Forward | CLV vs Pinnacle | Backtest at FD / DK / Caesars |
|---|---|---|---|
| saves under | n 5, 4-1, +48.7% | +1.01 pts, n 2 | 77 bets, +21.9%, 4 of 4 seasons positive |
| saves over | none (the scanner flags unders only) | none | 73 bets, -3.7% |
| SOG under | n 52, 28-24, +13.9% (CI -14.4 to +42.0) | +1.55 pts, n 25, beat 23 | 854 bets, +4.9%, 2 of 4 seasons |
| SOG over | none | none | 1,159 bets, -7.4% |

All four are paper. Candidate prop rules from the backtest cells (US books, 200+ bets, 3+ positive seasons), paper only: NHL assists price gap
EV 4%+ (489, +19.2%), NBA points unders (2,535, +2.3%), NBA all-market unders (10,617, +1.7%), NFL pass TDs (234, +6.9%) and the rest in
`docs/research/PROPS_SPLIT_1209.md`.

## Replay diff (before merging)

Two checks, both in `docs/research/LANE_RESET_1209_replay.md`: the reset applied to main's bet_log built 2026-12-10 00:48 UTC (7,756 rows
from the last 30 days plus upcoming: 46 changed, all `cfb_q1_under_curve` 40 and `nhl_p3_under_curve` 6, 0 unintended), and the real
`bet_log.py`, old code vs new, on the same inputs built 01:08 UTC (59 changed rows: q1 40 + 11 older, p3 6 + 2 older; 0 unintended; every
pre-reset live lane and every paper lane identical). No promoted row shows yet because no Kalshi flow or tennis row exists for a game after
the reset time; with the reset time moved to 01:30 UTC as a dry run, the same pipeline turned 2 Kalshi flow rows and 1 ATP-main
1st-set-favourite row into 0.25u bets and left a non-ATP-main 1st-set-favourite row on paper.

## Files

- `sharp/lane_tiers.py`, `sharp/bet_log.py`, `sharp/props_live.py`, `sharp/stale_live.py`, `sharp/systems.py`
- `sharp/research/`: `lane_stats.py`, `tennis_levels.py`, `missed_flags.py`, `sharp_drivers.py`, `props_split.py`, `lane_reset_report.py`, `lane_reset_replay.py`
- `tests/test_lane_reset_1209.py`
- Tables: `docs/research/LANE_RESET_1209_tables.md` (every lane, before / after), and the part files named above.
