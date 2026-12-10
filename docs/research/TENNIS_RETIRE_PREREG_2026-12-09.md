# Tennis retirement-risk flag: pre-registration and power gate (12/9)

Asked by Kirk for Sean (X For You digest 12-09 #1, @TennisKingHQ). Paper only. Written and committed before any outcome is read.
Kalshi and Novig settle a retirement for the opponent; many books void. Claimed pattern: heavy, unexplained price moves against a big
favorite at a low-tier event, then a medical timeout or retirement.

## Registered definition (fixed now, used unchanged if the test is ever run)
- Rows: every graded tennis row in data/state/bet_log.json (src or sport tennis; live and paper; every tour level) where we were on the
  favorite: logged price (implied probability at our price) above 0.50. Counted rows only, excluded rows out.
- Move: implied probability of our side at the earliest pre-start read we have minus at the latest pre-start read we have (reads: the
  row's own flag price and best price, plus any tennis price history already on file: data/tennis/odds, Kalshi / Polymarket tennis
  history; no new scraping). Positive = moved against the favorite.
- Flag: move of 5 implied-probability points or more against the favorite, at a tier other than ATP main and WTA main
  (sharp/lane_tiers.py tennis_level: Challenger, ITF, Qualifying, Team event, Unknown, WTA 125 mix).
- Outcome classes from the tennis results source (data/tennis/results.jsonl, Kalshi match results): retirement or walkover after the
  start; upset (favorite lost a completed match); normal (favorite won). Rows with no retirement status available are counted and listed.
- Grading: flat, favorite bet to win 1u at the price we got (the board's 11/14 rule).
- Pass bar: flagged favorite rows lose at least 8 ROI points more at our price than unflagged favorite rows, one-sided p < 0.05
  (bootstrap by match), with at least 30 flagged rows. Counted as one new trial in docs/research/TRIAL_REGISTRY.md when run.
- Power gate first: if 30 flagged rows cannot reach that bar with reasonable power, stop before any data pull.

## Power gate: FAILS, test stopped here (no data read)
`python3 sharp/research/tennis_retire_power.py` (arithmetic only; reads no file). Best case: the unflagged group's ROI is known exactly.

| Favorite price | ROI sd per bet | SE at 30 flagged | Gap needed for p < .05 | Power if the true gap is 8 pts | Gap found 80% of the time | Flagged rows for 80% power |
|---|---|---|---|---|---|---|
| 0.55 | 90.5 | 16.5 | 27.2 | 12.3% | 41.1 | 791 |
| 0.60 | 81.6 | 14.9 | 24.5 | 13.4% | 37.1 | 645 |
| 0.65 | 73.4 | 13.4 | 22.0 | 14.7% | 33.3 | 521 |
| 0.70 | 65.5 | 12.0 | 19.7 | 16.5% | 29.7 | 415 |
| 0.75 | 57.7 | 10.5 | 17.3 | 18.8% | 26.2 | 323 |
| 0.80 | 50.0 | 9.1 | 15.0 | 22.1% | 22.7 | 242 |
| 0.85 | 42.0 | 7.7 | 12.6 | 27.4% | 19.1 | 171 |
| 0.90 | 33.3 | 6.1 | 10.0 | 37.1% | 15.1 | 108 |

With 30 flagged rows the chance of passing when the true gap really is 8 points is 12% to 37% depending on the favorite's price; to pass
at all, the observed gap would have to be 10 to 27 points. Hitting 80% power needs about 108 to 791 flagged rows (about 170 to 420 at
typical 0.70 to 0.85 favorites). The bar cannot be met with reasonable power at 30, so per the ask no data was pulled, no flag was coded,
and no trial is spent (registry unchanged).

## Options for Sean (not acted on)
1. Log the flag forward as a watch tag on tennis favorite rows (no units, no effect on any lane) and run this exact test once about 170+
   flagged rows exist.
2. Loosen the bar (for example a 20-point gap, which 30 to 45 flagged rows at heavy favorites can test), re-registered before any read.
3. Drop it.
