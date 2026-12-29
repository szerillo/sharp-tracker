# Lane record card (F5 / RD7 / BH9), local branch, not deployed

Page: `record_card.html` (reads `data/state/record_card.json`, built by `sharp/record_card.py` from bet_log.json). Flat 1u at our price.
z = units / sd under 'true chance = our price'. Held out = from the lane's first real-money row (never-bet lanes: last 8 weeks).
Baseline = same sport + bet type, same span, without the lane filter (watch rows included, one per game/market/side). Display only.

Reconcile (sharp/research/record_card_reconcile.py, independent loop): 69 lanes x (all, held out, baseline) x 6 fields, 0 diffs.
390px: 0 px horizontal overflow, 30 live cards render; wide tables scroll inside the card.

Built from bet_log 2026-12-10T03:29:44Z.

| Lane | n | ROI | z | Held out from | n | ROI | z | Baseline n | Baseline ROI | Flag |
|---|---|---|---|---|---|---|---|---|---|---|
| kalshi_nhl_flow | 626 | +5.6% | +1.59 | 2026-10-15 | 626 | +5.6% | +1.59 | 299 | +3.7% |  |
| xch_homedog_fade | 167 | +0.7% | +0.15 | 2026-11-14 | 109 | -0.7% | -0.12 | 811 | -2.1% |  |
| sharp A soccer | 120 | +5.2% | +0.53 | 2026-11-03 | 120 | +5.2% | +0.53 | 189 | +2.5% |  |
| sharp B nba | 80 | +13.1% | +1.24 | 2026-11-03 | 78 | +15.5% | +1.46 | 912 | +1.3% |  |
| tennis_fs_fav | 56 | +11.4% | +1.16 | 2026-11-01 | 56 | +11.4% | +1.16 | 0 |  |  |
| nhl_sog_under_gap | 52 | +13.9% | +0.95 | 2026-11-07 | 52 | +13.9% | +0.95 | 0 |  |  |
| nba_threes_under_gap | 35 | +21.8% | +1.28 | 2026-11-07 | 35 | +21.8% | +1.28 | 0 |  |  |
| nhl_early_home_fav_qual | 26 | -13.7% | -0.87 | 2026-11-01 | 26 | -13.7% | -0.87 | 328 | +3.0% | no edge over baseline |
| cfb_wind14 | 25 | +26.5% | +1.34 | 2026-10-31 | 25 | +26.5% | +1.34 | 258 | +0.4% |  |
| nhl_p1_spread_curve | 21 | -0.8% | -0.04 | 2026-11-08 | 21 | -0.8% | -0.04 | 0 |  |  |
| wind1014 | 20 | +47.6% | +2.17 | 2026-11-01 | 20 | +47.6% | +2.17 | 57 | +6.0% |  |
| cbb_under_good_over_drop | 17 | +38.3% | +1.63 | 2026-11-24 | 11 | +60.4% | +2.05 | 426 | +1.6% |  |
| nba_under_good_home_over | 17 | +39.2% | +1.65 | 2026-11-01 | 17 | +39.2% | +1.65 | 308 | +2.1% |  |
| cfb_homefav_7510_under | 15 | -34.1% | -1.35 | 2026-11-07 | 14 | -29.5% | -1.13 | 256 | +3.3% | no edge over baseline |
| wind1014_1h | 15 | +55.0% | +2.20 | 2026-11-01 | 15 | +55.0% | +2.20 | 14 | -32.5% |  |
| cbb_1h_total_curve | 14 | +2.3% | +0.09 | 2026-11-10 | 13 | +11.1% | +0.41 | 0 |  |  |
| vrest8_1h | 14 | -32.5% | -1.27 | 2026-11-03 | 14 | -32.5% | -1.27 | 12 | +62.4% | no edge over baseline |
| nhl_pl_dog_bigml | 12 | -23.0% | -0.83 | 2026-11-26 | 5 | -30.8% | -0.74 | 108 | +8.6% | no edge over baseline |
| bounce15_1h | 11 | -45.9% | -1.60 | 2026-11-29 | 2 | -100.0% | -1.49 | 0 |  |  |
| cfb_road_streak_dog | 9 | +0.5% | +0.01 | 2026-11-21 | 1 | +98.0% | +0.99 | 118 | -0.6% |  |
| nhl_pl_fav_strong_opp | 8 | +5.4% | +0.11 | 2026-11-21 | 1 | +112.8% | +1.06 | 149 | +1.8% |  |
| mma_steam_fav | 7 | +37.8% | +1.37 | 2026-11-07 | 7 | +37.8% | +1.37 | 23 | -16.7% |  |
| sharp B soccer | 7 | -13.7% | -0.50 | 2026-11-04 | 6 | -3.7% | -0.13 | 8 | -47.0% |  |
| nba_1h_under_hot_over | 6 | +57.5% | +1.49 | 2026-11-22 | 1 | +90.5% | +0.95 | 0 |  |  |
| nhl_saves_under_gap | 5 | +48.7% | +1.18 | 2026-11-20 | 5 | +48.7% | +1.18 | 0 |  |  |
| awfuldog | 4 | -100.0% | -2.05 | 2026-11-08 | 4 | -100.0% | -2.05 | 82 | +2.0% | no edge over baseline |
| nfl_home_dog_7510 | 4 | -100.0% | -2.14 | 2026-10-15 | 4 | -100.0% | -2.14 | 85 | -1.1% | no edge over baseline |
| nba_under_good_home_over_small | 3 | -34.2% | -0.61 | 2026-11-20 | 2 | -1.0% | -0.01 | 156 | +4.1% | no edge over baseline |
| cbb_bigloss_vs_top5 | 1 | -100.0% | -1.07 | 2026-12-09 | 1 | -100.0% | -1.07 | 44 | -17.1% | no edge over baseline |
| nhl_pl_fav_gap | 1 | -100.0% | -0.70 | 2026-10-15 | 1 | -100.0% | -0.70 | 283 | +8.7% | no edge over baseline |

No live lane has |z| >= 2.5 on its own record; wind1014 / wind1014_1h are the only ones above 2 (n 20 / 15). The 'no edge over baseline' live lanes are all n <= 26.
