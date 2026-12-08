# Weekly rule recheck (12/8)

Scheduled run. No tier, rule or wind setting was changed. Everything below is a recommendation for Sean.

- Replay ROI is percent at Pinnacle's close, flat 1u. Bet Labs rows come from `data/betlabs/records.json` (pulled 12/7 12:00Z): Sean's saved screens, Bet Labs' own lines, seasons with 10+ bets.
- "Forward" is the tracker record in `data/state/bet_log.json` (built 12/8 09:16Z), games started before 12/8 05:00Z, every category the rule has logged under (paper, lean C, system), dropped rows left out, graded flat 1u (favourite to win 1u, plus money risk 1u). z is against break-even at the prices taken. The 12/7 checkpoint uses flat 0.25u on `fills.jsonl`; ROI can differ slightly.
- Replays rebuilt today from repo data only (no Odds API credits): `odds_db.py` first (the sqlite is gitignored), then `rule_replay.py`, `deriv_split.py`, `nba_under_reconcile.py`, `nba_1h_reconcile.py`, `nfl_replay.py`, `nfl_1h_replay.py`, `cfb_replay.py`. The Odds API history has been extended since 11/24, so the 2026 and 2026-27 rows grew (for example cfb_road_dog_low_total 2026 is now 50 games, was 22). Regenerated data files were not committed.
- `nfl_1h_replay.py` covers games to 2026-02-08: its "2026" column is last season's playoffs, and the 1H rules have no 2026-27 replay rows.
- The curve rules (`curve_live.py`) and prop rules (`props_live.py`) have no replay script in the list; their backtest numbers are quoted from the last saved test.
- Tier convention used (from the run's instructions): B if positive every season; C if one season is negative or the two tests disagree; A only over a long sample (2003 on, both Bet Labs halves, 5+ of 6 recent seasons); paper when it only partly fits or our own replay is flat or negative; an edge only at its exact thresholds is at most C; under ~30 forward bets does not move a tier.

## Conflicts to flag

1. **Tier convention vs TIER_RULES v2.** On 11/18 and 11/25 Sean made the full Bet Labs backtest the primary evidence (`docs/validation/TIER_RULES.md`); under it, a rebuild of ours on different data "does not move the tier". The run's convention leans on our replay, and taken literally almost no rule is B (only 2 of 32 Bet Labs screens are positive in every season). As on 11/24, rules Sean ruled on with nothing new since are listed under "already ruled" with a hold; proposals are only where new season data arrived.
2. **Wind rule input.** The run grades "the rule's blend (OM latest + MSW latest)". Since 11/24 the NFL and CFB wind rules fire on Sean's Bet Labs screens (latest pull); MySportsWeather (then Open-Meteo) is used only when no pull is under 16 hours old (`sharp/systems.py` `rule_wind`, DESC). The blend is not a live input. All three sources are graded below.
3. **ERA5 truth in `wx_accuracy.py`.** It still uses ERA5 kickoff-hour wind and has only the 11 NFL games to 11/2 in the committed `archive.json`. Today's `nfl_replay.py` run filled ERA5 for 34 of 50 NFL games since 10/29 (16 proxy failures), so I graded 31 games on both the kickoff hour and the 3-hour average the rule was tested on, in scratch only.
4. **Sharp C start.** The run says Grade C rows were logged from 11/8; the first graded row in `bet_log.json` starts 11/10 01:00Z.

## Proposed, waiting on Sean

| rule | now | proposed | reason |
|---|---|---|---|
| cfb_road_dog_low_total | B | **C** | 2026 is now negative on both tests: Bet Labs 21-26 (-14.6%, its first negative season in 22) and our replay 17-32-1 (-31.4%, n 50). One negative Bet Labs season is the C rule. Forward 14-22 (-25.2%, 36). Sean held it at B on 12/2 until 50 graded; this is the replay, not the forward record |
| nhl_pl_dog_bigml | A | **C** (convention reads paper) | 2026-27 negative on both tests: Bet Labs 7-10 (-21.5%), ours 5-10 (-41.7%); Bet Labs 4 of 6 recent seasons fails A; ours 42-32 (+1.2%) on 74 is flat; the trigger is a 15-cent band of opening prices (+181 to +196) |
| nhl_early_home_fav_qual | B | **C** | the game-24 window for 2026-27 is over: ours 21-25 (-21.2%, n 46) vs Bet Labs 49-30-1 (+3.7%). The two tests disagree on the season, which is the C rule. Forward 13-13 (-13.7%, 26) |
| mnf_1h | B | **paper** (unchanged from 11/24) | the trigger is a kickoff slot (the 11/21 cfb_day_over reason); our 1H replay 33-28 (+6.4%) has 2024 at -25.1%; Bet Labs 4 of 6 recent seasons |

Nothing earns an up move. Closest to A is cfb_hot_over_low_total (below), short on the holdout z.

## Already ruled (hold; convention would read lower)

| rule | tier | convention reading | why hold |
|---|---|---|---|
| nhl_pl_fav_gap | A | B or C (Bet Labs 4 of 6 recent seasons, 2023-24 -22%, 2025-26 -5%) | Sean 11/25 (TIER_RULES v2). Ours 6 of 7 positive (+18.9%), 2026-27 Bet Labs +54.8% on 25. Forward 0-1 |
| nhl_pl_fav_strong_opp | A | C (Bet Labs 4 of 6 recent; ours 2023-24 -18.9% and 2026-27 -10.0%) | Sean 11/25. Bet Labs 2026-27 +33.0% on 61, so the season tests disagree. Forward 3-5 |
| nba_under_good_home_over_small | A | paper (the 0.5-1.0 drop split; 0.5+ drop +0.6% vs 1.5+ +7.8% in ours) | Sean 11/25 (follows the saved screen). Forward 1-2 |
| wind1014_cold | A | paper (cold band 27-27-1, -3.4%) | Sean 11/25 (follows the saved screen). No forward fires |
| cfb_wind14 | A | C (ours +1.7%: 2024 -32.7, 2026 -7.4) | Bet Labs 560-407, 19 of 22, both halves, 5 of 6 recent; Bet Labs 2026 +25.0%. Forward 16-9 (+26.5%) |
| awfuldog | A | C (ours 2021 -3.8%, 2026 2-2 -2.8%) | Bet Labs 254-164, both halves, 5 of 6 recent. Forward 0-4 |
| cbb_under_good_over_drop | B | paper (ours 505-501-11, -4.3%, 2 of 6 full seasons) | Sean 11/25; since 11/27 bets only games on a fresh Bet Labs pull. Bet Labs 13 of 22, 3 of 6 recent (thin for B; the screen's own grade field in records.json reads D). Forward 12-5 |
| bounce15_1h | B | paper (our 1H 52-59, -10.5%, 0 of 3 full seasons) | Sean 11/25; Bet Labs 432-346, z 1.97, 4 of 6 recent. Forward 3-8 (-45.9%, 11) |
| cfb_road_streak_dog | B | paper (ours -2.2%, 2024-26 all negative; derivatives 0 of 3) | Sean 11/25; Bet Labs 2023 -30%, 2024 -13%. Forward 5-4 |
| nba_1h_under_hot_over | B | C (Bet Labs picks at the Pinnacle 1H line 85-90, -5.9%) | Sean 11/25; Bet Labs 16 of 22. Forward 5-1 |
| cbb_bigloss_vs_top5 | B | C (Bet Labs 3 of 6 recent seasons) | Sean 11/18. No forward fires |
| wind1014_1h, vrest8_1h | B | C (one negative season each in our 1H replay) | Sean 11/18 |

## Live rules

| rule | tier | replay by season | forward (flat 1u) | rec |
|---|---|---|---|---|
| wind1014 | A | ERA5 3h 163-106-3, +17.4%: 2020 +1.7, 2021 +17.2, 2022 +34.6, 2023 +24.7, 2024 -9.4, 2025 +38.4, 2026 +11.0 (21); neighbours 15-19 +7.7%, 6-9 -8.6%; Bet Labs 546-382, 19 of 24, 5 of 6 recent | 15-5, +47.6%, z +2.39 (20) | hold |
| cfb_wind14 | A | NASA 14+ 215-191-5, +1.7%: +16.1, +15.2, +3.8, +7.2, -32.7, +7.1, -7.4; 10-13 band +3.4% | 16-9, +26.5% (25) | hold (already ruled) |
| awfuldog | A | 48-37-1, +8.1%: +6.8, -3.8, +29.0, +2.8, +13.4, +27.2, 2026 -2.8 (4); -7 to -13 band -4.4% | 0-4 | hold (already ruled) |
| nba_under_good_home_over | A | ours (0.5+ drop) 228-213, +0.8%: -3.5, +3.9, -3.4, +7.8, -13.8, +1.7, 2026-27 +39.9 (28); 1.5+ drop +7.8% (323); Bet Labs picks at Pinnacle 213-174, +7.4%; Bet Labs 20 of 23, 5 of 6 recent | 12-5, +39.2% (17) | hold (already ruled; edge sits at the 1.5 drop in ours) |
| nhl_pl_fav_gap | A | 84-112, +18.9%: +38.0, +5.9, +16.5, -1.6, +50.6, +12.0, +14.0 (8) | 0-1 | hold (already ruled) |
| nhl_pl_fav_strong_opp | A | 132-218, +5.0%: +15.7, +10.2, +1.2, -18.9, +20.7, +3.1, -10.0 (26) | 3-5 | hold (already ruled) |
| nhl_pl_dog_bigml | A | 42-32, +1.2%: 2022-23 +19.1 (38), 2026-27 -41.7 (15), other seasons under 10 bets | 5-7, -23.0% | **down to C** |
| nba_under_good_home_over_small | A | part of the 0.5+ drop set (+0.8%) | 1-2 | hold (already ruled) |
| wind1014_cold | A | cold band 27-27-1, -3.4% | none | hold (already ruled) |
| wind1014_1h | B | 1H 55-50, +1.4%: 2023 -15.2, 2024 -7.7, 2025 +44.2; 14 mph 8-4; Bet Labs 413-306, 17 of 22 | 12-3, +55.0%, z +2.65 (15) | hold |
| vrest8_1h | B | 1H 100-88, +3.8%: +3.7, -1.2, +1.5 (baseline -16.1%); full game 2026 -2.4% | 5-9, -32.5% (14) | hold |
| mnf_1h | B | 1H 33-28, +6.4%: +31.1, -25.1, +16.1; full game 2026 +12.3% | none | **down to paper** |
| bounce15_1h | B | 1H 52-59, -10.5%: -18.3, -10.2, -8.1 | 3-8 (11) | hold (already ruled) |
| nba_1h_under_hot_over | B | Bet Labs picks at Pinnacle 1H 85-90, -5.9%: 2023 -22.4, 2024 +8.7, 2025 -1.6 | 5-1 | hold (already ruled) |
| nhl_early_home_fav_qual | B | 286-172, +5.5%: +2.9, +13.8, +5.9, +10.2, +3.7, +11.5, 2026-27 -21.2 (46); derivatives 3 of 3; Bet Labs 2026-27 +3.7% | 13-13, -13.7% (26) | **down to C** |
| cfb_hot_over_low_total | B | non-conference 117-70-3, +20.2%: 2021 +19.1, 2022 +22.7, 2023 +26.4, 2024 +18.1, 2025 +13.4, 2026 +21.6 (49); Bet Labs 175-120, both halves, 5 of 6 recent | none | hold (Bet Labs since 2021 is 53-39, +10.1%, about z 1.0: short of A's holdout bar) |
| cbb_bigloss_vs_top5 | B | not replayable (AP ranks); Bet Labs 151-92, 3 of 6 recent | none | hold (already ruled) |
| cfb_road_dog_low_total | B | conference 142-131-10, +1.0%: +6.6, +22.0, +4.7, +12.5, +8.0, -1.0, 2026 -31.4 (50); Bet Labs 2026 -14.6% | 14-22, -25.2% (36) | **down to C** |
| cfb_road_streak_dog | B | 224-221-11, -2.2%: +4.7, +5.9, +5.2, +3.7, -10.3, -9.6, -7.2 | 5-4 | hold (already ruled) |
| cbb_under_good_over_drop | B | 505-501-11, -4.3%: +19.8, +1.8, -7.8, -12.3, -18.5, -0.6, 2026-27 +46.8 (13); control -0.4% | 12-5, +38.3% (17) | hold (already ruled) |
| nfl_home_dog_7510 | C | 49-28-1, +19.7%: +36.5, -3.8, +13.1, +16.4, +56.3, +32.5, 2026 -21.4 (7); all dogs 7.5-10 +7.6% | 0-4 | hold |
| cfb_homefav_7510_under | C | derivatives window 81-61, +9.8%: 2023 +1, 2024 +3, 2025 +24 | 5-10, -34.1% (15) | hold (in the 12/7 review) |
| xch_homedog_fade | C | exchange audit, two months | 117-46, +0.5%, z +0.23 (163) | hold |
| cbb_1h_total_curve | C | 313-231, +9.7%, 3 of 3 (not rerun) | 6-5-1 | hold |
| cfb_tt_under_curve | C | 210-176, +7.3%, 2025 -4.5% (not rerun) | 24-33, -18.5%, z -1.62 (57); halves -30.3% / -6.7% | hold; near the demote line (50+ at 5% with both halves negative); z -1.62 is about 5.3% |
| nhl_p1_spread_curve | C | set 11/6 | 11-9, -6.3% | hold |
| nba_threes_under_gap | C | 2453-2198, +7.9%, 4 of 4 (props backtest) | 20-14, +19.9% | hold |
| nhl_prop_under_gap | C | saves 99-54, +24.9%; shots +5.3% | 28-24, +12.8% (52); halves -7.1% / +33.3% | hold |

Other forward rows: tennis_fs_fav 39-17, +11.4% (56); tennis_serve_dog 73-90, -4.3% (163; tennis paused since 12/2); tennis_hot_fav 39-23, -11.6% (62); mma_steam_fav 6-1.

## Paper rules

| rule | replay | forward | rec |
|---|---|---|---|
| cfb_q1_under_curve | 296-189, +15.0% (11/6) | 23-32, -16.7% (55) | stay paper (12/2) |
| nhl_p3_under_curve | 243-185, +13.3% (11/6) | 17-34-16, -28.3%, z -2.62 (67) | stay paper |
| nfl_prop_under_gap | rush yards 65-35, +21.9% | 8-20, -15.0% (28) | stay paper |
| nba_momentum | | 32-48, -16.7% (80); halves -32.3% / 0.0% | stay paper |
| cfb_day_over | | 17-21, -14.8% | stay paper |
| mined rules (11/24): nhl_skid_fade_road, nhl_bounce_home_ml, nba_ats_hot_home, nba_bigfav_over, nba_badteams_under, nba_roadtrip_over, nhl_loss_streak_over, nfl_fade_fav_bye, nfl_road_dog_7510 | Bet Labs before 2021 negative on each | combined 73-66, -1.7% (139); largest nba_ats_hot_home 16-15, nhl_loss_streak_over 9-13, nba_roadtrip_over 10-11 | stay paper (none at 25 re-read bets) |
| awfuldog_deep | 14-16 (six-season replay) | none | stay paper |
| kalshi_nhl_flow | | 332-264, +4.1%, z +0.97 (596) | stay paper |
| stale_book / stale_book_sb4 | Odds API 2%+: -2.7% on 1,575 | 79-100, -4.3% (179) / 4-7 | stay paper (12/2) |
| wncaab_move_follow / wncaab_dog_7_10 | | 22-24, -8.9% / 1-4 | stay paper |

## Sharp grades (bet_log, flat 1u at the flagged price)

| grade | graded | record | flat units | ROI | halves | win % vs avg price | z |
|---|---|---|---|---|---|---|---|
| sharp A | 447 | 206-241 | -37.80 | -6.8% | -10.3% / -3.2% | 46.1% vs 49.7% | -1.55 |
| sharp B | 139 | 84-55 | +38.98 | +18.6% | +12.7% / +26.6% | 60.4% vs 51.5% | +2.07 |
| sharp C | 104 | 56-48 | +3.01 | +2.4% | +20.0% / -15.7% | 53.8% vs 51.9% | +0.23 |
| sharp watch | 78 | 34-44 | -18.78 | -15.2% | -23.4% / -6.4% | 43.6% vs 52.3% | -1.22 |

Grade C (all paper; first game 11/10, last 12/7): 18-8 (+29.4%) to 11/23, then 38-40 (-6.9%) since 11/24, and 18-19 (-5.8%) since 11/30. By market: totals 36-24 (+12.4%, 60), spreads 12-16 (-16.1%, 28), moneylines 8-8 (-3.4%, 16). By sport: CBB 36-29 (+5.3%, 65), NBA 8-7, NFL 6-5, CFB 3-4, NHL 3-3. At 104 graded it is no longer ahead of zero by a margin that means anything (z +0.23); the 11/24 read (+31.3% on 27) did not hold. No case to bet it; keep it on paper.
Grade B stays the only grade with a positive record on both halves; grade A is negative on both halves for the fourth week. The order (B over C over A) still runs against the grade definitions.

## Wind forecast check

`data/research/wx_accuracy.json` was built 12/8 03:26Z by Monday's weekly.yml, so it is current. I reran a scratch copy of the script (writes nothing to the repo) to add the windy-game band agreement and the ERA5 3-hour average. Windy = actual or either latest forecast 10+ mph. Band = both sides inside 10-14 mph or both outside.

| truth | forecast | games | MAE mph | bias mph | 10-14 band agree |
|---|---|---|---|---|---|
| ASOS (measured), all | Open-Meteo latest | 144 | 3.06 | +0.34 | 81% |
| | MySportsWeather latest | 144 | 2.91 | +0.80 | 72% |
| | blend (OM latest + MSW latest) | 144 | 2.73 | +0.57 | 81% |
| ASOS, windy | Open-Meteo latest | 54 | 4.08 | -0.70 | 54% |
| | MySportsWeather latest | 54 | 4.37 | +1.49 | 26% |
| | blend | 54 | 3.76 | +0.39 | **50%** |
| ERA5 kickoff hour (script's measure), NFL 10/29 to 12/7 | Open-Meteo latest | 31 | 1.49 | +0.28 | 81% |
| | MySportsWeather latest | 31 | 2.22 | +1.11 | 77% |
| | blend | 31 | 1.29 | +0.70 | 87% |
| ERA5 kickoff hour, windy | Open-Meteo latest | 12 | 2.12 | -0.17 | 50% |
| | MySportsWeather latest | 12 | 2.95 | **+2.80** | 42% |
| | blend | 12 | 1.58 | +1.32 | **67%** |
| ERA5 3h average (the backtest's measure), NFL 10/29 to 12/7 | Open-Meteo latest | 31 | 1.53 | +0.18 | 87% |
| | MySportsWeather latest | 31 | 2.28 | +1.01 | 71% |
| | blend | 31 | 1.57 | +0.60 | 81% |
| ERA5 3h average, windy | Open-Meteo latest | 12 | 2.19 | -0.51 | 67% |
| | MySportsWeather latest | 12 | 3.23 | **+2.46** | 25% |
| | blend | 12 | 2.38 | +0.97 | **50%** |

The committed `wx_accuracy.json` ERA5 row is still the 11 games to 11/2 (blend MAE 1.52, bias +0.70, band 82%). The last ~5 days of the archive are preliminary; kept to games before 12/2 (26 games), the blend's windy bias is +1.45 (10 games) and band agreement 50%. One CLE game on 12/6 is the big miss: ERA5 3h 17.1 mph, Open-Meteo 8.9, MySportsWeather 13.0.
Band hits against ERA5 3h: the blend put 9 of 31 NFL games in 10-14 mph and ERA5 agreed on 4; ERA5 had 5 in the band. Open-Meteo alone put 5 in, 3 agreed. MySportsWeather alone put 8 in, 2 agreed.

**Flags.**
- The blend's band agreement on windy games is under 75% on every truth: 50% ASOS (54 games), 67% ERA5 kickoff hour (12), 50% ERA5 3h (12).
- The blend's windy bias is inside +/-2 mph on every truth (+0.39 ASOS, +1.32 and +0.97 ERA5).
- MySportsWeather alone, the live fallback when no Bet Labs pull is fresh, passes +2 mph on windy games against both ERA5 measures (+2.80, +2.46) with 25-42% band agreement. Open-Meteo latest is the closest source to ERA5 on windy games for the second check running. Since the Bet Labs screen decides most fires, this matters only for fallback fires, but if the fallback stays it should read Open-Meteo or the blend before MySportsWeather alone.
- Windy samples on ERA5 are 12 games; read these as direction, not size.
- `wx_accuracy.py` would get the 3h measure and the newer ERA5 games with two small changes (use `wind` instead of `wind_kick`; let `nfl_replay.py`'s archive fill be committed). Left for Sean.
