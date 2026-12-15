# Weekly rule recheck (12/15)

Scheduled run. No tier, rule, wind setting or workflow was changed. Everything below is a recommendation for Sean.

- Replay ROI is percent at Pinnacle's close, flat 1u. Bet Labs rows come from `data/betlabs/records.json` (pulled 12/13 11:59Z): Sean's saved screens, Bet Labs' own lines, seasons with 10+ bets.
- "Forward" is the `bet_log` record, games started before 12/15 05:00Z, every category the rule has logged under, dropped rows left out, graded flat 1u (favourite to win 1u, plus money risk 1u). z = units over their expected spread if every bet wins at its price. It differs a little from the 12/8 report's z; the records reproduce 12/8 exactly at that cutoff.
- The forward numbers come from a full local rebuild of `bet_log.json` (12/15 10:17Z), because the committed file is missing rows (fault 1 below). Rows present in both files have identical results.
- Replays rebuilt today from repo data (no Odds API credits): `odds_db.py`, `rule_replay.py`, `deriv_split.py`, `nba_under_reconcile.py`, `nba_1h_reconcile.py`, `nfl_replay.py`, `nfl_1h_replay.py`, `cfb_replay.py`. Regenerated data files were not committed.
- `nfl_1h_replay.py` still ends 2026-02-08, so the 1H rules have no 2026-27 replay rows. The curve and prop rules have no replay script in the list; their backtests are quoted from the last saved test.
- Tier convention: B if positive every season; C if one season is negative; A only over a long sample; paper when it only partly fits or our own replay is flat or negative; an edge only at its exact thresholds is at most C; under ~30 forward bets does not move a tier.

## Board faults found (need a fix, nothing changed here)

1. **The 5-minute board job drops rows and live lanes.** `.github/workflows/board.yml` (new 12/13 16:13Z) rebuilds `bet_log.json` from a partial checkout without the schedules, `data/mma`, `data/kalshi/flow_paper.jsonl` or the tennis serve and tape files. The `signals` job writes the full file, then `board` overwrites it minutes later. Checked today: signals build 10:12Z has 3,980 non-watch rows and no blank sports; the 09:53Z board build has 2,797 and shows about 900 games as "? @ ?" with no sport.
   - Missing from the board build: `kalshi_nhl_flow` 728 rows (a live lane), `tennis_serve_dog` 211, `tennis_serve_fav` 107 (a live lane at main draws), `tennis_hot_fav` 68, `tennis_hot_dog` 60, `mma_steam_fav` 8 (a live lane). Also 39 `tennis_fs_fav` rows from 11/1 to 11/16 show as paper instead of live.
   - Effect since 12/13 16:13Z: 18 graded live `kalshi_nhl_flow` bets (7-11, -1.69u at board size) are off the board record, plus 6 held rows. The board's bet units read +13.09u; the full rebuild reads +10.03u. `placed.jsonl` has no `kalshi_nhl_flow` fill at all; whether this fault is the reason was not checked.
   - Likely fix: add those inputs to the job's `sparse-checkout` list, or use the signals job's list (everything except `data/oddsapi`).
2. **Held wind bets that lapse are never graded in `bet_log`.** Three placed unders on 12/13 lost (wind1014 CHI @ MIA and ATL @ CLE, wind1014_1h ATL @ CLE). They show "we hold this" but `won` and units are blank (`won_raw` is 0). The wind records on the board are therefore too good: wind1014 is 15-7, not 15-5, and wind1014_1h is 12-4, not 12-3. `fills.jsonl` has them as losses.
3. **Monday's weekly.yml has not run for 12/14** (no run listed at 12/15 10:20Z; the last one started 12/8 03:09Z). `wx_accuracy.json` was 7 days old, so the wind check was rerun here.

## Conflicts to flag

1. **Tier convention vs TIER_RULES v2.** Sean's 11/18 and 11/25 rulings make the full Bet Labs backtest the primary evidence, where a rebuild of ours on other data "does not move the tier". The run's convention leans on our replay. As on 12/8, rules Sean has ruled on with nothing new since are a hold; proposals are only where new season data arrived.
2. **Two tier sources.** Since the 12/9 lane reset, `sharp/lane_tiers.py` decides what is live. `EVIDENCE` in `systems.py` still lists cfb_road_dog_low_total as B (it is paper since 12/9), and `curve_live.py` still lists cfb_tt_under_curve as C (also paper since 12/9).
3. **Wind rule input.** The run grades the OM + MSW blend. The live wind rules fire on the Bet Labs pull; MySportsWeather, then Open-Meteo, is only the fallback when no pull is under 16 hours old.
4. **Sharp C start.** The run says 11/8; the first graded row is 11/10 01:00Z.

## Proposed, waiting on Sean

| rule | now | proposed | reason |
|---|---|---|---|
| nhl_pl_dog_bigml | A | **paper** (was C on 12/8) | our replay is now negative overall: 42-34 (-1.5%) on 76, with 2026-27 5-12 (-48.5%). Half the sample is one season (2022-23, 38 bets, +19.1%). Bet Labs 2026-27 8-11 (-20.0%), 4 of 6 recent seasons. The trigger is a 15-cent band of opening prices. Bet Labs all-time is still +6.1% (713-421), so C is the softer choice |
| nhl_early_home_fav_qual | B | **C** (unchanged from 12/8) | one negative season: ours 2026-27 21-25 (-21.2%, 46) after six positive. Bet Labs 2026-27 49-30-1 (+3.7%). The game-24 window is closed, so nothing fires until next season |
| mnf_1h | B | **paper** (unchanged since 11/24) | the trigger is a kickoff slot, the reason cfb_day_over went to paper; our 1H replay 33-28 (+6.4%) has 2024 at -25.1%; Bet Labs 4 of 6 recent. No forward fires. The run's convention alone would read C |

Done since 12/8: cfb_road_dog_low_total (proposed B to C) went to paper on 12/9 by Sean's call. Nothing earns an up move.

## Already ruled (hold; convention would read lower)

| rule | tier | convention reading | why hold |
|---|---|---|---|
| nhl_pl_fav_gap | A | B or C (Bet Labs 4 of 6 recent) | Sean 11/25. Ours +18.9%, 6 of 7 positive; Bet Labs 2026-27 +54.8% on 25 |
| nhl_pl_fav_strong_opp | A | C (ours 2023-24 -18.9%, 2026-27 -5.4%) | Sean 11/25. Bet Labs 2026-27 +28.8% on 63 |
| nba_under_good_home_over_small | A | paper (0.5+ drop +0.6% vs 1.5+ +7.8% in ours) | Sean 11/25 |
| wind1014_cold | A | paper (cold band 27-27-1, -3.4%) | Sean 11/25. No forward fires |
| cfb_wind14 | A | C (ours +1.4%: 2024 -32.7, 2026 -8.9) | Bet Labs 560-407 (+12.0%), 19 of 22, 5 of 6 recent, 2026 +25.0% |
| awfuldog | A | C (ours 2021 -3.8%, 2026 -2.8% on 4) | Bet Labs 254-164, both halves, 5 of 6 recent |
| cbb_under_good_over_drop | B | paper (ours -4.4%, 2 of 6 full seasons) | Sean 11/25. Bet Labs 2026-27 27-16 (+20.7%), but 3 of 6 recent |
| bounce15_1h | B | paper (our 1H 52-59, -10.5%, 0 of 3 full seasons) | Sean 11/25. Bet Labs 432-346 (+6.8%), 4 of 6 recent, 2026 +3.9%. Forward 4-8 |
| cfb_road_streak_dog | B | paper (ours -2.2%, 2024-26 all negative) | Sean 11/25. Bet Labs 2026 7-3 |
| nba_1h_under_hot_over | B | C or paper (Bet Labs picks at Pinnacle's 1H line 85-90, -5.9%) | Sean 11/25. Bet Labs 2026-27 13-4 |
| cbb_bigloss_vs_top5 | B | C (Bet Labs 3 of 6 recent) | Sean 11/18. First two games this season lost, both tests |
| wind1014_1h, vrest8_1h | B | C (wind two negative seasons, vrest one, in our 1H replay) | Sean 11/18 |

## Live rules

"Week" = games 12/8 to 12/14 ET.

| rule | tier | replay by season | forward (flat 1u) | rec |
|---|---|---|---|---|
| wind1014 | A | ERA5 3h 163-103-3, +18.7%: 2020 +1.7, 2021 +17.2, 2022 +34.6, 2023 +24.7, 2024 -9.4, 2025 +38.4, 2026 +29.5 (18, incomplete: 41 recent games have no ERA5 wind today; 12/8 read +11.0 on 21). Neighbours 15-19 +7.8%, 6-9 -8.5%. Bet Labs 547-382, 19 of 24, 5 of 6 recent | 15-7, +34.8%, z +1.66 (22) with the two held losses; board shows 15-5 | hold |
| cfb_wind14 | A | NASA 14+ 217-194-5, +1.4%: +16.1, +15.2, +3.8, +7.2, -32.7, +7.1, -8.9; 10-13 band +4.7% | 16-9, +26.5% (25) | hold (already ruled) |
| awfuldog | A | 48-37-1, +8.1%: +6.8, -3.8, +29.0, +2.8, +13.4, +27.2, 2026 -2.8 (4); -7 to -13 band -4.4% | 0-4 | hold (already ruled) |
| nba_under_good_home_over | A | ours (0.5+ drop) 227-213-7, +0.6%: -3.5, +1.3, -3.3, +7.5, -13.8, +1.7, 2026-27 +39.9 (28); 1.5+ drop +7.8% (323), 2.0+ +6.2%; Bet Labs picks at Pinnacle 213-174, +7.4%; Bet Labs 20 of 23, 5 of 6 recent | 12-5, +39.2% (17) | hold (already ruled) |
| nba_under_good_home_over_small | A | inside the 0.5+ drop set (+0.6%) | 1-2 | hold (already ruled) |
| nhl_pl_fav_gap | A | 84-112, +18.9%: +38.0, +5.9, +16.5, -1.6, +50.6, +12.0, +14.0 (8) | 0-1 | hold (already ruled) |
| nhl_pl_fav_strong_opp | A | 133-219, +5.3%: +15.7, +10.2, +1.2, -18.9, +20.7, +3.1, -5.4 (28) | 3-5, +5.4% | hold (already ruled) |
| nhl_pl_dog_bigml | A | 42-34, -1.5%: 2022-23 +19.1 (38), 2026-27 -48.5 (17), other seasons under 10 bets | 6-7, -14.2% (13) | **down to paper** |
| wind1014_cold | A | cold band 27-27-1, -3.4% | none | hold (already ruled) |
| wind1014_1h | B | 1H 55-50, +1.4%: 2023 -15.2, 2024 -7.7, 2025 +44.2; Bet Labs 413-307, 17 of 22 | 12-4, +44.8%, z +1.85 (16) with the held loss; board shows 12-3 | hold |
| vrest8_1h | B | 1H 100-88, +3.8%: +3.7, -1.2, +1.5 (normal week -16.1%); full game 2026 +1.6% | 8-9, -10.5% (17); week 3-0 | hold |
| mnf_1h | B | 1H 33-28, +6.4%: +31.1, -25.1, +16.1; full game 2026 +23.4% (14) | none | **down to paper** |
| bounce15_1h | B | 1H 52-59, -10.5%: -18.3, -10.2, -8.1 | 4-8, -34.7% (12) | hold (already ruled) |
| nba_1h_under_hot_over | B | Bet Labs picks at Pinnacle 1H 85-90, -5.9%: 2023 -22.4, 2024 +8.7, 2025 -1.6 | 5-1 | hold (already ruled) |
| nhl_early_home_fav_qual | B | 286-172, +5.5%: +2.9, +13.8, +5.9, +10.2, +3.7, +11.5, 2026-27 -21.2 (46) | 13-13, -13.7% (26) | **down to C** |
| cfb_hot_over_low_total | B | non-conference 117-70-3, +20.2%: 2021 +19.1, +22.7, +26.4, +18.1, +13.4, 2026 +21.6 (49); conference 37-38, -5.0%; Bet Labs since 2021 53-39, +10.1% | none | hold (short of A's holdout bar) |
| cbb_bigloss_vs_top5 | B | not replayable (AP ranks); Bet Labs 151-93, 3 of 6 recent, 2026-27 0-2 | 0-2 | hold (already ruled) |
| cfb_road_streak_dog | B | 224-221-11, -2.2%: +4.7, +5.9, +5.2, +3.7, -10.3, -9.6, -7.2 | 5-4 | hold (already ruled) |
| cbb_under_good_over_drop | B | 507-504-11, -4.4%: +19.8, +1.8, -7.8, -12.3, -18.5, -0.6, 2026-27 +27.4 (18); control -0.4% | 12-5, +38.3% (17) | hold (already ruled) |
| nfl_home_dog_7510 | C | 49-28-1, +19.7%: +36.5, -3.8, +13.1, +16.4, +56.3, +32.5, 2026 -21.4 (7); all dogs 7.5-10 +7.6% | 0-4 | hold |
| cfb_homefav_7510_under | C | derivatives window 81-61, +9.8%: 2023 +1, 2024 +3, 2025 +24; Bet Labs 2026 36-24, +14.1% | 5-10, -34.1% (15) | hold (12/7 review stands) |
| xch_homedog_fade | C | exchange audit, two months | 130-50, +0.6%, z +0.14 (180); halves +7.0% / -5.7% | hold |
| cbb_1h_total_curve | C | 313-231, +9.7%, 3 of 3 (not rerun) | 9-7-1, +6.3% | hold |
| nhl_p1_spread_curve | C | set 11/6 | 14-9, +4.8% (23) | hold |
| nba_threes_under_gap | C | 2453-2198, +7.9%, 4 of 4 (props backtest) | 24-17, +19.1%, z +1.21 (41) | hold |
| nhl_sog_under_gap | C | shots +5.3% (props backtest) | 32-33, +4.1% (65) | hold |
| nhl_saves_under_gap | C | 99-54, +24.9% (props backtest) | 4-1 | hold |
| nhl_assists_gap | C | props backtest (live 12/9, not rerun) | 5-15, -32.7%, z -1.01 (20) | hold; first week, under 30 bets |
| nfl_pass_td_gap | C | props backtest (live 12/9, not rerun) | 4-5, +4.4% | hold |
| kalshi_nhl_flow | C | no season replay | 406-318, +4.6%, z +1.41 (724); rows since it went live 12/10: 48-47, -7.3% (95) | hold |
| tennis_fs_fav | C, main draw only | no season replay | 46-18, +14.2%, z +1.54 (64, all levels); main-draw rows 26-13, +5.6%, none since 11/16 | hold |
| tennis_serve_fav | C, main draw only | no season replay | 81-21, +2.1% (102, all levels); none logged at live level yet | hold |
| mma_steam_fav | C | no season replay | 6-1, +37.8% | hold |

## Paper rules

| rule | replay | forward | rec |
|---|---|---|---|
| cfb_road_dog_low_total | conference 142-131-10, +1.0%: +6.6, +22.0, +4.7, +12.5, +8.0, -1.0, 2026 -31.4 (50); Bet Labs 2026 -14.6% | 14-22, -25.2% (36) | stay paper (Sean 12/9) |
| cfb_tt_under_curve | 210-176, +7.3%, 2025 -4.5% | 24-33, -18.5% (57) | stay paper (Sean 12/9) |
| cfb_q1_under_curve | 296-189, +15.0% | 23-32, -16.7% (55) | stay paper |
| nhl_p3_under_curve | 243-185, +13.3% | 25-35-19, -19.9%, z -1.62 (79); week 8-1-3 | stay paper |
| nba_momentum | | 41-60, -17.2%, z -1.84 (101); halves -37.3% / +3.1% | stay paper |
| nfl_prop_under_gap | rush yards 65-35, +21.9% | 15-29, -1.0% (44) | stay paper |
| nba_points_under_gap | props backtest | 12-9, +9.9% (21) | stay paper (Sean 12/10) |
| cfb_day_over | Bet Labs 2026 59-54, -0.1% | 17-21, -14.8% (38) | stay paper |
| nine mined rules (11/24): nhl_skid_fade_road, nhl_bounce_home_ml, nba_ats_hot_home, nba_bigfav_over, nba_badteams_under, nba_roadtrip_over, nhl_loss_streak_over, nfl_fade_fav_bye, nfl_road_dog_7510 | Bet Labs to 2020-21 negative on every one | combined 89-77, +0.1% (166); best nba_badteams_under 9-2 | stay paper |
| awfuldog_deep | 14-16 (six-season replay) | none | stay paper |
| tennis_serve_dog / tennis_hot_fav / tennis_hot_dog | | 85-102, -2.7% (187) / 40-25, -14.6% (65) / 19-39, -17.4% (58) | stay paper |
| wncaab_move_follow / wncaab_dog_7_10 | | 32-34, -7.6% (66) / 2-9 | stay paper |
| stale_book / stale_book_sb4 | Odds API 2%+: -2.7% on 1,575 | 85-106, -3.7% (191) / 4-7 | retired 12/9 |

## Sharp grades (flat 1u at the flagged price)

| grade | graded | record | flat units | ROI | halves | win % vs avg price | z | week |
|---|---|---|---|---|---|---|---|---|
| sharp A | 515 | 238-277 | -46.65 | -7.2% | -6.9% / -7.5% | 46.2% vs 49.6% | -1.60 | 32-36, -9.9% |
| sharp B | 164 | 98-66 | +39.12 | +15.7% | +13.3% / +18.5% | 59.8% vs 51.9% | +2.23 | 14-11, +0.3% |
| sharp C | 119 | 65-54 | +7.28 | +5.2% | +15.2% / -5.0% | 54.6% vs 51.9% | +0.58 | 9-6, +23.9% |
| sharp watch | 95 | 42-53 | -18.87 | -12.9% | -26.8% / +1.0% | 44.2% vs 51.9% | -1.39 | 8-9, -0.4% |

- **Grade C** (all paper): no case to bet it. It was 18-8 (+29.4%) to 11/23 and is 47-46 (-1.9%) since. By market: totals 42-26 (+18.7%, 68), spreads 15-19 (-14.5%, 34), moneylines 8-9 (-9.8%, 17). By sport: CBB 43-32 (+11.9%, 75), NBA 8-8, NFL 7-6, CFB 3-5, NHL 4-3. Totals and CBB are the best of eight cuts, so read them as watch, not signal.
- **Grade B** is still the only grade positive on both halves. NBA B, live at 0.25u, is 50-37 (+12.2%, 87).
- **Grade A** is negative on both halves for another week. NHL A 32-52 (-25.3%, z -2.33) is the worst slice and is paper. Soccer A, the one live A slice, is 69-65 (+5.9%) with halves +26.1% / -13.5%.

## Wind forecast check

Committed file stale (built 12/8 03:26Z), so `wx_accuracy.py` was rerun on games 10/29 to 12/14. A scratch copy added windy-game band agreement, the ERA5 3-hour average the rule was backtested on, and retries of failed airport downloads. Windy = actual or either latest forecast 10+ mph. Band = both sides inside 10-14 mph or both outside.

| truth | forecast | games | MAE mph | bias mph | 10-14 band agree |
|---|---|---|---|---|---|
| ASOS (measured), all | Open-Meteo latest | 344 | 2.92 | +0.49 | 78% |
| | MySportsWeather latest | 344 | 2.84 | +0.74 | 72% |
| | blend | 344 | 2.65 | +0.61 | 80% |
| ASOS, windy | Open-Meteo latest | 154 | 3.60 | +0.22 | 55% |
| | MySportsWeather latest | 154 | 3.86 | +1.58 | 39% |
| | blend | 154 | 3.34 | +0.90 | **56%** |
| ERA5 3h average, NFL | Open-Meteo latest | 16 | 2.04 | +0.48 | 88% |
| | MySportsWeather latest | 16 | 2.59 | +0.75 | 75% |
| | blend | 16 | 1.71 | +0.62 | 81% |
| ERA5 3h average, windy | Open-Meteo latest | 7 | 2.43 | +0.54 | 71% |
| | MySportsWeather latest | 7 | 3.56 | **+2.13** | 43% |
| | blend | 7 | 2.16 | +1.34 | **57%** |
| ERA5 kickoff hour, NFL | Open-Meteo latest | 16 | 2.52 | +0.54 | 88% |
| | MySportsWeather latest | 16 | 3.06 | +0.81 | 75% |
| | blend | 16 | 2.15 | +0.68 | 81% |
| ERA5 kickoff hour, windy | Open-Meteo latest | 7 | 3.24 | +0.93 | 71% |
| | MySportsWeather latest | 7 | 4.31 | **+2.51** | 43% |
| | blend | 7 | 2.72 | +1.72 | **57%** |

**Flags.**
- **Band agreement: flagged.** The blend is under 75% on windy games on every truth: 56% ASOS (154), 57% ERA5 3h (7). Against ASOS it put 85 games in the band and the airport agreed on 35. Part of this is the truth source: an airport up to 25 km away is not the stadium.
- **Bias: not flagged.** The blend is inside +/-2 mph on windy games on every truth (+0.90 ASOS, +1.34 and +1.72 ERA5). Over all games it is inside 1 mph and its band agreement is 80-81%.
- **MySportsWeather alone, the first live fallback,** passes +2 mph on windy games against both ERA5 measures and agrees on the band 39-43% of the time. Open-Meteo has the better band agreement on all three truths, third check running. If the fallback stays, it should read Open-Meteo or the blend first.

**Limits.**
- **ERA5 is thin this week: 16 NFL games, 7 windy.** Open-Meteo's archive returned "daily request limit exceeded", so only 6 of 42 NFL lookups since 11/3 have wind. The 12/8 report had 31 games (12 windy; blend +0.97 bias, 50% band). Those ERA5 rows were never committed, so they could not be reused. The latest games are also preliminary in ERA5.
- **The committed script loses most airport data.** It stores a failed ASOS download as a permanent blank: 210 of 376 cached games, mostly rate limiting (HTTP 429). As committed it grades 153 games (blend MAE 2.68, bias +0.54, band 80%); with retries, 344. The read is the same, the sample is more than double. Left for Sean: do not cache failures, and wait 1.5 seconds between calls.
