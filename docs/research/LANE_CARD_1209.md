# Lane record card (12/9)

Asked by Sean, Dec 8 X-feed takeaways #5 (backtest card with a marked held-out span; implied vs actual hit rate) and #7 (grade on process,
not result), "implement the takeaways" Dec 9; frozen-tag split from the Dec 8 For You digest #1; z beside ROI from the Dec 3 reading digest #7;
simple-baseline row from WalrusQuant (Dec 1); source vs market from the Dec 9 digest #2. Reader-facing only: no tier, cap or size change.

## What it is
- Builder: `sharp/lane_card.py` writes `data/state/lane_cards.json` (and `data/state/lane_baseline_bets.json`, every baseline bet listed).
  The signals job runs it right after the bet tracker (`.github/workflows/signals.yml`).
- Page: Bet tracker page, "Lane record card" (top of the page, one lane at a time, lane picker). Uses the portal skin's tokens, so the
  Day/Night choice carries over.
- Reconcile: `sharp/research/lane_card_reconcile.py` rebuilds every number from `bet_log.json` rows with its own arithmetic (decimal odds,
  no shared grading code) and exits 1 on any difference.

## Rules
- Lanes: `sharp/lane_tiers.py` LIVE_LANES. Rows: every graded fire of the lane (live and paper, held included), counted rows only,
  excluded rows out. Graded flat 1 unit at the logged price (favorites to win 1u, even or plus money risking 1u).
- Out of sample = games starting on or after the lane's promotion date: PROMOTED lanes from LANE_RESET_FROM (12/10), TIER_1125 lanes from
  11/26 00:30Z, xch_homedog_fade from 11/14, soccer sharp A/B from 11/21, NBA sharp B from 11/24. Lanes with no promotion date on file use
  the last 8 weeks, which today covers their whole forward record (their in-sample was the Bet Labs backtest, not in bet_log).
- z = (units won - expected units at our prices) / sd of units at those prices. Expected units are 0 if each bet wins at exactly its implied
  probability; sd per bet is sqrt((1-p)/p) for p <= 0.5 and sqrt(p/(1-p)) above; pushes carry no variance.
- Calibration: 5-point buckets of the implied probability at our price; n < 30 greyed and not called.
- Frozen tags (all live lanes together): tier (the row's call, set by start-time policy; locks at the flag), sources agreeing (the lane
  plus other fires on the same side flagged before the start plus sharp accounts on the same side before the start; locks at the start) and
  share of pre-start Polymarket sharp money on our side (fills after the start are never counted; locks at the start). 4 tennis rows were
  flagged after the listed start time (tennis listed times run early); they are listed in `frozen.flag_after_listed_start`.
- Pick files: once every fire of an ET day has started, `data/state/picks/<day>.json` (frozen fields only, sorted, compact JSON) is written
  once and its sha256 appended to `data/state/picks/hashes.jsonl`. A day already written is never rewritten. **The 41 days through 12/8 were
  backfilled on 12/9 (written 2026-12-10T03:14:26Z): their hashes lock the record from that time, not from the game days.**
- Baseline (out-of-sample span only): every game in the same sport, market and side as the lane's out-of-sample bets (full-game moneyline,
  spread or total in NHL, NBA, NFL, CFB, CBB), priced at the best FanDuel / DraftKings / Caesars price at the last Odds API snapshot before
  the start (that book's line; modal line when books differ), graded on ESPN finals. The lane's own out-of-sample bets are re-priced at the
  same source. Flag "no edge over baseline" when the lane's ROI at the common price is not above the baseline ROI. Display only. Lanes in
  first-half, period, prop, tennis, MMA or soccer markets show "not available" (no market-wide price source on file).

## Results at build 2026-12-10T03:14:26Z (bet_log built 03:14:26Z)
- 33 live lanes; 1,395 graded fires in the frozen-tag table.
- No edge over baseline (6): awfuldog, cbb_bigloss_vs_top5, cfb_homefav_7510_under, nfl_home_dog_7510, nhl_pl_dog_bigml, xch_homedog_fade.
- Beat the baseline (6): cbb_under_good_over_drop, cfb_wind14, nba_under_good_home_over, nhl_early_home_fav_qual, sharp B nba, wind1014.
- Most out-of-sample samples are small; z under about 2 either way reads as noise.

## Rerun and checks
```
python3 sharp/lane_card.py . 2026-12-10T03:14:26Z      # NOW pinned to the bet_log build; LANE_CARD_PICKS=0 skips pick files
python3 sharp/research/lane_card_reconcile.py .          # 3,455 numbers checked, 0 diffs
sha256sum data/state/picks/2026-12-08.json               # matches the 2026-12-08 line in data/state/picks/hashes.jsonl
python3 -m unittest tests.test_lane_card_1209
```
Outside check lane: cfb_wind14. From bet_log: rows with `rule == 'cfb_wind14'`, won in {0, 1, 0.5}: 25 bets, 16-9, +6.84u, ROI +26.46%,
z +1.338, max drawdown 6.28u, all out of sample (no promotion date: last 8 weeks from 10/15). Baseline: every CFB full-game under from
10/15 03:14Z to the build with an Odds API price and an ESPN final: 324 bets, 167-157, -2.26u, ROI -0.65%, z -0.12; the lane's 25 at the
same price: +6.32u, ROI +23.72%, z +1.23. Every listed bet is in `data/state/lane_baseline_bets.json` (lanes.cfb_wind14).
