# Plateau check, 12/9 (Sean via Kirk; research only, no tier / size change)

`scripts/plateau_check.py` (Kirk's script, unchanged apart from the path in its usage lines) runs its self-test in CI (`tests.yml`, step
"plateau_check self-test"). Grids: `sharp/research/plateau_grids.py`; every setting tried is a row, so the row count is the trial count.
Return per bet = decimal-odds return at the price we could fill, risking 1u; `sd` = per-bet SD of return; `frozen` = 1 only on the setting
the live rule uses (chosen before this forward data). open_dd marks each bet at its closing price at the start; closed_dd books results only.

| Rule | Grid | Settings (rows) | Best setting | Live setting | P1 plateau | P2 min-n | P3 deflated | P4 open DD | P5 frozen | Overall |
|---|---|---|---|---|---|---|---|---|---|---|
| Props unders (NBA threes, NHL SOG, NHL saves) | ev_min 2-8 x price_cap 1.9-2.5 / none | 49 | ev 2, cap 2.2: n 61, +27.2% | ev 2, no cap: n 87, +13.9% | PASS | PASS | FAIL (0.007) | PASS | FAIL | **FAIL** |
| Soccer sharp flags (A + B) | max_rank 25-200 x price_floor 0-0.45 | 36 | rank 150, floor 0.25: n 111, +10.4% | rank 200, no floor: n 127, +7.2% | FAIL (a neighbour -6.5%) | PASS | FAIL (0.013) | PASS | FAIL | **FAIL** |

What it says: neither rule clears the multiple-testing haircut on the forward sample it has (87 and 127 bets against 49 and 36 tries); the
props grid is a plateau (every neighbour of the best cell +19% or better) but small; the soccer best cell is a spike (one neighbour loses).
P5 fails for both because the best cell is not the live setting, which is expected when a grid is scored on the same data that picks it.
Per Kirk's rule this makes both rules move-to-paper CANDIDATES for Sean (P1 or P3 fail); nothing is changed here. Props open DD equals closed
DD because only 43 of 87 rows carry a Pinnacle close to mark with.

Inputs (pinned): props = `data/state/props_paper.jsonl` at props-audit-1208 `530e825daa`; soccer = `data/state/bet_log.json` and
`data/state/sharp_paper.jsonl` at main `924326a015` (bet_log built 2026-12-10T01:18:51Z).

Rerun (Kirk's outside check):
```
python3 -I scripts/plateau_check.py data/research/plateau_props_1209.csv --params ev_min,price_cap
python3 -I scripts/plateau_check.py data/research/plateau_soccer_1209.csv --params max_rank,price_floor
```
Rebuild the CSVs:
```
git show 530e825daa:data/state/props_paper.jsonl > props_paper.jsonl
git show 924326a015:data/state/bet_log.json > bet_log.json
git show 924326a015:data/state/sharp_paper.jsonl > sharp_paper.jsonl
python3 sharp/research/plateau_grids.py props_paper.jsonl bet_log.json sharp_paper.jsonl data/research
```
Next (queued): the full rule sweep adds a plateau PASS / FAIL column to every live lane's row; a live lane that fails P1 or P3 is a
move-to-paper candidate for Sean, never an automatic change.
