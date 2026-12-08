# Live tiers against the stricter bar (12/8)

Recommend only. No tier, size, schedule or auto-bet change was made.

- **Script:** `sharp/research/tier_recheck.py`, which states the verdict rules in its docstring.
- **Input:** `data/state/bet_log.json` at commit c525a9aa57 (built 2026-12-08T04:47:04Z).
- **Output:** `data/research/tier_recheck_2026-12-08.json` and the table below. The table is also saved as `docs/research/TIER_RECHECK_2026-12-08_table.md`.
- **Re-run:** `git show c525a9aa57:data/state/bet_log.json > bl.json && python3 sharp/research/tier_recheck.py bl.json out.json out.md --all-closes` (12/8: `--all-closes` reproduces this table; the default now reads Pinnacle closes only)

## Bar and method

**The bar.**
- Out of sample only.
- 100 or more bets.
- ROI t or CLV t of at least 3 after vig.
- Trials counted. The deflated p is the number of trials times the one-sided p, and it must be 0.05 or less. With 257 trials, that means a t of about 3.6.

**The rows.** Every row the board called a real-money bet, as it was placed. Rules later demoted stay in, so nothing is filtered with hindsight.
- Every row was logged forward, after the evidence behind its tier was fixed.
- Units are at the board's size and price, with fees included.
- Favorites are bet to win the size; plus-money bets risk it.
- t-stats are clustered by game. No t is computed under 10 rows.

**Verdicts, fixed before the run:**
- **PASS:** clears the bar, with ROI above 0.
- **FAIL:** 100 or more bets with ROI at or below 0, or an ROI t of -2 or lower. The recommendation is paper; Sean decides.
- **WATCH:** anything else.

## Table

Input: bet_log.json built 2026-12-08T04:47:04Z; 708 rows the board called bets. Trials counted: 257.

| Lane | Live now | n | Record | Units | ROI | ROI t | CLV pts (n) | CLV t | Verdict (deflated p) |
|---|---|---|---|---|---|---|---|---|---|
| Tracker system A | yes | 103 | 59-44 | +6.11 | +13.7% | 1.29 | +0.58 (51) | 1.5 | WATCH (1.0) |
| Tracker system B | yes | 45 | 25-20 | -0.91 | -3.7% | 0.23 | -1.00 (41) | -1.47 | WATCH (1.0) |
| Tracker lean C | yes | 164 | 102-62 | +1.08 | +1.5% | 0.28 | -1.31 (150) | -5.03 | WATCH (1.0) |
| Bet Labs live systems | yes (tier C from 11/19; Bet Labs tiers from 2026-11-26) | 27 | 14-13 | -0.07 | -0.9% | 0.07 | -1.03 (26) | -1.69 | WATCH (1.0) |
| Soccer sharp A/B | yes (from 2026-11-21) | 82 | 39-43 | -0.02 | -0.1% | -0.2 | -0.83 (74) | -2.71 | WATCH (1.0) |
| NBA sharp B | yes (from 2026-11-24) | 15 | 11-4 | +2.05 | +28.2% | 1.45 | +0.37 (14) | 0.58 | WATCH (1.0) |
| Tennis (serve dog) | paused from 2026-12-02 | 112 | 57-55 | -5.39 | -12.3% | -0.84 | -1.76 (108) | -6.99 | FAIL (1.0) |
| Props lane | yes | 84 | 48-36 | +4.11 | +18.3% | 1.66 |  |  | WATCH (1.0) |
| MMA lean C | yes | 7 | 6-1 | +1.25 | +37.8% | None | +0.61 (3) |  | WATCH (1.0) |
| Sharp flags, other sports (before the 11/10 paper switch) | no (paper) | 42 | 19-23 | -3.76 | -18.1% | -1.02 | +0.11 (29) | 0.21 | WATCH (1.0) |
| Expert tails | not in this repo |  |  |  |  |  |  |  | NOT TESTED HERE |

Rules inside the tracker, Bet Labs, props and MMA lanes:

| Lane / rule | First-last | n | Record | Units | ROI | ROI t | CLV pts (n) | CLV t | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Bet Labs live systems / cbb_under_good_over_drop | 2026-11-24 to 2026-12-03 | 9 | 7-2 | +1.24 | +51.2% | None | -0.13 (9) |  | WATCH |
| Bet Labs live systems / cfb_road_dog_low_total | 2026-11-21 to 2026-11-28 | 7 | 1-6 | -1.34 | -71.3% | None | -1.14 (6) |  | WATCH |
| Bet Labs live systems / nhl_pl_dog_bigml | 2026-11-26 to 2026-12-06 | 4 | 2-2 | -0.19 | -15.9% | None | -3.32 (4) |  | WATCH |
| Bet Labs live systems / bounce15_1h | 2026-11-29 to 2026-12-06 | 2 | 0-2 | -0.56 | -100.1% | None | -1.25 (2) |  | WATCH |
| Bet Labs live systems / nba_under_good_home_over_small | 2026-11-20 to 2026-11-24 | 2 | 1-1 | -0.01 | -1.0% | None | -1.28 (2) |  | WATCH |
| Bet Labs live systems / nba_1h_under_hot_over | 2026-11-22 to 2026-11-22 | 1 | 1-0 | +0.25 | +90.5% | None | -2.75 (1) |  | WATCH |
| Bet Labs live systems / nhl_pl_fav_strong_opp | 2026-11-21 to 2026-11-21 | 1 | 1-0 | +0.28 | +112.8% | None | -2.64 (1) |  | WATCH |
| Bet Labs live systems / cfb_road_streak_dog | 2026-11-21 to 2026-11-21 | 1 | 1-0 | +0.25 | +98.0% | None | +5.00 (1) |  | WATCH |
| MMA lean C / mma_steam_fav | 2026-11-07 to 2026-12-05 | 7 | 6-1 | +1.25 | +37.8% | None | +0.61 (3) |  | WATCH |
| Props lane / nhl_prop_under_gap | 2026-11-07 to 2026-12-04 | 50 | 28-22 | +2.25 | +17.1% | 1.16 |  |  | WATCH |
| Props lane / nba_threes_under_gap | 2026-11-07 to 2026-12-02 | 34 | 20-14 | +1.85 | +20.0% | 1.2 |  |  | WATCH |
| Tracker lean C / xch_homedog_fade | 2026-11-14 to 2026-12-07 | 73 | 52-21 | -0.40 | -0.9% | 0.08 | -0.85 (73) | -6.64 | WATCH |
| Tracker lean C / cfb_tt_under_curve | 2026-11-07 to 2026-12-05 | 15 | 5-10 | -1.46 | -34.7% | -1.6 | -3.69 (6) |  | WATCH |
| Tracker lean C / cfb_homefav_7510_under | 2026-11-07 to 2026-12-05 | 14 | 5-9 | -1.09 | -29.5% | -1.2 | -0.69 (13) | -0.56 | WATCH |
| Tracker lean C / nba_ats_hot_home | 2026-11-07 to 2026-11-22 | 13 | 8-5 | +0.62 | +17.1% | 0.59 | +0.05 (13) | 0.04 | WATCH |
| Tracker lean C / nhl_p1_spread_curve | 2026-11-08 to 2026-12-04 | 12 | 7-5 | -0.20 | -3.8% | -0.38 | -3.96 (11) | -18.61 | WATCH |
| Tracker lean C / nba_bigfav_over | 2026-11-07 to 2026-11-22 | 9 | 4-5 | -0.33 | -13.5% | None | +0.14 (9) |  | WATCH |
| Tracker lean C / nhl_skid_fade_road | 2026-11-06 to 2026-11-22 | 9 | 8-1 | +2.40 | +68.2% | None | -1.33 (8) |  | WATCH |
| Tracker lean C / nba_roadtrip_over | 2026-11-20 to 2026-11-24 | 5 | 3-2 | +0.19 | +13.6% | None | -7.82 (5) |  | WATCH |
| Tracker lean C / nba_badteams_under | 2026-11-09 to 2026-11-21 | 5 | 4-1 | +0.75 | +52.1% | None | +2.00 (5) |  | WATCH |
| Tracker lean C / cbb_1h_total_curve | 2026-11-10 to 2026-11-24 | 2 | 2-0 | +0.50 | +86.8% | None | -1.27 (2) |  | WATCH |
| Tracker lean C / nhl_loss_streak_over | 2026-11-20 to 2026-11-22 | 2 | 2-0 | +0.51 | +97.0% | None | -7.38 (2) |  | WATCH |
| Tracker lean C / nhl_bounce_home_ml | 2026-11-06 to 2026-11-16 | 2 | 1-1 | +0.00 | +0.0% | None | -1.92 (2) |  | WATCH |
| Tracker lean C / nfl_road_dog_7510 | 2026-11-22 to 2026-11-22 | 1 | 0-1 | -0.27 | -99.8% | None | -1.22 (1) |  | WATCH |
| Tracker lean C / cfb_day_over | 2026-11-21 to 2026-11-21 | 1 | 1-0 | +0.25 | +90.9% | None |  |  | WATCH |
| Tracker lean C / nhl_p3_under_curve | 2026-11-20 to 2026-11-20 | 1 | 0-1 | -0.39 | -100.1% | None |  |  | WATCH |
| Tracker system A / cfb_q1_under_curve | 2026-11-07 to 2026-11-29 | 44 | 20-24 | -2.21 | -12.1% | -0.71 |  |  | WATCH |
| Tracker system A / cfb_wind14 | 2026-10-31 to 2026-11-28 | 22 | 14-8 | +3.73 | +41.2% | 1.27 | -0.28 (21) | -0.58 | WATCH |
| Tracker system A / wind1014 | 2026-11-01 to 2026-12-07 | 18 | 14-4 | +3.74 | +48.8% | 2.63 | +1.67 (16) | 2.42 | WATCH |
| Tracker system A / nba_under_good_home_over | 2026-11-01 to 2026-12-01 | 16 | 11-5 | +2.45 | +31.2% | 1.46 | +1.17 (12) | 1.5 | WATCH |
| Tracker system A / awfuldog | 2026-11-08 to 2026-11-08 | 3 | 0-3 | -1.60 | -100.0% | None | -2.51 (2) |  | WATCH |
| Tracker system B / nhl_early_home_fav_qual | 2026-11-01 to 2026-11-26 | 16 | 9-7 | -0.67 | -6.1% | -0.16 | -0.72 (16) | -1.45 | WATCH |
| Tracker system B / wind1014_1h | 2026-11-01 to 2026-12-07 | 14 | 12-2 | +3.96 | +66.8% | 3.5 | +0.28 (14) | 0.55 | WATCH |
| Tracker system B / vrest8_1h | 2026-11-03 to 2026-12-06 | 11 | 4-7 | -1.27 | -26.1% | -0.98 | -3.03 (11) | -1.32 | WATCH |
| Tracker system B / nhl_p3_under_curve | 2026-11-09 to 2026-11-12 | 4 | 0-4 | -2.92 | -100.0% | None |  |  | WATCH |

## Reading it

**No live lane passes.** The closest is tracker system A: 103 bets, +13.7%, t 1.29. That is far from t 3.6.

**FAIL: Tennis (serve dog).**
- 112 bets, -12.3%, CLV -1.76 pts (t -6.99).
- Auto-betting has been paused since 12/2. The recommendation is to keep it on paper.

**WATCH, but pointing the wrong way.** None of these is a FAIL under the fixed rules:
- **Tracker lean C:** 164 bets, +1.5%, but CLV t -5.0. The largest rule in it, `xch_homedog_fade`, is 73 bets, 52-21, -0.9%, CLV t -6.6.
- **Soccer sharp A/B:** 82 bets, -0.1%, CLV t -2.7. It becomes a FAIL at 100 bets if ROI is still at or below 0.
- **Bet Labs live systems:** 27 bets, -0.9%.

**WATCH, positive but small:**
- Tracker system A: +13.7%.
- Props lane: 84 bets, +18.3%, t 1.66, no Pinnacle close for props.
- NBA sharp B: 15 bets, +28.2%.
- MMA: 7 bets.
- `wind1014_1h`: t 3.5 on 14 bets, below the 100-bet floor.

**Not tested here:** expert tails. Capper tails are not in this repo; they are covered by H7.

**Decision for Sean.** Taken literally, a bar every live tier must clear would send every lane to paper, because none clears it. The recommendation is:
- Use the bar as the gate for promotions only.
- Demote live lanes only on FAIL.
- Re-read soccer sharp and lean C when each reaches 100 bets past this date.
