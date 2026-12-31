# Polymarket prices are missing from November 12, 2026

**Missing:** November 12, 2026, about 7:24 AM ET (12:24 UTC), until the 12/30 fix is running. Nothing can fill the gap: order books are not kept by Polymarket.

**Why:** Polymarket began refusing pages of more than 50 games without a compression header (HTTP 406). Both price jobs read the refusal as "no games".

| What | Effect |
|---|---|
| Game lines (NFL, NBA, NHL, college, WNBA), the MLB list, order books, taker trades | No Polymarket rows |
| Flags and results since November 13 | Made without Polymarket prices throughout, so they compare with each other |
| Closing rows for games from November 12 to 15 | Can be old quotes. Leave them out of any study of closing prices |
| Venue comparisons from our own price log after November 12 | Have no Polymarket in them |
| Sharp-account flags | Not affected. They have their own feed |

**Since the fix:** log only until January 13, 2027. Rows are in `data/<sport>/ticks_pm/<date>/` and `data/polymarket/log/<date>/`, one small file per run. The second one keeps game lines only (moneyline and the three spreads and totals nearest even), with order book size and new trades. No board, best price, fair price, flag, close or bet limit reads those folders.
Each row has `cost` (price plus fee after the rebate), `fee` and `fee_gross`. Prices are the global site's; we bet at Polymarket US, a separate exchange.

**To turn them on:** set `PM_PRICES_LIVE` to `True` in `sharp/constants.py`. Best price then adds the fee and skips wide and one-sided quotes. Fair prices, the NFL big-money count and closing rows change as well, so it needs its own review.
