# Weekly rule recheck (12/22)

Scheduled run. No tier, rule, wind setting or workflow was changed. Everything below is a recommendation for Sean.

- Replay ROI is percent at Pinnacle's close, flat 1u. Bet Labs rows come from `data/betlabs/records.json` (pulled 12/21 11:59Z): Sean's saved screens, Bet Labs' own lines. "Recent" = the last 6 seasons in that file.
- "Forward" is the committed `bet_log.json` (built 12/22 09:41Z), games started before 12/22 05:00Z, dropped rows left out, graded flat 1u (favourite to win 1u, plus money risk 1u). z = units over their expected spread if every bet wins at its price. "Week" = games 12/15 to 12/21 ET. For live lanes the record is the board's record (`in_record`, the lane's current entry rule over its whole history, Sean 12/19); where that differs from every logged row both are shown.
- Wind rules: since 12/17 the board counts only games Bet Labs counted. Held bets that lapsed are not graded in `bet_log` (BAL @ PIT 12/20 won, CHI @ MIA and ATL @ CLE 12/13 lost). The paper fills in `fills.jsonl` count every fill; both are shown.
- Replays rebuilt today from repo data (no Odds API credits): `odds_db.py`, `rule_replay.py`, `deriv_split.py`, `nba_under_reconcile.py`, `nba_1h_reconcile.py`, `nfl_replay.py`, `nfl_1h_replay.py`, `cfb_replay.py`. Regenerated data files were not committed.
- `nfl_1h_replay.py` still ends 2026-02-08, so the 1H rules have no 2026-27 replay rows ("2026" in its output is the 2025-26 postseason). Curve and prop rules have no replay script in the list; their backtests are quoted from the last saved test.
- Tier convention: B if positive every season; C if one season is negative; A only over a long sample; paper when it only partly fits or our own replay is flat or negative; an edge only at its exact thresholds is at most C; under ~30 forward bets does not move a tier.

## Conflicts to flag

1. **Tier convention vs TIER_RULES v2.** Sean's 11/18 and 11/25 rulings make the full Bet Labs backtest the primary evidence; a rebuild of ours on other data "does not move the tier". The run's convention leans on our replay. As before, rules Sean has ruled on with nothing new since are a hold.
2. **Two tier sources still disagree.** `sharp/lane_tiers.py` decides what is live. `EVIDENCE` in `systems.py` still lists nhl_pl_dog_bigml as A (paper since 12/17), nba_under_good_home_over_small as A (paper since 12/18) and cfb_road_dog_low_total as B (paper since 12/9); `curve_live.py` still lists cfb_tt_under_curve as C (paper since 12/9). Nothing is mis-sized because lane_tiers wins, but the rule cards read wrong.
3. **Wind rule input.** The run grades the OM + MSW blend. Since 12/17 the live wind rules fire and are graded on the Bet Labs pull; MySportsWeather, then Open-Meteo, is only the fallback.
4. **Sharp C start.** The run says 11/8; the first graded row is 11/10 01:00Z.

## Last week's board faults

1. Board job dropping rows: fixed 12/16 (`39d6b8b`). Today all 4,761 non-watch rows have a sport.
2. Held wind bets that lapse: superseded by Sean's 12/17 ruling (Bet Labs decides the record). Not a fault now, but the board's wind record and the money actually held differ (see the wind rows).
3. Monday weekly.yml: ran 12/21 (`wx_accuracy.json` built 12/21 22:29Z). The airport-download fault remains: the committed cache holds 235 of 395 games as failed downloads, so the committed file grades 147 games. Retried here (1.5 s between calls): 357.

## Proposed, waiting on Sean

| rule | now | proposed | reason |
|---|---|---|---|
| nhl_early_home_fav_qual | B | **C** (unchanged since 12/8) | one negative season: ours 2026-27 21-25 (-21.2%, 46) after six positive. Bet Labs 2026-27 49-30-1 (+3.7%), 4 of 6 recent. Forward 13-13 (-13.7%, 26). The game-24 window is closed, so nothing fires until next season |
| mnf_1h | B | **paper** (unchanged since 11/24) | the trigger is a kickoff slot (not a mechanism); our 1H replay 33-28 (+6.4%) has 2024 at -25.1%; Bet Labs 2026 now 6-6 (-5.0%) and 3 of 6 recent (was 4 of 6). No forward fires |

Done since 12/15: nhl_pl_dog_bigml to paper (12/17, as proposed). Also moved by Sean, not proposed here: nba_under_good_home_over_small to paper (12/18), kalshi_nhl_flow to paper (12/16), nhl_sog_under_gap to paper (12/19), NHL assists to forwards only with no back-to-backs (12/19), nfl_rain_under live at 0.25u (12/18). **Nothing earns an up move.**

## Already ruled (hold; convention would read lower)

| rule | tier | convention reading | why hold |
|---|---|---|---|
| nhl_pl_fav_gap | A | B or C (Bet Labs 4 of 6 recent) | Sean 11/25. Ours +18.9%, 6 of 7 positive; Bet Labs 2026-27 15-11 (+60.4%) |
| nhl_pl_fav_strong_opp | A | C, now leaning paper (ours 2023-24 -18.9%, 2026-27 -8.7% on 29; was -5.4% on 28) | Sean 11/25. Bet Labs 2026-27 31-34 (+29.4%). Worth a look if ours stays negative at season end |
| wind1014_cold | A | paper (cold band 28-27-1, -1.4%) | Sean 11/25 |
| cfb_wind14 | A | C (ours +2.1%: 2024 -32.7, 2026 -2.0) | Bet Labs 2026 17-9 (+25.0%), 5 of 6 recent |
| awfuldog | A | C (ours 2021 -3.8%) | Bet Labs 2026 5-2-1, 6 of 6 recent |
| nba_under_good_home_over | A | paper on our replay (0.5+ drop +0.8%, three negative seasons); B on Bet Labs picks at Pinnacle | Sean 11/25. Bet Labs picks at Pinnacle 213-174 (+7.4%), 5 of 6 recent; 2026-27 strong on both tests |
| cbb_under_good_over_drop | B | paper (ours -4.6%, 2 of 6 full seasons) | Sean 11/25. Bet Labs 2026-27 29-19 (+16.1%), 3 of 6 recent |
| bounce15_1h | B | paper (our 1H 52-59, -10.5%) | Sean 11/25. Bet Labs 2026 16-10 (+17.3%), 4 of 6 recent |
| cfb_road_streak_dog | B | paper (ours -2.2%, 2024-26 all negative) | Sean 11/25. Bet Labs 2026 7-3-1 |
| nba_1h_under_hot_over | B | C or paper (Bet Labs picks at Pinnacle's 1H line 85-90, -5.9%) | Sean 11/25. Bet Labs 2026-27 13-4 |
| cbb_bigloss_vs_top5 | B | C | Sean 11/18. Bet Labs 2026-27 0-2, 4 of 6 recent |
| wind1014_1h, vrest8_1h | B | C | Sean 11/18 |

## Live rules

| rule | tier | replay by season | forward (flat 1u) | rec |
|---|---|---|---|---|
| wind1014 | A | Open-Meteo 3h avg 171-107-3, +19.2%: 2020 +1.7, 2021 +17.2, 2022 +34.6, 2023 +24.7, 2024 -11.3, 2025 +40.1, 2026 +31.7 (28). Neighbours 15-19 +8.8%, 6-9 -7.1%. Bet Labs 2026 25-12 (+29.8%), 5 of 6 recent | board (Bet Labs counted) 11-4, +44.0%, z +1.74 (15); paper fills 20-7 (12/21 checkpoint) | hold |
| cfb_wind14 | A | NASA 14+ 219-193-5, +2.1%: +16.1, +15.2, +3.8, +7.2, -32.7, +7.1, 2026 -2.0 (44); 10-13 band +4.9% | board 4-4 (8); paper fills 16-9 | hold (already ruled) |
| awfuldog | A | 48-37-1, +8.1%: +6.8, -3.8, +29.0 (3), +2.8, +13.4, +27.2, 2026 -2.8 (4); -7 to -13 band -5.2% | 0-4 | hold (already ruled) |
| nba_under_good_home_over | A | ours (0.5+ drop) 229-214-7, +0.8%: -3.5, +1.3, -3.3, +7.5, -13.8, +1.7, 2026-27 +38.8 (31); 1.5+ drop +8.1% (324); Bet Labs picks at Pinnacle 213-174, +7.4%; Bet Labs 2026-27 20-8 (+37.2%), 5 of 6 recent | 13-5, +42.4%, z +1.83 (18) | hold (already ruled) |
| nhl_pl_fav_gap | A | 84-112, +18.9%: +38.0, +5.9, +16.5, -1.6, +50.6, +12.0, +14.0 (8) | 0-1 | hold (already ruled) |
| nhl_pl_fav_strong_opp | A | 133-220, +5.0%: +15.7, +10.2, +1.2, -18.9, +20.7, +3.1, -8.7 (29) | 3-5, +5.4% | hold (already ruled) |
| wind1014_cold | A | cold band 28-27-1, -1.4% (56) | 0-1 | hold (already ruled) |
| wind1014_1h | B | 1H 10-13 mph 56-51, +1.3%: 2023 -15.2, 2024 -9.9, 2025 +46.1; 14 mph 8-4. Bet Labs 2026 19-14 (+9.3%), 4 of 6 recent | board 7-3, +35.0% (10); paper fills 16-4 | hold |
| vrest8_1h | B | 1H 100-88, +3.8%: +3.7, -1.2, +1.5 (normal week -16.1%); full game 2025 -27.8%, 2026 -2.0% (33). Bet Labs 2026 19-13 (+12.4%), 5 of 6 recent | 9-10, -10.7% (19) | hold |
| mnf_1h | B | 1H 33-28, +6.4%: +31.1, -25.1, +16.1; full game 2026 +23.4% (14); Bet Labs 2026 -5.0% | none | **down to paper** |
| bounce15_1h | B | 1H 52-59, -10.5%: -18.3, -10.2, -8.1; full-game cousin 2026 +0.3% (25) | 6-8, -16.7% (14); week 2-0 | hold (already ruled) |
| nba_1h_under_hot_over | B | Bet Labs picks at Pinnacle 1H 85-90, -5.9%: 2023 -22.4, 2024 +8.7, 2025 -1.6 | 5-1 | hold (already ruled) |
| nhl_early_home_fav_qual | B | 286-172, +5.5%: +2.9, +13.8, +5.9, +10.2, +3.7, +11.5, 2026-27 -21.2 (46) | 13-13, -13.7% (26) | **down to C** |
| cfb_hot_over_low_total | B | non-conference 117-70-3, +20.2%: 2021 +19.1, +22.7, +26.4, +18.1, +13.4, 2026 +21.6 (49); conference 37-38, -5.0%; Bet Labs 2026 16-7 (+32.5%) | none | hold (short of A's long-sample bar) |
| cbb_bigloss_vs_top5 | B | not replayable (AP ranks); Bet Labs 2026-27 0-2 | 0-2 | hold (already ruled) |
| cfb_road_streak_dog | B | 224-221-11, -2.2%: +4.7, +5.9, +5.2, +3.7, -10.3, -9.6, -7.2 | 5-4 (9) | hold (already ruled) |
| cbb_under_good_over_drop | B | 508-507-12, -4.6%: +19.8, +1.8, -7.8, -12.3, -18.5, -0.6, 2026-27 +12.3 (23); no-drop control -0.6% | 13-7, +28.1% (20) | hold (already ruled) |
| nfl_rain_under | B, 0.25u | live 12/18, pre-registered stop at 40 bets | no fires yet | hold |
| nfl_home_dog_7510 | C | 49-28-2, +19.4%: +36.5, -3.8, +13.1, +16.4, +56.3 (6), +32.5, 2026 -18.8 (8); all dogs 7.5-10 +7.6%; Bet Labs 2026 2-5 | 0-4-1 (5) | hold |
| cfb_homefav_7510_under | C | derivatives window 81-61, +9.8%: 2023 +1, 2024 +3, 2025 +24; Bet Labs 2026 36-24, +14.1% | 5-10, -34.1% (15) | hold (12/7 review stands) |
| xch_homedog_fade | C | exchange audit, two months | 145-54, +1.5%, z +0.34 (199); halves +8.5% / -5.5%; week 13-4 | hold |
| cbb_1h_total_curve | C | 313-231, +9.7%, 3 of 3 (not rerun) | 16-10-1, +16.6%, z +0.90 (27) | hold |
| nhl_p1_spread_curve | C | set 11/6 | 16-11, -0.5% (27); halves +17.5% / -19.1% | hold |
| nba_threes_under_gap | C, dogs only since 12/17 | 2453-2198, +7.9%, 4 of 4 (props backtest) | board 27-21, +14.6%, z +1.01 (48) | hold |
| nba_threes_under_dog_b2b | pilot 0.5u, stop -12.5u | props backtest | board 14-16, -13.9% (30), -5.47u; all rows 14-18 | hold (inside its stop) |
| nba_reb_under_star_home_or_dog | pilot 0.25u, from 12/18 | props backtest | board 5-4 (9); all rows 9-5 | hold |
| nhl_saves_under_gap | C | 99-54, +24.9% (props backtest) | 5-1 | hold |
| nhl_assists_gap | C, forwards only, no back-to-backs, Shin EV 4%+ | props backtest | board 3-6 (9); all logged rows 11-36, -34.5% (47) | hold; Sean's bar is 150 new rows |
| tennis_fs_fav | C, ATP/WTA tour | no season replay | board 30-14, +8.3%, z +0.77 (44); all levels 71-25, +13.1% (96) | hold |
| tennis_serve_fav | C, ATP/WTA tour | no season replay | board 13-2, +13.8% (15); all levels 85-21, +3.1% (106) | hold |
| mma_steam_fav | C | no season replay | 6-1, +37.8% | hold |

## Paper rules

| rule | replay | forward (all rows) | rec |
|---|---|---|---|
| nhl_pl_dog_bigml | 44-34, +0.7%: 2022-23 +19.1 (38), 2026-27 -34.6 (19); Bet Labs 2026-27 9-12 (-18.9%) | 7-8, -14.4% (15) | stay paper (Sean 12/17) |
| nba_under_good_home_over_small | own slice 215-210, -1.4% (Sean 12/18) | 3-2 | stay paper |
| kalshi_nhl_flow | no season replay | 473-388, +2.3%, z +0.78 (861); week 67-70, -10.1% (137) | stay paper (Sean 12/16) |
| nhl_sog_under_gap | shots +5.3% (props backtest) | 36-41, -1.2% (77); week 4-8 | stay paper (Sean 12/19) |
| nfl_pass_td_gap | props backtest | 6-10, -12.8% (16) | stay paper |
| nba_points_under_gap | props backtest | 28-35, -14.3% (63); week 16-25, -24.6% | stay paper |
| nfl_prop_under_gap | rush yards 65-35, +21.9% | 23-39, +4.2% (62) | stay paper |
| cfb_road_dog_low_total | conference 142-131-10, +1.0%, 2026 -31.4 (50); Bet Labs 2026 21-26 (-14.6%) | 14-22, -25.2% (36) | stay paper |
| cfb_tt_under_curve / cfb_q1_under_curve | 210-176, +7.3% / 296-189, +15.0% | 30-35, -11.7% (65) / 24-35, -18.6% (59) | stay paper |
| nhl_p3_under_curve | 243-185, +13.3% | 31-40-21, -15.6% (92); week 6-5-2 | stay paper |
| nba_momentum | | 69-90, -15.3%, z -2.07 (159); both halves negative; meets the demote line again (checkpoint 12/21) | stay paper (alerts off 12/16) |
| cfb_day_over | Bet Labs 2026 59-54, -0.1% | 17-21, -14.8% (38) | stay paper |
| nine mined rules (11/24): nhl_skid_fade_road, nhl_bounce_home_ml, nba_ats_hot_home, nba_bigfav_over, nba_badteams_under, nba_roadtrip_over, nhl_loss_streak_over, nfl_fade_fav_bye, nfl_road_dog_7510 | Bet Labs to 2020-21 negative on every one | 13-7, 10-7, 20-17, 7-9, 10-2, 13-15, 17-20, 10-7, 3-5; best nba_badteams_under 10-2, +59.6%, z +2.17 (12) | stay paper (all under 30 except two that are flat) |
| new prop paper lanes (12/17-12/19) | | nba_reb_under_highline_lowtotal 18-17; nba_threes_under_dog_b2b_nopin 18-10, +16.5% (28); nba_threes_under_late 4-10; nfl_rec_under_top_away 6-4; kalshi_fade 4-8 | stay paper (one week each) |
| tennis_serve_dog / tennis_hot_fav / tennis_hot_dog | | 92-108, -2.0% (200) / 40-25, -14.6% (65) / 19-43, -22.7% (62) | stay paper |
| wncaab_move_follow / wncaab_dog_7_10 | | 56-54, -2.8% (110) / 3-13, -64.3% (16) | stay paper |
| stale_book / stale_book_sb4 | Odds API 2%+: -2.7% on 1,575 | 85-106 / 4-7 | retired 12/9 |

## Sharp grades (flat 1u at the flagged price)

| grade | graded | record | flat units | ROI | halves | win % vs avg price | z | week |
|---|---|---|---|---|---|---|---|---|
| sharp A | 569 | 269-300 | -36.99 | -5.2% | -6.4% / -3.9% | 47.3% vs 49.5% | -1.21 | 31-23, +14.1% |
| sharp B | 185 | 110-75 | +39.68 | +14.1% | +14.7% / +13.3% | 59.5% vs 52.1% | +2.13 | 12-9, +1.7% |
| sharp C | 139 | 78-61 | +12.68 | +7.3% | +2.0% / +12.3% | 56.1% vs 52.3% | +0.91 | 11-7, +9.8% |
| sharp watch (NBA) | 126 | 60-66 | -15.72 | -8.1% | -22.1% / +5.8% | 47.6% vs 52.3% | -1.01 | 18-13, +6.5% |

- **Grade C** (TRACKED since 12/19: counted, size 0): no case to bet it yet. Halves +2.0% / +12.3%, z +0.91. By market: totals 48-29 (+19.6%, 77), spreads 16-20 (-13.7%, 36), moneylines 14-12 (+1.3%, 26). By sport: CBB 49-36 (+11.6%, 85), NFL 11-7, NBA 8-10, CFB 4-5, NHL 6-3. Totals and CBB were the best of eight cuts last week and held up this week (totals +19.6% on 77 vs +18.7% on 68), but they are cuts chosen after the fact: watch, not signal. If Sean wants a pre-registered test, CBB sharp C totals is the cell.
- **Grade B** is still the only grade positive on both halves (z +2.13). NBA B, live at 0.25u, is 55-44 (+8.5%, 99), week 5-7. Soccer B (live) 6-4.
- **Grade A** is negative on both halves again. Soccer A, the one live A slice, is 75-71 (+6.0%, 146) with halves +28.6% / -16.3%. NHL A 42-59 (-17.0%) is the worst slice and is tracked at size 0.

## Wind forecast check

`wx_accuracy.json` is 1 day old (built 12/21 22:29Z), so it was not rerun. It has no windy-game rows and grades only 147 airport games and 11 ERA5 games, so a scratch copy (not committed) reran the same games (10/29 to 12/21) with failed airport downloads retried, ERA5 from `data/nfl/weather/archive.json` (refilled by today's `nfl_replay.py`) plus direct archive calls, and windy-game band agreement. Windy = actual or either latest forecast 10+ mph. Band = both sides inside 10-14 mph or both outside.

Committed file (for reference): blend vs ASOS 147 games MAE 2.71, bias +0.55, band 81%; vs ERA5 kickoff hour 11 games MAE 1.52, bias +0.70, band 82%.

| truth | forecast | games | MAE mph | bias mph | 10-14 band agree |
|---|---|---|---|---|---|
| ASOS (measured), all | Open-Meteo latest | 357 | 2.90 | +0.53 | 78% |
| | MySportsWeather latest | 357 | 2.81 | +0.75 | 73% |
| | blend | 357 | 2.61 | +0.64 | 80% |
| ASOS, windy | Open-Meteo latest | 159 | 3.53 | +0.27 | 54% |
| | MySportsWeather latest | 159 | 3.74 | +1.58 | 40% |
| | blend | 159 | 3.26 | +0.92 | **55%** |
| ERA5 3h average, NFL | Open-Meteo latest | 78 | 1.97 | +0.69 | 79% |
| | MySportsWeather latest | 78 | 2.83 | +1.45 | 62% |
| | blend | 78 | 2.12 | +1.07 | 74% |
| ERA5 3h average, windy | Open-Meteo latest | 39 | 2.45 | +0.76 | 64% |
| | MySportsWeather latest | 39 | 3.81 | **+2.49** | 26% |
| | blend | 39 | 2.80 | +1.62 | **51%** |
| ERA5 kickoff hour, NFL | Open-Meteo latest | 78 | 2.05 | +0.71 | 77% |
| | MySportsWeather latest | 78 | 2.95 | +1.47 | 69% |
| | blend | 78 | 2.18 | +1.09 | 77% |
| ERA5 kickoff hour, windy | Open-Meteo latest | 38 | 2.48 | +0.91 | 58% |
| | MySportsWeather latest | 38 | 3.87 | **+2.75** | 39% |
| | blend | 38 | 2.72 | +1.83 | **55%** |

**Flags.**
- **Band agreement: flagged, fourth week running.** The blend is under 75% on windy games on every truth: 55% ASOS (159), 51% ERA5 3h (39), 55% ERA5 kickoff hour (38). Against the ERA5 3h average (the backtest's input) the blend put 18 NFL games in the 10-14 band and ERA5 agreed on 8. Over all NFL games the blend's ERA5 3h agreement also slipped under 75% (74%).
- **Bias: not flagged, but close on ERA5.** The blend is inside +/-2 mph on windy games on every truth (+0.92 ASOS, +1.62 ERA5 3h, +1.83 ERA5 kickoff hour). The ERA5 windy bias rose from +1.34 on 7 games last week to +1.62 on 39.
- **MySportsWeather alone passes +2 mph on windy games** against both ERA5 measures (+2.49, +2.75) and agrees on the band 26-39% of the time. Open-Meteo alone beats the blend on every ERA5 row (windy 3h: MAE 2.45 vs 2.80, bias +0.76 vs +1.62, band 64% vs 51%). Fourth week Open-Meteo has the best band agreement. If the fallback stays, it should read Open-Meteo first or alone.
- This matters only when the Bet Labs pull is missing or older than 16 hours; since 12/17 the live wind rules fire on Bet Labs.

**Limits.**
- ERA5 now covers 78 of 86 NFL games (last week 16). Open-Meteo's archive hit its daily limit again during this run, so 8 games are missing. The latest games are preliminary in ERA5.
- The ASOS failure fault in the committed script is unchanged: do not cache failed downloads, and wait 1.5 s between calls.
