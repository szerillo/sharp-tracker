## Part 5: NHL props split, and prop candidates (paper only)

Forward = the live scanner's graded rows at our book price; CLV = vs Pinnacle's closing no-vig (as logged). Backtest = multi-season price-gap cells at FD, DK and Caesars, pooled by bets (derived; no per-bet prices, so no CI).

| Rule | Forward record | CLV vs Pinnacle (mean, n, beat) | Backtest, US books | Call |
|---|---|---|---|---|
| NHL saves under | n 5, 4-1, +2.85u, ROI +48.7% (95% CI -25.2 to +87.0) | 1.01 pts, n 2, beat 1 | 77 bets, +21.9% (FD 29-12 +36.6%, DK 15-10 +14.6%, Caesars 5-6 -16.3%); seasons positive 4 of 4 | paper (props are paper from 12/9) |
| NHL saves over | n 0, no graded rows | n/a pts, n 0, beat 0 | 73 bets, -3.7% (FD 24-21 +2.6%, Caesars 8-8 -9.6%, DK 5-7 -19.6%); seasons positive 2 of 4 | paper (props are paper from 12/9); new rule, no forward rows: the scanner flags unders only |
| NHL SOG under | n 52, 28-24, +7.66u, ROI +13.9% (95% CI -14.4 to +42.0) | 1.55 pts, n 25, beat 23 | 854 bets, +4.9% (DK 211-212 +4.7%, FD 194-185 +5.1%, Caesars 26-26 +4.6%); seasons positive 2 of 4 | paper (props are paper from 12/9) |
| NHL SOG over | n 0, no graded rows | n/a pts, n 0, beat 0 | 1159 bets, -7.4% (FD 406-483 -6.0%, DK 104-142 -14.0%, Caesars 13-11 +10.8%); seasons positive 1 of 4 | paper (props are paper from 12/9); new rule, no forward rows: the scanner flags unders only |

### Other prop flags that backtest profitably (candidate rules, paper only)

| Sport | Cell | US-book bets | US-book ROI (derived) | Seasons positive (all books) |
|---|---|---|---|---|
| nhl | player_assists, price gap EV 4%+ | 489 | +19.2% | 4 of 4 |
| nba | player_threes, price gap under | 2551 | +8.2% | 4 of 4 |
| nfl | player_pass_tds, price gap | 234 | +6.9% | 3 of 4 |
| nba | player_threes, price gap EV 4%+ | 2119 | +4.3% | 4 of 4 |
| nhl | all markets, price gap under | 1484 | +3.1% | 3 of 4 |
| nba | player_points, price gap under | 2535 | +2.3% | 3 of 4 |
| nba | player_threes, price gap | 5227 | +1.8% | 4 of 4 |
| nba | all markets, price gap under | 10617 | +1.7% | 4 of 4 |
| nba | player_points, price gap EV 2-4% | 3239 | +1.7% | 4 of 4 |
| nfl | player_rush_yds, price gap | 236 | +1.1% | 3 of 4 |
| nba | player_points, price gap | 4849 | +0.5% | 4 of 4 |

None of these is a bet. They are paper candidates; each needs its own forward record before any promotion.

