# Props search 12/10: results

Bar: docs/research/PROPS_SEARCH_PREREG_1210.md. Data snapshot: main `1e3fd8f8d4`. Research only. Rerun: see the bottom.

- Cells in the universe m = 22,944 (with at least one bet 11,997; test n >= 100: 2,511).
- Discover-family survivors (bars 1-3, BH q <= 0.10): **0**. Best test t among cells with n >= 100: 2.80.
- Control N1 (50 runs): survivors mean 0.00, 95th pct 0, max 0; best test t mean 2.55, 95th pct 3.22. Gate PASS.
- Control N2 (20 runs): survivors mean 359.40, 95th pct 440, max 448; best test t mean 9.57, 95th pct 11.18. Gate FAIL.
- Control N2b (20 runs): survivors mean 0.00, 95th pct 0, max 0; best test t mean 2.67, 95th pct 3.42. Not a gate.
- Control N3 (10 runs): survivors mean 51.90, 95th pct 131, max 138; best test t mean 4.45, 95th pct 5.17. Not a gate.
- Controls gate overall: FAIL (nothing can be promoted).

## Confirm family (Holm across 4; T-10, Pinnacle fair, best of FD / DK / Caesars, main line)

| Lane | train n | train ROI net | test n | test ROI net | raw | 95% CI | p | Holm | plateau | CLV (timing) | fresh n | fresh ROI net | Call |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nba player_threes under EV>=2% | 1416 | +5.3% | 600 | +8.1% | +9.7% | [0.2, 16.1] | 0.023 | no | yes | +1.14 pts, beat 78%, n 485 (T60) | 72 | +2.5% | PAPER: fails the correction, control failed |
| nba player_points under EV>=2% | 1573 | +0.9% | 536 | +2.7% | +4.2% | [-5.4, 10.8] | 0.256 | no | no | +0.58 pts, beat 71%, n 412 (T60) | 112 | -8.3% | DEAD: no plateau |
| nhl player_assists both EV>=4% | 393 | +10.5% | 37 | +29.6% | +32.2% | [-19.0, 78.1] | 1.000 | no | yes | n/a | 240 | +7.3% | DEAD: test n under 100 |
| nfl player_pass_tds both EV>=2% | 139 | +3.1% | 65 | +11.3% | +13.2% | [-16.4, 38.9] | 1.000 | no | no | n/a | 12 | -50.1% | DEAD: test n under 100 |

## Ranked table: top cells by test t (test n >= 100, test ROI net > 0)

| # | Sport | Market | Side | EV>= / gap | Book | Timing | Fair | train n | train ROI | test n | test ROI net | raw | 95% CI | t | CLV, beat | BH | Holm | Plateau | Months | Bets/mo | u/mo at 0.25u | Call |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | nba | threes | under | 4 | FD | T10 | PIN | 206 | +1.6% | 155 | +22.5% | +24.4% | [6.8, 38.2] | 2.80 | +1.28, 80% (T60) | n | n | y | 9 | 17.2 | 0.97 | PAPER |
| 2 | nba | threes | under | 2 | FD | T10 | PIN | 630 | +1.9% | 388 | +12.9% | +14.5% | [3.0, 22.7] | 2.55 | +0.98, 76% (T60) | n | n | y | 10 | 38.8 | 1.25 | PAPER |
| 3 | nba | ALL | under | 5 | FD | T60 | PIN | 163 | -3.0% | 206 | +17.9% | +19.7% | [4.0, 31.8] | 2.53 | +1.10, 73% (T60) | n | n | y | 9 | 22.9 | 1.02 | PAPER |
| 4 | nba | threes | under | 4 | best3 | T10 | PIN | 535 | +6.9% | 257 | +15.5% | +17.3% | [3.1, 27.8] | 2.45 | +1.44, 81% (T60) | n | n | y | 10 | 25.7 | 0.99 | PAPER |
| 5 | nba | points_rebounds_assists | both | 3 | best3 | T60 | PIN | 139 | -13.3% | 111 | +21.6% | +23.3% | [3.9, 39.2] | 2.40 | +0.56, 67% (T60) | n | n | y | 10 | 11.1 | 0.6 | PAPER |
| 6 | mlb | B home_runs | over | 4 | CZR | T60 | PIN | 0 | n/a | 276 | +37.6% | +41.1% | [6.4, 68.8] | 2.37 | +1.43, 98% (T60) | n | n | y | 10 | 27.6 | 2.59 | PAPER |
| 7 | mlb | B home_runs | both | 4 | CZR | T60 | PIN | 0 | n/a | 276 | +37.6% | +41.1% | [6.4, 68.8] | 2.37 | +1.43, 98% (T60) | n | n | y | 10 | 27.6 | 2.59 | PAPER |
| 8 | mlb | ALL | both | 4 | CZR | T60 | PIN | 0 | n/a | 292 | +35.5% | +39.0% | [5.9, 65.2] | 2.35 | +1.45, 97% (T60) | n | n | y | 10 | 29.2 | 2.59 | PAPER |
| 9 | nba | threes | under | 4 | best3 | T60 | PIN | 395 | +6.0% | 214 | +16.3% | +18.1% | [2.5, 30.0] | 2.32 | +1.44, 81% (T60) | n | n | y | 10 | 21.4 | 0.87 | PAPER |
| 10 | nba | ALL | under | 8 | best3 | T10 | PIN | 280 | +11.8% | 102 | +23.9% | +25.8% | [3.4, 44.3] | 2.29 | n/a | n | n | y | 9 | 11.3 | 0.68 | PAPER |
| 11 | mlb | ALL | over | 4 | CZR | T60 | PIN | 0 | n/a | 280 | +35.6% | +39.1% | [4.8, 66.5] | 2.27 | +1.42, 98% (T60) | n | n | y | 10 | 28.0 | 2.49 | PAPER |
| 12 | nba | ALL | under | 3 | DK | T60 | PIN | 562 | +1.3% | 558 | +9.7% | +11.3% | [1.3, 18.0] | 2.25 | +0.94, 75% (T60) | n | n | y | 12 | 46.5 | 1.12 | PAPER |
| 13 | mlb | B home_runs | over | 3 | CZR | T60 | PIN | 0 | n/a | 321 | +32.1% | +35.5% | [3.5, 60.6] | 2.20 | +1.29, 96% (T60) | n | n | y | 10 | 32.1 | 2.57 | PAPER |
| 14 | mlb | B home_runs | both | 3 | CZR | T60 | PIN | 0 | n/a | 321 | +32.1% | +35.5% | [3.5, 60.6] | 2.20 | +1.29, 96% (T60) | n | n | y | 10 | 32.1 | 2.57 | PAPER |
| 15 | nba | ALL | under | 4 | DK | T60 | PIN | 329 | +7.8% | 321 | +12.8% | +14.4% | [1.4, 24.1] | 2.20 | +1.16, 78% (T60) | n | n | y | 11 | 29.2 | 0.93 | PAPER |
| 16 | nhl | goal_scorer_anytime | over | 10 | DK | T10 | PIN | 72 | -0.2% | 221 | +62.5% | +66.8% | [6.2, 118.7] | 2.18 | +6.63, 100% (T60) | n | n | y | 12 | 18.4 | 2.88 | PAPER |
| 17 | nhl | goal_scorer_anytime | both | 10 | DK | T10 | PIN | 72 | -0.2% | 221 | +62.5% | +66.8% | [6.2, 118.7] | 2.18 | +6.63, 100% (T60) | n | n | y | 12 | 18.4 | 2.88 | PAPER |
| 18 | mlb | ALL | both | 3 | CZR | T60 | PIN | 0 | n/a | 345 | +29.7% | +32.9% | [2.9, 56.4] | 2.17 | +1.31, 96% (T60) | n | n | y | 10 | 34.5 | 2.56 | PAPER |
| 19 | mlb | B home_runs | over | 5 | CZR | T60 | PIN | 0 | n/a | 243 | +38.1% | +41.6% | [3.7, 72.5] | 2.17 | +1.52, 99% (T60) | n | n | y | 10 | 24.3 | 2.31 | PAPER |
| 20 | mlb | B home_runs | both | 5 | CZR | T60 | PIN | 0 | n/a | 243 | +38.1% | +41.6% | [3.7, 72.5] | 2.17 | +1.52, 99% (T60) | n | n | y | 10 | 24.3 | 2.31 | PAPER |
| 21 | nhl | ALL | over | 10 | DK | T10 | PIN | 99 | +7.7% | 225 | +61.1% | +65.4% | [5.9, 116.3] | 2.17 | +6.58, 100% (T60) | n | n | y | 12 | 18.8 | 2.86 | PAPER |
| 22 | nhl | ALL | both | 10 | DK | T10 | PIN | 107 | +8.2% | 226 | +60.4% | +64.6% | [5.4, 115.3] | 2.15 | +6.58, 100% (T60) | n | n | y | 12 | 18.8 | 2.84 | PAPER |
| 23 | mlb | ALL | over | 3 | CZR | T60 | PIN | 0 | n/a | 327 | +30.3% | +33.6% | [2.1, 58.4] | 2.11 | +1.29, 96% (T60) | n | n | y | 10 | 32.7 | 2.47 | PAPER |
| 24 | mlb | ALL | over | 5 | CZR | T60 | PIN | 0 | n/a | 247 | +35.8% | +39.4% | [1.9, 69.8] | 2.07 | +1.51, 99% (T60) | n | n | y | 10 | 24.7 | 2.21 | PAPER |
| 25 | mlb | ALL | both | 5 | CZR | T60 | PIN | 0 | n/a | 255 | +34.6% | +38.0% | [1.6, 67.6] | 2.05 | +1.55, 98% (T60) | n | n | y | 10 | 25.5 | 2.21 | PAPER |
| 26 | mlb | B home_runs | over | 2 | CZR | T60 | PIN | 0 | n/a | 371 | +25.9% | +29.2% | [0.8, 51.1] | 2.02 | +1.17, 96% (T60) | n | n | y | 10 | 37.1 | 2.41 | PAPER |
| 27 | mlb | B home_runs | both | 2 | CZR | T60 | PIN | 0 | n/a | 371 | +25.9% | +29.2% | [0.8, 51.1] | 2.02 | +1.17, 96% (T60) | n | n | y | 10 | 37.1 | 2.41 | PAPER |
| 28 | nba | threes | under | 2 | best3 | T10 | PIN | 1416 | +5.3% | 600 | +8.1% | +9.7% | [0.2, 16.1] | 2.00 | +1.14, 78% (T60) | n | n | y | 10 | 60.0 | 1.22 | PAPER |
| 29 | mlb | B home_runs | over | 4 | CZR | T10 | PIN | 2738 | -5.7% | 265 | +34.0% | +37.4% | [0.4, 67.6] | 1.98 | +1.43, 98% (T60) | n | n | y | 11 | 24.1 | 2.05 | PAPER |
| 30 | mlb | B home_runs | both | 4 | CZR | T10 | PIN | 2738 | -5.7% | 265 | +34.0% | +37.4% | [0.4, 67.6] | 1.98 | +1.43, 98% (T60) | n | n | y | 11 | 24.1 | 2.05 | PAPER |
| 31 | mlb | ALL | both | 4 | CZR | T10 | PIN | 2986 | -6.1% | 287 | +31.6% | +34.9% | [0.3, 62.9] | 1.98 | +1.45, 97% (T60) | n | n | y | 11 | 26.1 | 2.06 | PAPER |
| 32 | mlb | ALL | over | 4 | CZR | T10 | PIN | 2845 | -5.7% | 271 | +33.2% | +36.6% | [0.3, 66.1] | 1.98 | +1.42, 98% (T60) | n | n | y | 11 | 24.6 | 2.04 | PAPER |
| 33 | nba | ALL | both | 1 | CZR | T60 | CONS | 180 | +1.9% | 158 | +16.9% | +18.8% | [0.1, 33.8] | 1.97 | n/a | n | n | y | 10 | 15.8 | 0.67 | PAPER |
| 34 | nba | threes | under | 5 | best3 | T10 | PIN | 323 | +10.3% | 166 | +16.0% | +17.8% | [-0.1, 32.1] | 1.95 | +1.40, 80% (T60) | n | n | y | 10 | 16.6 | 0.66 | PAPER |
| 35 | nba | threes | under | 5 | best3 | T60 | PIN | 223 | +2.4% | 129 | +18.1% | +20.0% | [-0.4, 36.5] | 1.92 | +1.40, 80% (T60) | n | n | y | 10 | 12.9 | 0.58 | PAPER |
| 36 | mlb | P outs | under | 3 | best3 | T10 | PIN | 198 | -5.0% | 115 | +17.3% | +19.1% | [-0.7, 35.3] | 1.89 | +1.61, 91% (T60) | n | n | y | 11 | 10.5 | 0.45 | PAPER |
| 37 | nhl | ALL | over | 10 | DK | T60 | PIN | 43 | +24.3% | 223 | +53.1% | +57.2% | [-2.0, 108.2] | 1.89 | +6.58, 100% (T60) | n | n | y | 12 | 18.6 | 2.47 | PAPER |
| 38 | nhl | ALL | both | 10 | DK | T60 | PIN | 44 | +21.5% | 223 | +53.1% | +57.2% | [-2.0, 108.2] | 1.89 | +6.58, 100% (T60) | n | n | y | 12 | 18.6 | 2.47 | PAPER |
| 39 | nhl | goal_scorer_anytime | over | 10 | DK | T60 | PIN | 41 | +23.4% | 220 | +53.6% | +57.7% | [-2.2, 109.4] | 1.88 | +6.63, 100% (T60) | n | n | y | 12 | 18.3 | 2.46 | PAPER |
| 40 | nhl | goal_scorer_anytime | both | 10 | DK | T60 | PIN | 41 | +23.4% | 220 | +53.6% | +57.7% | [-2.2, 109.4] | 1.88 | +6.63, 100% (T60) | n | n | y | 12 | 18.3 | 2.46 | PAPER |

## Candidate list (best cell per sport x market x side x timing x fair that is not DEAD; cells whose train span also passes come first)

| Call | Cell | test n | test ROI net (raw) | 95% CI | train ROI | CLV | fresh n, ROI net | power-fair test ROI | Why |
|---|---|---|---|---|---|---|---|---|---|
| PAPER | nba player_threes under EV>=4% FD T10 PIN | 155 | +22.5% (+24.4%) | [6.8, 38.2] | +1.6% (n 206) | +1.28 pts, 80% | 4, -51.2% | +14.6% (n 216) | fails the correction, control failed |
| PAPER | nba player_threes under EV>=4% best3 T60 PIN | 214 | +16.3% (+18.1%) | [2.5, 30.0] | +6.0% (n 395) | +1.44 pts, 81% | 28, -9.4% | +9.8% (n 294) | fails the correction, control failed |
| PAPER | nba ALL under EV>=8% best3 T10 PIN | 102 | +23.9% (+25.8%) | [3.4, 44.3] | +11.8% (n 280) | n/a | 8, +49.0% | +17.2% (n 137) | fails the correction, CLV n/a, control failed |
| PAPER | nhl ALL both EV>=10% DK T10 PIN | 226 | +60.4% (+64.6%) | [5.4, 115.3] | +8.2% (n 107) | +6.58 pts, 100% | 152, +26.4% | +262.4% (n 55) | fails the correction, control failed |
| PAPER | nba ALL both EV>=1% CZR T60 CONS | 158 | +16.9% (+18.8%) | [0.1, 33.8] | +1.9% (n 180) | n/a | 11, -36.2% | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | nba player_threes both EV>=4% FD T10 PIN | 485 | +9.7% (+11.5%) | [-0.6, 20.1] | +4.2% (n 493) | +1.55 pts, 84% | 13, -15.1% | +6.7% (n 484) | fails the correction, control failed |
| PAPER | nba player_rebounds both EV>=3% FD T10 CONS | 292 | +11.3% (+13.1%) | [-0.7, 23.3] | +1.0% (n 778) | n/a | 28, +27.9% | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | nba player_threes under EV>=2% DK T180 PIN | 174 | +13.3% (+15.0%) | [-1.4, 28.0] | +6.0% (n 440) | +0.65 pts, 70% | 15, +19.9% | +2.0% (n 282) | fails the correction, control failed |
| PAPER | nba ALL under EV>=2% DK T180 PIN | 174 | +13.3% (+15.0%) | [-1.4, 28.0] | +6.0% (n 440) | +0.65 pts, 70% | 15, +19.9% | +2.0% (n 282) | fails the correction, control failed |
| PAPER | nba ALL under EV>=2% FD T60 CONS | 246 | +11.5% (+13.2%) | [-1.6, 24.6] | +7.9% (n 212) | n/a | 24, -21.1% | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | nba player_points under EV>=3% best3 T10 PIN | 309 | +9.1% (+10.7%) | [-1.4, 19.7] | +2.3% (n 961) | +0.73 pts, 74% | 64, +2.7% | +5.6% (n 410) | fails the correction, control failed |
| PAPER | nba player_threes both EV>=3% FD T180 PIN | 652 | +6.7% (+8.4%) | [-1.7, 15.0] | +5.6% (n 475) | +1.08 pts, 73% | 7, +2.2% | +2.0% (n 693) | fails the correction, control failed |
| PAPER | nba ALL both EV>=3% FD T180 PIN | 652 | +6.7% (+8.4%) | [-1.7, 15.0] | +5.6% (n 475) | +1.08 pts, 73% | 7, +2.2% | +2.0% (n 693) | fails the correction, control failed |
| PAPER | nba player_rebounds over EV>=5% FD T10 PIN | 129 | +13.8% (+15.6%) | [-4.0, 31.7] | +0.1% (n 177) | n/a | 7, +19.0% | +0.4% (n 142) | fails the correction, CLV n/a, control failed |
| PAPER | nba player_threes both EV>=6% FD T60 PIN | 185 | +13.4% (+15.4%) | [-3.9, 30.7] | +4.6% (n 115) | +1.96 pts, 88% | 11, +5.3% | +12.4% (n 136) | fails the correction, control failed |
| PAPER | nhl ALL under EV>=1% DK T10 PIN | 140 | +12.3% (+14.1%) | [-4.5, 29.2] | +1.7% (n 1191) | +0.73 pts, 90% | 330, -6.4% | -1.4% (n 444) | fails the correction, control failed |
| PAPER | nba player_threes over EV>=3% FD T180 PIN | 457 | +6.7% (+8.5%) | [-3.2, 16.7] | +5.9% (n 282) | +1.04 pts, 73% | 4, -40.1% | +1.5% (n 400) | fails the correction, control failed |
| PAPER | nba ALL over EV>=3% FD T180 PIN | 457 | +6.7% (+8.5%) | [-3.2, 16.7] | +5.9% (n 282) | +1.04 pts, 73% | 4, -40.1% | +1.5% (n 400) | fails the correction, control failed |
| PAPER | nba player_rebounds both EV>=5% FD T10 PIN | 195 | +9.2% (+10.9%) | [-4.6, 23.1] | +7.2% (n 283) | +1.40 pts, 79% | 13, +12.4% | +0.5% (n 226) | fails the correction, control failed |
| PAPER | nba ALL both EV>=8% FD T10 PIN | 177 | +10.8% (+12.6%) | [-5.8, 27.3] | +3.4% (n 259) | +1.52 pts, 75% | 7, +24.8% | +7.2% (n 180) | fails the correction, control failed |
| PAPER | nhl ALL under EV>=1% DK T60 PIN | 104 | +12.7% (+14.5%) | [-7.2, 32.7] | +3.7% (n 677) | +0.73 pts, 90% | 249, -8.6% | -1.8% (n 363) | fails the correction, control failed |
| PAPER | nba ALL both EV>=5% FD T10 CONS | 355 | +7.0% (+8.9%) | [-4.3, 18.4] | +1.2% (n 912) | n/a | 36, +19.4% | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | mlb ALL under EV>=3% best3 T10 PIN | 344 | +6.4% (+8.0%) | [-4.2, 16.9] | +1.7% (n 843) | +1.69 pts, 91% | 116, -14.5% | -1.0% (n 539) | fails the correction, control failed |
| PAPER | nba player_rebounds under EV>=3% best3 T10 CONS | 131 | +9.9% (+11.6%) | [-8.4, 28.2] | +7.9% (n 416) | n/a | 17, -13.6% | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | nba player_threes over EV>=6% best3 T60 PIN | 175 | +8.2% (+10.1%) | [-9.3, 25.8] | +18.9% (n 138) | +2.13 pts, 87% | 11, -15.0% | +5.8% (n 126) | fails the correction, control failed |
| PAPER | mlb pitcher_strikeouts under EV>=1% DK T10 PIN | 280 | +4.8% (+6.3%) | [-6.5, 16.1] | +0.9% (n 390) | +1.03 pts, 88% | 189, -4.2% | +0.3% (n 386) | fails the correction, control failed |
| PAPER | nba player_rebounds under EV>=3% DK T10 PIN | 147 | +4.9% (+6.4%) | [-11.0, 20.8] | +0.2% (n 339) | +1.27 pts, 79% | 42, +10.2% | +4.4% (n 212) | fails the correction, control failed |
| PAPER | nba player_rebounds under line gap 0.5-1 DK T10 PIN | 680 | +1.9% (+3.2%) |  | +1.3% (n 682) | n/a | 0, n/a | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | nba ALL both EV>=5% DK T60 PIN | 332 | +3.3% (+4.9%) | [-8.4, 15.1] | +6.7% (n 377) | +1.38 pts, 78% | 63, +9.8% | +2.0% (n 473) | fails the correction, control failed |
| PAPER | nfl player_receptions under EV>=1% DK T10 PIN | 139 | +4.7% (+6.2%) | [-12.0, 21.4] | +9.1% (n 222) | +0.42 pts, 74% | 22, -14.4% | -8.1% (n 177) | fails the correction, control failed |
| PAPER | nba ALL over EV>=8% FD T10 PIN | 116 | +5.9% (+7.7%) | [-15.6, 27.4] | +1.2% (n 156) | n/a | 5, +32.2% | +6.3% (n 105) | fails the correction, CLV n/a, control failed |
| PAPER | nfl ALL under EV>=2% DK T10 PIN | 155 | +1.8% (+3.2%) | [-12.8, 16.3] | +7.7% (n 429) | +1.03 pts, 82% | 28, +2.5% | +3.1% (n 214) | fails the correction, control failed |
| PAPER | mlb batter_hits both EV>=5% best3 T10 CONS | 121 | +1.6% (+3.6%) | [-24.2, 27.3] | +2.7% (n 543) | n/a | 0, n/a | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | nba player_rebounds over EV>=1% DK T60 CONS | 115 | +0.4% (+1.9%) | [-18.2, 19.0] | +0.1% (n 147) | n/a | 24, +2.8% | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | mlb batter_hits over EV>=5% best3 T10 CONS | 117 | +0.2% (+2.3%) | [-26.0, 26.4] | +2.2% (n 523) | n/a | 0, n/a | n/a (n 0) | fails the correction, CLV n/a, control failed |
| PAPER | nba ALL under EV>=5% FD T60 PIN | 206 | +17.9% (+19.7%) | [4.0, 31.8] | -3.0% (n 163) | +1.10 pts, 73% | 29, +7.7% | +8.9% (n 315) | train fails, fails the correction, control failed |
| PAPER | nba player_points_rebounds_assists both EV>=3% best3 T60 PIN | 111 | +21.6% (+23.3%) | [3.9, 39.2] | -13.3% (n 139) | +0.56 pts, 67% | 20, +19.8% | +8.8% (n 188) | train fails, fails the correction, control failed |
| PAPER | mlb batter_home_runs over EV>=4% CZR T60 PIN | 276 | +37.6% (+41.1%) | [6.4, 68.8] | n/a (n 0) | +1.43 pts, 98% | 485, -27.8% | n/a (n 0) | train fails, fails the correction, control failed |
| PAPER | mlb batter_home_runs both EV>=4% CZR T60 PIN | 276 | +37.6% (+41.1%) | [6.4, 68.8] | n/a (n 0) | +1.43 pts, 98% | 485, -27.8% | n/a (n 0) | train fails, fails the correction, control failed |
| PAPER | mlb ALL both EV>=4% CZR T60 PIN | 292 | +35.5% (+39.0%) | [5.9, 65.2] | n/a (n 0) | +1.45 pts, 97% | 487, -27.7% | -8.9% (n 24) | train fails, fails the correction, control failed |
| PAPER | mlb ALL over EV>=4% CZR T60 PIN | 280 | +35.6% (+39.1%) | [4.8, 66.5] | n/a (n 0) | +1.42 pts, 98% | 487, -27.7% | -100.0% (n 5) | train fails, fails the correction, control failed |
| PAPER | nhl player_goal_scorer_anytime over EV>=10% DK T10 PIN | 221 | +62.5% (+66.8%) | [6.2, 118.7] | -0.2% (n 72) | +6.63 pts, 100% | 104, +42.2% | +276.1% (n 53) | train fails, fails the correction, control failed |
| PAPER | nhl player_goal_scorer_anytime both EV>=10% DK T10 PIN | 221 | +62.5% (+66.8%) | [6.2, 118.7] | -0.2% (n 72) | +6.63 pts, 100% | 104, +42.2% | +276.1% (n 53) | train fails, fails the correction, control failed |
| PAPER | nhl ALL over EV>=10% DK T10 PIN | 225 | +61.1% (+65.4%) | [5.9, 116.3] | +7.7% (n 99) | +6.58 pts, 100% | 149, +28.9% | +269.1% (n 54) | train fails, fails the correction, control failed |
| PAPER | mlb batter_home_runs over EV>=4% CZR T10 PIN | 265 | +34.0% (+37.4%) | [0.4, 67.6] | -5.7% (n 2738) | +1.43 pts, 98% | 504, -21.2% | n/a (n 0) | train fails, fails the correction, control failed |

Calls across all cells with test n >= 100: {'DEAD': 1929, 'PAPER': 582}.

## Forward check: the 3 lanes live from 12/10 (live rule unit: every Pinnacle line, best of FD / DK / Caesars, net of the Novig fee)

| Lane | Span | n | ROI net | raw | 95% CI | t | CLV | months | bets/mo |
|---|---|---|---|---|---|---|---|---|---|
| nhl_assists_gap | train 2023-05-03..2025-03-30 | 393 | +10.5% | +12.6% | [-3.6, 24.5] | 1.46 | n/a at T-10 | 15 | 26.2 |
| nhl_assists_gap | test 2025-04-17..2026-06-03 | 37 | +29.6% | +32.2% | [-19.0, 78.1] | 1.19 | n/a at T-10 | 10 | 3.7 |
| nhl_assists_gap | fresh 2026-10-01..2026-12-09 | 240 | +7.3% | +9.5% | [-11.1, 25.6] | 0.77 | n/a at T-10 | 3 | 80.0 |
| nhl_assists_gap | same rule at T60, test | 36 | +26.9% | +29.4% | [-21.5, 75.2] | 1.09 | +1.78 pts, beat 94.4%, n 36 | 10 | 3.6 |
| nhl_assists_gap | same rule at T60, fresh | 221 | +4.1% | +6.2% | [-15.6, 23.8] | 0.41 | +2.11 pts, beat 98.6%, n 221 | 3 | 73.7 |
| nba_points_under_gap | train 2023-05-04..2025-04-09 | 1573 | +0.9% | +2.3% | [-3.9, 5.6] | 0.35 | n/a at T-10 | 17 | 92.5 |
| nba_points_under_gap | test 2025-04-10..2026-05-25 | 536 | +2.7% | +4.2% | [-5.4, 10.8] | 0.66 | n/a at T-10 | 11 | 48.7 |
| nba_points_under_gap | fresh 2026-10-21..2026-12-09 | 112 | -8.3% | -7.0% | [-26.3, 9.7] | -0.9 | n/a at T-10 | 3 | 37.3 |
| nba_points_under_gap | same rule at T60, test | 531 | +0.8% | +2.2% | [-7.3, 8.8] | 0.18 | +0.58 pts, beat 70.9%, n 413 | 12 | 44.2 |
| nba_points_under_gap | same rule at T60, fresh | 112 | -4.0% | -2.6% | [-20.9, 12.9] | -0.46 | +1.15 pts, beat 83.2%, n 107 | 3 | 37.3 |
| nfl_pass_td_gap | train 2023-09-10..2025-09-14 | 139 | +3.1% | +4.8% | [-16.4, 22.5] | 0.31 | n/a at T-10 | 12 | 11.6 |
| nfl_pass_td_gap | test 2025-09-15..2026-11-06 | 65 | +11.3% | +13.2% | [-16.4, 38.9] | 0.8 | n/a at T-10 | 7 | 9.3 |
| nfl_pass_td_gap | fresh 2026-11-10..2026-12-06 | 12 | -50.1% | -49.3% | [-101.4, 1.2] | -1.92 | n/a at T-10 | 2 | 6.0 |
| nfl_pass_td_gap | same rule at T60, test | 54 | -4.2% | -2.5% | [-34.2, 25.9] | -0.27 | +1.36 pts, beat 96.3%, n 54 | 7 | 7.7 |
| nfl_pass_td_gap | same rule at T60, fresh | 13 | -48.3% | -47.4% | [-98.9, 2.4] | -1.87 | +1.47 pts, beat 92.3%, n 13 | 2 | 6.5 |
| nfl_pass_td_gap | same rule at T360, test | 47 | +1.7% | +3.5% | [-33.8, 37.2] | 0.09 | +0.72 pts, beat 72.3%, n 47 | 7 | 6.7 |

Reconcile vs sharp/props_paper_lanes.flag() replayed on the same T-10 snapshots:

| Lane | flag() rows, all snapshots | flag() rows in games with a box score | search rows (graded) | diff |
|---|---|---|---|---|
| nhl_assists_gap | 675 | 671 | 670 | -0.15% |
| nba_points_under_gap | 2228 | 2209 | 2221 | 0.54% |
| nfl_pass_td_gap | 222 | 212 | 216 | 1.89% |

## Drivers (base: EV >= 2%, best3, Pinnacle fair, T-10; own BH family)

459 driver cells, 0 pass bars 1-2 with BH q <= 0.10. Largest test-span gaps between levels (both levels test n >= 100):

| Sport | Market | Side | Driver | Best level (test n, ROI net) | Worst level (test n, ROI net) | Gap | z of gap | Same direction in train? |
|---|---|---|---|---|---|---|---|---|
| nba | player_rebounds | over | own team total tercile | high (179, +17.2%) | mid (193, -10.7%) | 28.0 pts | 2.69 | no |
| nba | player_assists | under | home / away | home (191, +4.7%) | away (167, -18.5%) | 23.2 pts | 2.20 | yes |
| nba | player_rebounds | over | line move T60 to T10 | with us (1+ pt) (184, +10.3%) | flat (210, -9.7%) | 19.9 pts | 1.98 | no |
| nba | player_points | under | own team total tercile | low (139, +17.1%) | mid (188, -3.7%) | 20.8 pts | 1.97 | yes |
| nba | player_points | over | line move T60 to T10 | flat (209, -2.7%) | with us (1+ pt) (190, -21.4%) | 18.7 pts | 1.91 | no |
| mlb | batter_home_runs | over | own team total tercile | high (288, +0.5%) | low (1639, -22.3%) | 22.8 pts | 1.69 | yes |
| nfl | player_anytime_td | over | own team total tercile | high (275, +3.4%) | mid (245, -19.8%) | 23.2 pts | 1.63 | no |
| mlb | batter_home_runs | over | back-to-back | no (704, -0.4%) | yes (3098, -16.6%) | 16.3 pts | 1.52 | yes |
| mlb | pitcher_strikeouts | under | own team total tercile | mid (122, +10.6%) | low (130, -7.7%) | 18.4 pts | 1.45 | yes |
| nba | player_threes | over | own team total tercile | mid (279, +0.2%) | low (271, -13.1%) | 13.3 pts | 1.44 | yes |
| mlb | batter_home_runs | over | home / away | home (1879, -8.4%) | away (1923, -18.8%) | 10.4 pts | 1.43 | yes |
| nba | player_assists | under | own team total tercile | mid (125, +2.8%) | high (119, -15.6%) | 18.3 pts | 1.43 | yes |
| nba | player_points | over | home / away | home (261, -4.6%) | away (262, -16.3%) | 11.7 pts | 1.38 | no |
| nba | player_threes | over | home / away | away (434, +0.6%) | home (474, -9.1%) | 9.7 pts | 1.32 | no |
| nba | player_threes | over | line move T60 to T10 | with us (1+ pt) (266, +2.5%) | flat (503, -7.8%) | 10.3 pts | 1.28 | no |
| mlb | batter_home_runs | over | implied spread | favored (1327, -8.2%) | underdog (1005, -19.8%) | 11.5 pts | 1.22 | yes |
| nba | player_rebounds | under | role (last 3 vs prior 10 minutes) | flat (306, +2.7%) | up (106, -10.5%) | 13.2 pts | 1.18 | yes |
| nba | player_points | under | home / away | away (269, +7.4%) | home (267, -2.0%) | 9.4 pts | 1.14 | yes |
| nba | player_points | over | own team total tercile | high (168, -4.9%) | mid (192, -16.6%) | 11.6 pts | 1.12 | no |
| nba | player_threes | under | implied spread | underdog (255, +12.8%) | favored (335, +3.6%) | 9.2 pts | 1.11 | yes |

## Rerun

```
git checkout 1e3fd8f8d4 -- data/oddsapi/derivs data/boxscores          # the data snapshot
for y in 2023 2024 2025 2026; do curl -sL -o /tmp/snaps/snap_counts_$y.csv https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_$y.csv; done
for s in nba nhl mlb wnba; do python3 sharp/research/props_search_build.py $s . /tmp/ps; done
python3 sharp/research/props_search_build.py nfl . /tmp/ps /tmp/snaps          # NFL: grade-or-void by snap counts (Sean 12/10)
python3 sharp/research/props_search_score.py /tmp/ps --count
python3 sharp/research/props_search_score.py /tmp/ps --out /tmp/ps
python3 sharp/research/props_search_score.py /tmp/ps --control N1 50 --out /tmp/ps      # also N2 20, N2b 20, N3 10
python3 sharp/research/props_search_report.py /tmp/ps . 1e3fd8f8d4
```

## Coverage used

| Sport | train/test cut | fresh from | games | rows by timing | last day by timing |
|---|---|---|---|---|---|
| nba | 2025-04-10 | 2026-06-15 | 4289 | {'T10': 647799, 'T60': 267818, 'T180': 74909} | {'T10': '2026-12-09', 'T60': '2026-12-09', 'T180': '2026-11-09'} |
| nhl | 2025-04-02 | 2026-06-15 | 4704 | {'T10': 487697, 'T60': 340401} | {'T10': '2026-12-09', 'T60': '2026-12-09'} |
| nfl | 2025-09-15 | 2026-11-09 | 978 | {'T10': 82708, 'T60': 34121, 'T180': 20193, 'T360': 43993} | {'T10': '2026-12-08', 'T60': '2026-12-08', 'T180': '2026-11-09', 'T360': '2026-11-09'} |
| mlb | 2024-10-18 | 2026-06-15 | 8762 | {'T10': 1008402, 'T60': 83970} | {'T10': '2026-10-29', 'T60': '2026-10-29'} |
| wnba | 2025-05-17 | 2026-06-15 | 814 | {'T10': 20623, 'T60': 10599} | {'T10': '2025-10-11', 'T60': '2025-10-11'} |
