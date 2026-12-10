# Tennis retirement risk (DG1, X For You digest 12-09 #1): research, paper only

Why it matters: Kalshi settles a match for the opponent once a ball has been played ("wins ... after a ball has been played"), so a
favourite that retires is a full loss on Kalshi / Novig. The digest's claim: heavy unexplained money against a big favourite at a low-tier
event, then a medical timeout or retirement.

Pre-registered in `sharp/research/tennis_retire_risk.py` before any result was read: flag = low tier (Challenger / ITF / qualifying),
favourite opens 0.65+, price falls 8c+ from the first trade to the last trade before the start. Bar: flagged favourite-retirement rate at 2x+
the unflagged rate with 5+ flagged retirements.

Leakage fix (in the first pass): Kalshi's scheduled time is often after the real start, so the first run counted in-play trades as
"pre-start" (favourites "falling" to 0.01). The cut is now the earlier of Kalshi's time and the results feed's start, minus 30 minutes.

## Result: FAIL (no power), and Challenger cannot be tested with our data

- Base rates (data/tennis/results.jsonl, ESPN, walkovers out): main draws 827 retirements in 27,485 matches (3.0%), qualifying 322 in 12,358 (2.6%).
- The tracker's results feed has **no Challenger or ITF matches** (ESPN does not carry them), and Kalshi does not say how a match ended.
  So neither the flag nor "did retirements cause the Challenger losses" can be graded at Challenger level today.
- Joined Kalshi + results with trades 30+ min before the start: 117 matches, 53 low-tier (qualifying) favourites at 0.65+, 0 favourite
  retirements, flagged or not. Bar FAIL (needs 5 flagged retirements).
- Tennis lanes (bet_log, graded): matched main / qualifying rows in retirements = 3, all won (+0.75u). Retirements explain none of the matched
  losses. The 273 unmatched rows (mostly Challenger / ITF, -13.5u) cannot be checked.

## Script output

# Tennis retirement risk (DG1), Kalshi match markets joined to results: 117 matches, 53 low-tier favourites at 0.65+

Pre-registered bar: flagged favourite-retirement rate 0.0% vs unflagged 0.0% (ratio infx), flagged retirements 0 -> FAIL

### Favourite outcomes by pre-start drift

| Group | n | fav retired | rate | dog retired | fav win % | avg last price | ROI backing fav at last price |
|---|---|---|---|---|---|---|---|
| FLAGGED (low tier, fav 0.65+, fell 8c+) | 10 | 0 | 0.0% | 0 | 70.0% | 0.647 | -6.2% |
| low tier fav 0.65+, not flagged | 43 | 0 | 0.0% | 1 | 93.0% | 0.827 | +12.6% |
|   low tier, drift -1.00 to +0.00 | 23 | 0 | 0.0% | 0 | 100.0% | 0.889 | +13.5% |
|   low tier, drift +0.00 to +0.04 | 14 | 0 | 0.0% | 0 | 78.6% | 0.771 | -0.8% |
|   low tier, drift +0.04 to +0.08 | 6 | 0 | 0.0% | 1 | 100.0% | 0.720 | +40.3% |
|   low tier, drift +0.08 to +0.15 | 5 | 0 | 0.0% | 0 | 80.0% | 0.762 | -0.2% |
|   low tier, drift +0.15 to +1.00 | 5 | 0 | 0.0% | 0 | 60.0% | 0.532 | -12.1% |
| Main draw fav 0.65+ (all drifts) | 35 | 0 | 0.0% | 2 | 88.6% | 0.794 | +12.2% |
| Main draw fav 0.65+, fell 8c+ | 3 | 0 | 0.0% | 0 | 100.0% | 0.820 | +22.0% |

### Tennis lanes: graded rows in matches that ended in a retirement

| Lane | Level | n | units | in retirements | units there | lost there | units without retirements |
|---|---|---|---|---|---|---|---|
| tennis_fs_fav | Main | 51 | +2.99 | 2 | +0.50 | 0 | +2.49 |
| tennis_fs_fav | Qualifying | 3 | +0.17 | 0 | +0.00 | 0 | +0.17 |
| tennis_fs_fav | unmatched | 2 | -0.15 | 0 | +0.00 | 0 | -0.15 |
| tennis_hot_dog | Main | 22 | +0.39 | 0 | +0.00 | 0 | +0.39 |
| tennis_hot_dog | unmatched | 33 | -2.17 | 0 | +0.00 | 0 | -2.17 |
| tennis_hot_fav | Main | 32 | -0.23 | 1 | +0.25 | 0 | -0.48 |
| tennis_hot_fav | Qualifying | 2 | -0.08 | 0 | +0.00 | 0 | -0.08 |
| tennis_hot_fav | unmatched | 28 | -7.68 | 0 | +0.00 | 0 | -7.68 |
| tennis_serve_dog | Main | 24 | +2.69 | 0 | +0.00 | 0 | +2.69 |
| tennis_serve_dog | Qualifying | 1 | +0.25 | 0 | +0.00 | 0 | +0.25 |
| tennis_serve_dog | unmatched | 144 | -5.33 | 0 | +0.00 | 0 | -5.33 |
| tennis_serve_fav | Main | 24 | +0.58 | 0 | +0.00 | 0 | +0.58 |
| tennis_serve_fav | Qualifying | 1 | +0.25 | 0 | +0.00 | 0 | +0.25 |
| tennis_serve_fav | unmatched | 66 | +1.82 | 0 | +0.00 | 0 | +1.82 |

Challenger, all tennis lanes: n 0, +0.00u; 0 rows in retirements, +0.00u of it.

## Next (needs a source, not more code)

A Challenger / ITF scores source with a retirement flag. Free options all scrape a site (ATP Challenger results pages, Sofascore's
unofficial API); a paid feed needs Sean's OK. With one, rerun this script unchanged on Challenger matches. Until then, no paper logger:
it could only grade wins and losses, which the tennis lanes already do.
