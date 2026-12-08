Input: bet_log.json built 2026-12-08T06:41:53Z (9302 rows). Tests this round: 100. Trials counted in total: 357 (t needed after deflation: 3.63).

### A. Lanes: flat ROI, CLV and lift over the Pinnacle close

| Lane | n | Flat ROI (t) | n with close | CLV pts (t) | Lift over close pts (t) | Bets for t 3.6: +5% ROI / 1 pt CLV |
|---|---|---|---|---|---|---|
| ALL real-money rows | 683 | +3.5% (0.94) | 498 | -0.95 (-6.55) | +3.09 (1.38) | 4832 / 139 |
| Bet Labs live systems | 27 | +1.3% (0.07) | 26 | -1.03 (-1.69) | +3.16 (0.32) | 5143 / 124 |
| MMA lean C | 7 | +33.8% (None) | 3 | +0.61 (None) | +33.43 (None) | 2024 / 56 |
| NBA sharp B | 15 | +35.8% (1.45) | 14 | +0.36 (0.58) | +16.56 (1.39) | 4735 / 71 |
| Props lane | 84 | +17.9% (1.66) | 0 |  |  | 5622 / None |
| Sharp flags, other sports (before the 11/10 paper switch) | 42 | -14.6% (-1.02) | 29 | +0.11 (0.21) | -6.73 (-0.75) | 4724 / 101 |
| Soccer sharp A/B | 82 | -2.6% (-0.2) | 74 | -0.83 (-2.71) | -0.29 (-0.05) | 6933 / 96 |
| Tennis (serve dog) | 112 | -7.5% (-0.84) | 108 | -1.76 (-6.99) | -1.86 (-0.4) | 4594 / 89 |
| Tracker lean C | 164 | +1.9% (0.28) | 150 | -1.31 (-5.03) | +3.12 (0.76) | 3628 / 186 |
| Tracker system A | 104 | +13.4% (1.38) | 52 | +0.59 (1.54) | +15.86 (2.47) | 4965 / 89 |
| Tracker system B | 46 | +1.1% (0.08) | 42 | -0.96 (-1.44) | +5.99 (0.79) | 4600 / 239 |
| ALL board positions (bets + held + paper) | 6498 | | 6498 | | +0.44 (0.79) | |

### B. Demotion triggers replayed forward (scored only on bets after the trigger)

| Trigger | Rules fired | Bets after | ROI after (t) | Lift over close after (t) | Control: later half of rules that never fired |
|---|---|---|---|---|---|
| CLV t <= -3 (30+ with a close) | 11 | 877 | -2.5% (-0.74) | +0.28 (0.17) | 416 bets, +3.7% |
| CLV t <= -2 (30+ with a close) | 12 | 989 | -0.2% (-0.08) | +1.30 (0.81) | 378 bets, +2.0% |
| ROI t <= -2 (30+) | 8 | 408 | +4.5% (0.77) | +2.11 (0.8) | 699 bets, -1.8% |
| ROI <= 0 at 100+ | 3 | 129 | +4.2% (0.44) | +0.62 (0.14) | 765 bets, +0.5% |
| PROPOSED: CLV t <= -3 (50+ with a close) and ROI t < +2; or ROI t <= -2 (50+); or ROI <= 0 at 100+ | 10 | 849 | +0.7% (0.21) | +0.87 (0.5) | 240 bets, +3.5% |

Split-half across 17 rules (rank correlation): early CLV vs later ROI +0.00; early ROI vs later ROI -0.10; early CLV vs later CLV +0.56.

### C. Joint model re-run: event clusters, day clusters, cluster bootstrap

| Tag | n | Coef pts | t (event) | t (day) | Bootstrap 95% CI |
|---|---|---|---|---|---|
| sharp accts with | 380 | -4.24 | -1.31 | -1.11 | -10.5 to +2.5 |
| sharp accts against | 0 | -0.00 | nan | nan | -0.0 to +0.0 |
| big money with | 1243 | -5.14 | -2.62 | -2.47 | -8.9 to -1.2 |
| big money against | 349 | +5.87 | 1.86 | 2.05 | +0.2 to +12.0 |
| Kalshi move with | 2538 | +0.96 | 0.55 | 0.64 | -2.2 to +4.4 |
| Kalshi move against | 356 | -8.22 | -2.58 | -1.92 | -14.6 to -2.1 |
| bet back with | 1406 | -1.69 | -0.9 | -0.77 | -5.4 to +2.1 |
| bet back against | 306 | +1.14 | 0.31 | 0.34 | -6.4 to +8.0 |
| sharp move with | 882 | -0.10 | -0.04 | -0.04 | -4.4 to +4.1 |
| sharp move against | 169 | -0.76 | -0.18 | -0.24 | -9.4 to +7.3 |
| sharp flag against | 593 | +2.92 | 1.04 | 0.92 | -2.4 to +8.5 |
| system against | 170 | -6.10 | -1.44 | -1.37 | -14.4 to +2.2 |
| middle | 56 | +3.91 | 0.85 | 0.81 | -5.6 to +13.2 |
| system row | 1142 | -1.34 | -0.58 | -0.6 | -5.8 to +3.1 |
| sharp flag row | 772 | -1.17 | -0.47 | -0.43 | -5.9 to +3.4 |
| stale book row | 190 | -0.95 | -0.25 | -0.23 | -8.9 to +6.4 |
