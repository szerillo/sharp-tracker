## Part 4: what drives the sharp-flag record

686 graded Polymarket sharp flags (A, B and watch), ROI at our price (Polymarket plus fee), flat 1u. Fit on the first 60% by flag time, test on the last 40%. 30 candidate cells (fit ROI > 0 on 15+ fit bets) tested once each; Holm at 0.05 (smallest bar p 0.00167).

| Sport | All flags | Fit (earlier) | Test (later) |
|---|---|---|---|
| cbb | n 46, 26-20, +1.05u, ROI +1.8% (95% CI -24.7 to +28.2) | n 27, 13-14, -5.20u, ROI -15.6% (95% CI -50.6 to +22.2) | n 19, 13-6, +6.25u, ROI +25.2% (95% CI -10.4 to +56.2) |
| cfb | n 122, 62-60, +5.53u, ROI +3.7% (95% CI -14.5 to +22.5) | n 73, 34-39, -0.98u, ROI -1.0% (95% CI -25.7 to +24.7) | n 49, 28-21, +6.51u, ROI +12.3% (95% CI -13.7 to +38.5) |
| nba | n 241, 118-123, -12.14u, ROI -3.5% (95% CI -15.4 to +7.9) | n 144, 72-72, -4.27u, ROI -2.0% (95% CI -16.4 to +12.9) | n 97, 46-51, -7.87u, ROI -5.8% (95% CI -24.4 to +12.4) |
| nfl | n 75, 34-41, -4.66u, ROI -4.5% (95% CI -30.6 to +23.5) | n 45, 18-27, -7.65u, ROI -12.5% (95% CI -39.4 to +12.0) | n 30, 16-14, +2.99u, ROI +7.0% (95% CI -41.3 to +56.6) |
| nhl | n 79, 30-49, -23.61u, ROI -24.7% (95% CI -46.0 to -3.1) | n 47, 16-31, -21.14u, ROI -36.4% (95% CI -61.7 to -9.9) | n 32, 14-18, -2.48u, ROI -6.6% (95% CI -42.1 to +30.0) |
| soccer | n 123, 64-59, +10.77u, ROI +6.4% (95% CI -12.9 to +26.4) | n 73, 43-30, +23.89u, ROI +24.4% (95% CI -0.3 to +51.7) | n 50, 21-29, -13.12u, ROI -18.6% (95% CI -45.9 to +7.1) |

**Survivors after Holm: 0.** None of the splits survives; the sport-level records above are all there is.

Best test-window candidates (not drivers unless marked):

| Sport | Driver | Level | Fit | Test | t | Survives |
|---|---|---|---|---|---|---|
| cfb | favdog | dog | n 28, 10-18, +0.29u, ROI +1.0% (95% CI -56.4 to +80.1) | n 22, 14-8, +7.00u, ROI +31.8% (95% CI -12.2 to +71.8) | 1.46 | no |
| cfb | move | flat | n 24, 12-12, +4.53u, ROI +15.9% (95% CI -40.0 to +93.9) | n 17, 11-6, +5.05u, ROI +28.3% (95% CI -15.0 to +73.7) | 1.26 | no |
| cbb | price | 0.40-0.60 | n 22, 12-10, +0.79u, ROI +3.2% (95% CI -37.7 to +43.1) | n 18, 12-6, +5.25u, ROI +24.0% (95% CI -15.7 to +60.4) | 0.96 | no |
| soccer | lead | 3-12h | n 15, 8-7, +0.71u, ROI +3.7% (95% CI -48.7 to +61.9) | n 7, 5-2, +3.56u, ROI +38.2% (95% CI -24.2 to +78.2) | 0.87 | no |
| nba | tier | B | n 49, 28-21, +9.48u, ROI +12.9% (95% CI -9.7 to +36.0) | n 31, 18-13, +5.36u, ROI +13.4% (95% CI -16.7 to +43.0) | 0.69 | no |
| nba | homeaway | away | n 54, 26-28, +0.88u, ROI +1.1% (95% CI -24.8 to +27.1) | n 45, 24-21, +2.25u, ROI +4.2% (95% CI -28.1 to +36.1) | 0.52 | no |
| nfl | favdog | fav | n 18, 14-4, +8.98u, ROI +26.4% (95% CI +1.5 to +48.0) | n 19, 12-7, -1.42u, ROI -4.4% (95% CI -46.4 to +37.8) | 0.44 | no |
| nba | market | ml | n 78, 39-39, +2.06u, ROI +1.5% (95% CI -16.9 to +19.4) | n 53, 28-25, +2.16u, ROI +2.5% (95% CI -23.0 to +27.2) | 0.44 | no |
| cfb | lead | <3h | n 34, 16-18, +4.56u, ROI +12.1% (95% CI -35.3 to +72.0) | n 24, 13-11, +1.49u, ROI +5.8% (95% CI -35.3 to +48.2) | 0.38 | no |
| cfb | lead | 3-12h | n 24, 13-11, +0.37u, ROI +1.3% (95% CI -36.8 to +37.4) | n 22, 12-10, +2.01u, ROI +8.6% (95% CI -31.1 to +46.5) | 0.38 | no |
| cfb | market | spread | n 30, 17-13, +3.20u, ROI +7.5% (95% CI -21.7 to +34.7) | n 17, 9-8, +0.62u, ROI +3.4% (95% CI -43.0 to +50.0) | 0.18 | no |
| nba | move | away | n 47, 28-19, +9.87u, ROI +14.0% (95% CI -8.5 to +36.3) | n 29, 14-15, -0.88u, ROI -2.4% (95% CI -39.5 to +32.3) | -0.05 | no |
| soccer | price | >0.60 | n 17, 12-5, +2.10u, ROI +5.3% (95% CI -26.7 to +31.0) | n 12, 8-4, -1.93u, ROI -6.6% (95% CI -50.7 to +33.3) | -0.1 | no |
| nba | lead | <3h | n 46, 24-22, +1.21u, ROI +2.0% (95% CI -25.1 to +28.7) | n 23, 11-12, -3.16u, ROI -11.1% (95% CI -52.2 to +32.9) | -0.2 | no |
| nba | sharps | 2+ | n 97, 52-45, +10.64u, ROI +7.7% (95% CI -10.0 to +25.2) | n 56, 27-29, -3.95u, ROI -5.4% (95% CI -31.8 to +19.7) | -0.48 | no |
