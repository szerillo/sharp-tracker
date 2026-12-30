# Book filter: design (Dec 29, 2026)

Sean, Dec 29: DraftKings stays in the product for people who can bet there; a reader must be able to switch off any book or exchange, on the upcoming board and on the bet history, with one saved choice. The when-we-record rule is PRICE_RULES.md.

## 1. Data shape (bet_log.json rows)

```
px = {
  flag: {t: "2026-12-29T02:41:39Z", by: {FD: 0.5102, DK: 0.5405, Caesars: 0.5495}, read: ["Caesars", "DK", "FD"]},
  p5:   {...},   # sportsbooks: read exactly 5 minutes after (sharp/price_after.py); exchanges: the tape's first read after that
  p60:  {...},   # first read 60 to 80 minutes after the flag
  t60:  {...}    # last read 80 to 60 minutes before the start
}
```

- `by` = price by venue as a win chance (implied probability), exchange fee already in, at the row's own line. Venue names: DK, FD, Caesars, Novig, Kalshi, Polymarket, ProphetX.
- `read` = the venues looked at for that moment. In `read` and not in `by` = it had no line (or no quote under 20 minutes old). Not in `read` = never looked at.
- A moment before the flag or after the start is absent. Nothing is copied from another moment.
- A row with no `px` is read as one venue: its own `venue` and `price`. The row's own price always counts as the flag price at its own venue, even when `px` exists (a sharp flag's Polymarket price is not on the tape).
- `px` holds market prices only. It is not in private_guard's list of private fields and holds nothing about our bets.

Who writes it (sharp/bet_log.py, both in the patch):
- newer prop lanes: `book_filter.props_px(book_prices, flagged)` from the three books each row already stores (flag only);
- game lines: `book_filter.moments(tape series, flag, start)` in the price-path step, all four moments, from the tape the step already loads. Kept in bet_paths.json with the other path fields once a game is 12 hours old.

## 2. Grading under a filter (sharp/book_filter.py, portal/book_filter.js)

For a chosen set of venues, at the flag only:

| Case | Result |
|---|---|
| A chosen venue has a flag price | Counts, at the best (lowest) chosen price; units recomputed at 1 unit flat (favourite to win 1, plus money risks 1) |
| The best chosen price is past the bet-to (flag + 3 points) | Left out: "already past the bet-to". The board refused it, so the record does too |
| Every chosen venue was read and none had the line | Left out: "none of your books had the line" |
| A chosen venue was never read on that row | Left out: "no price recorded at your books" |
| Nothing chosen | Everything left out |

Left-out picks are counted on the page and are never a win or a loss. Every book on returns the rows untouched, so the page then reads exactly as built.

Upcoming board: an open row keeps its flag price and gets a quote for the reader: best chosen price at the flag, the bet-to (the row's flag price + 3 points, never past -250) and whether the chosen price is inside it. No chosen price, or a chosen price past the bet-to, moves the row from ACT NOW to Not betting with that reason and the price and book it was flagged at. The signal itself never changes: Pinnacle, BetOnline and the other reference prices are not in the filter.

## 3. The control (index.html)

- One bar above the Today board and the Bet tracker: three sportsbook toggles, four exchange toggles, four quick sets (All books, No DraftKings, FanDuel only, Exchanges only).
- On = solid black with a check mark. Off = dashed outline, cross, struck-through name. The active quick set has a blue outline. Notes have an orange bar. Nothing depends on green against red.
- Saved in the browser (localStorage key `wc_books_v1`); nothing saved = every book on. An empty saved list = nothing on.
- Under the bar: one line saying a filter changes prices, not signals, and the first day each venue has a recorded price.
- The Bet tracker shows how many picks were left out and why; the board shows how many picks have no playable price at the reader's books.
- 44 px touch targets at phone width.

## 4. What it covers today, and what needs data

| Lane family | At the flag today | Filter today | Needs |
|---|---|---|---|
| Newer prop lanes (10 lanes, 309 graded rows) | All three books | Exact for any mix of the three books; exchanges read "no price recorded" | Exchange prop prices in a public read |
| Game-line rows from the first build with this patch | Five tape venues, four moments | Exact for those five | Polymarket and ProphetX game prices on the tape |
| Game-line history (systems, sharp flags, signals, tennis, MMA) | One venue | Counted only when that venue is on | A one-time backfill from the archived tape |
| Older prop lanes (threes price gap, saves, shots, assists, points, pass touchdowns) | Best book only | Counted only when that book is on | Store all three books at each look (the calls already return them); history cannot be rebuilt |
| Record card page (record_card.html) | Built server-side from one price | Not filtered | Per-book fields in its build |
| Two digging tables on the Bet tracker (rest or take; sharps on the other side) | Built server-side | Hidden while a filter is on | Per-book fields in their build |

Every book on does not re-price the record: rows stay as built, so the published record does not move.

The tennis block and rows labelled test follow the same choice. A live tennis pick with no price at the chosen books reads NOT AT YOUR BOOKS and carries no stake. A paper or test row shows the best chosen price, or "no price at your books" with the price and book it was flagged at; it is never a bet either way.

The 5-minute board job has no price tape, so it keeps the prices the last full build stored (`book_filter.carry`).
