# De-vig method and Lezana EPL draw / away tests, 12/9 (results)

Bars: `docs/research/DEVIG_DRAW_PREREG_2026-12-09.md` (commit b0523f5024, before any score). Tables: `data/research/devig_1209.md` and
`data/research/lezana_1209.md` (numbers in the matching .json). Script: `sharp/research/devig_draw.py`. Inputs: main `374a481c86`.
Trials: 10 (6 + 4); registry total 1,938 (`docs/research/TRIAL_REGISTRY.md`).

## Calls

1. **De-vig: keep multiplicative.** On props (98,065 lines, 8,248 games) every alternative is slightly WORSE than multiplicative on log loss,
   with CIs above 0. On EPL 1X2 (1,706 games) power, additive and Shin are slightly better, but every CI crosses 0. No method beats
   multiplicative on both, so the bar says keep it. For information: re-pricing the 86 logged props flags with additive (the best props
   alternative) moves 11 across their EV threshold; nothing changes live.
2. **Lezana EPL: no paper lane.** At the best DK / FD / Caesars close price, 2021-08 on (1,706 games each): home -4.2%, draw -7.0%, away -6.7%;
   every CI includes 0 and none has a lower bound above 0. Against the Pinnacle close, draws came in 0.8 points UNDER their price
   (CI -2.8 to +1.2): no sign that draws or away wins are underpriced in this sample.
3. **Soccer sharp-A by what it backs:** home win 21 bets +35.6%, away win 10 bets +26.7%, no draws backed, 'not to win' 27 bets -12.7%; the
   draw + away vs home difference is -8.9% (CI -107% to +91%). No skew to draws / away.

## Notes, disclosed

- For a two-outcome market (props), Shin and additive give the same probabilities (a known identity), so their props rows match.
- After the first scoring run, the sharp-A grouping had 41 rows it could not place (Polymarket events with no ESPN mapping). I added two
  joins, the tracker's soccer schedule by event id and the Polymarket slug's home-first order (70 of 70 checkable slugs agree), which placed
  25 of them; 16 stay 'unknown'. The bars and the other tables are unchanged by this.
- Exchange prices (Novig, Kalshi, ProphetX) have no history back to 2021 in the repo, so the Lezana fill price is the best US book.

## Rerun (clean clone; both output files byte-identical)

```
mkdir -p /tmp/ddin
for p in "data/oddsapi/derivs/nba_props_t60m.jsonl.gz nba_props_t60m.jsonl.gz" "data/oddsapi/derivs/nba_props.jsonl.gz nba_props.jsonl.gz" \
         "data/oddsapi/derivs/nhl_props_t60m.jsonl.gz nhl_props_t60m.jsonl.gz" "data/oddsapi/derivs/nhl_props.jsonl.gz nhl_props.jsonl.gz" \
         "data/boxscores/nba.jsonl.gz box_nba.jsonl.gz" "data/boxscores/nhl.jsonl.gz box_nhl.jsonl.gz" "data/oddsapi/compact/soccer.jsonl.gz soccer.jsonl.gz" \
         "data/state/hist_schedule.json hist_schedule.json" "data/state/espn_teams.json espn_teams.json" "data/state/bet_log.json bet_log.json" \
         "data/state/props_paper.jsonl props_paper.jsonl" "data/soccer/schedule.json soccer_schedule.json"; do
  set -- $p; git show 374a481c86:$1 > /tmp/ddin/$2; done
python3 sharp/research/devig_draw.py /tmp/ddin /tmp/ddout
sha256sum /tmp/ddout/devig_1209.json /tmp/ddout/lezana_1209.json
```
