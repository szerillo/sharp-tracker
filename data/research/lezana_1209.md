# Lezana EPL draw / away test, 12/9 (prereg: docs/research/DEVIG_DRAW_PREREG_2026-12-09.md)

EPL games from 2021-08-01 with Pinnacle 1X2 and an ESPN result: 1706. Fill price = best of DK / FD / Caesars at the last snapshot before the start (exchange history does not go back to 2021; books carry no fee). Flat 1u risk per bet; 95% CI by bootstrap over games (2,000, seed 1209). Trials: 4 here (3 outcome types + 1 interaction); registry total after this round 1938.

| Outcome | n | Wins | Mean price | ROI at fill | 95% CI | Result minus Pinnacle close (95% CI) | Paper lane? |
|---|---|---|---|---|---|---|---|
| home win | 1706 | 764 | 2.9586 | -4.2% | -10.2% to +1.7% | +0.7% (-1.3% to +2.7%) | no |
| draw | 1706 | 392 | 4.3433 | -7.0% | -15.4% to +1.5% | -0.8% (-2.8% to +1.2%) | no |
| away win | 1706 | 550 | 4.6894 | -6.7% | -14.8% to +2.0% | +0.1% (-1.8% to +2.1%) | no |

Bar: n >= 300 and the ROI CI lower bound above 0 at the fill price.

## Soccer sharp-A flags by the outcome they back

| Backs | n | W-L | ROI | 95% CI |
|---|---|---|---|---|
| away win | 10 | 6-4 | +26.7% | -44.1% to +104.3% |
| home win | 21 | 13-8 | +35.6% | -19.9% to +102.8% |
| not to win | 27 | 11-16 | -12.7% | -53.2% to +30.4% |
| other markets | 46 | 24-22 | +0.8% | -26.3% to +30.4% |
| unknown | 16 | 8-8 | +15.5% | -42.3% to +73.4% |

Interaction: ROI(draw + away) - ROI(home) = -8.9% (95% CI -107.1% to +90.8%; n 10 vs 21). Skews to draws / away: no.

