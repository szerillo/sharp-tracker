# Lane tear sheet

Each lane record card now carries a tear sheet under its running-units chart. Same rows and grading as the card: every graded fire of the
lane, flat 1 unit at the price we logged (favorites to win 1u, even or plus money risking 1u).

- **Drawdown:** units below the best running total so far, bet by bet. Shows the deepest drawdown, the open drawdown (how far below the
  peak the lane sits now) and how many bets since the last peak.
- **Rolling 50-bet ROI:** ROI over the latest 50 bets at each point, from the 50th bet on.
- **By month:** bets, record, units and ROI per calendar month (New York time).
- **Does a bigger edge win more?** For lanes with 100 or more graded bets that carry an edge at the flag (fair price at the flag minus
  the price we got, in probability points): bets split into ten equal groups by edge, units and ROI per group, and the rank correlation
  (Spearman) between group and ROI with a 95% range from 2,000 resamples of whole games. A range that sits above 0 means bigger edges
  have paid more.

## Edge-group check, lanes with 100+ bets (bet log built 2026-12-10 16:48 UTC)

| Lane | Bets with an edge | Games | Spearman | 95% range | Rises every group? | ROI, largest minus smallest group |
|---|---|---|---|---|---|---|
| NHL late Kalshi flow | 620 | 245 | -0.22 | -0.70 to +0.37 | no | -1.1 pts |
| Exchange home-dog fade | 167 | 167 | +0.13 | -0.46 to +0.61 | no | +11.1 pts |
| Sharp A, soccer | 101 | 89 | -0.29 | -0.64 to +0.25 | no | -7.3 pts |

In none of the three does a bigger edge at the flag show up as a bigger return.

## Rerun

```
git checkout tearsheet-1210
for f in data/state/bet_log.json data/nhl/schedule.json data/nba/schedule.json data/nfl/schedule.json data/cfb/schedule.json data/cbb/schedule.json; do git show 8e0c22825a:$f > $f; done
git checkout 8e0c22825a -- data/oddsapi/nhl data/oddsapi/nba data/oddsapi/nfl data/oddsapi/cfb data/oddsapi/cbb && git reset -q
LANE_CARD_PICKS=0 python3 sharp/lane_card.py . 2026-12-10T16:48:39Z
python3 sharp/research/lane_card_reconcile.py .
python3 -m unittest tests.test_lane_card_1209
```

## NOTES FOR SEAN (delete before publishing)

- In the NHL late Kalshi flow lane most bets carry a negative edge: 7 of the 10 groups sit at or below 0 (we paid at or above the fair
  price at the flag), and edges run from -61.5 to +2.9 points. The lane has won anyway (+54.44u on 633), so whatever drives it is not the
  fair-price gap this check measures.
- The three lanes with 100+ bets are the only ones the edge check covers today; every other lane shows the "100 or more" line.
- Unrelated, not changed: the live props graders still void an NFL player who played with no stat line (the props search uses the
  snap-count rule); the lane-card branch and this branch are both unmerged.
