# Price rule: when the tracker records prices, and which price is the record's (from Dec 29, 2026)

**The rule in three lines**
1. Every flagged row stores the price at every book and exchange we read at four fixed moments: **the flag**, **5 minutes after the flag**, **60 minutes after the flag**, and **one hour before the start**. A moment that falls before the flag or after the start stays empty; nothing is copied in from another moment.
2. **The record's price is the flag price:** the best price at the flag among the books the reader has switched on, at the flagged line, with each exchange's fee already in. A row counts in a record only if one of those books had the line at the flag.
3. A quote more than 20 minutes old (one cycle of the price tape) is "no price". The last price before the start stays stored as it is today and is never the record's price.

Books: DraftKings, FanDuel, Caesars. Exchanges: Novig, Kalshi, Polymarket, ProphetX. Pinnacle and BetOnline are reference prices only and never count as a price you could bet.

## What the code does today, and where it is inconsistent

| Lane family | When the price is taken | Whose price becomes the record's | Other books stored |
|---|---|---|---|
| Systems on game lines (wind, bye, curve rows...) | When the rule fires; half are 11+ hours before the start | The best of Novig, Kalshi, FanDuel, Caesars, DraftKings at that moment (Novig on 633 of 1,007 rows) | No |
| Sharp flags (grades A, B, C) | When the accounts' bets are seen; half are 8+ hours out | Polymarket only, fee in | No |
| Market signals (Kalshi move, bet back, big money, sharp move) | When first seen | Kalshi's price, or on 2,834 of 8,067 rows a no-vig Pinnacle number nobody can bet | No |
| Newer prop lanes (threes on a back-to-back, rebounds, receptions; 314 rows) | First pass that qualifies, 60 to 9 minutes before the start | The best of DraftKings, FanDuel, Caesars | **Yes, all three at the flag** |
| Older prop lanes (threes price gap, saves, shots, assists, points, pass touchdowns; 408 rows) | Same window | The best of the three (DraftKings on 59% of all prop rows) | No, only the best book |
| Tennis, MMA | When the rule fires | Novig or Kalshi, sometimes a book | No |

Every game-line row also stores the best price seen later (checked every 10 minutes, DraftKings left out) and every venue's last price before the start. Those are the only places all venues sit side by side.

Six inconsistencies: (1) the record's price comes from a different venue in each family; (2) one row is priced 27 hours before the start and the next 9 minutes before; (3) DraftKings is left out of "best later" and "last price" but is the record's price on most prop rows; (4) a tape quote may be 45 minutes old at the flag; (5) no row stores what the other books showed at the flag, except the newer prop lanes; (6) some lanes record an exchange price with its fee and some without: on 63 NHL rows from Dec 27 and 28 the row's own price and the tape's price at the same venue were within half a point on only 10 (typical gap 1.7 points).

## Why these moments

- **The flag** is the price that made it a bet, and it is the only moment every row already has.
- **5 minutes after** answers "could someone who got the alert have bet it?" On 311 prop flags the best book still showed the flag price or better 5 minutes later on 83%, and 30 minutes later on 71%. The Dec 29 study found only 31% of prop prices seen 3 hours out were still there 2 hours later.
- **60 minutes after** answers "does it last?" for flags made hours ahead. On game lines an exchange or FanDuel or Caesars showed the flag price or better at some later check on 85% to 91% of rows.
- **One hour before the start** is one clock time for every lane: limits are up, prop markets are posted, and the prop lanes and the soccer sharp bets already act there.

## The other choices and what each costs

| The record's price would be | Good | Cost |
|---|---|---|
| **The flag (the rule)** | Exists for every row; history stays comparable | Not everyone gets it; the 5-minute price beside it shows how often |
| 5 minutes after the flag | Closest to what a follower gets | Not stored for any past row, so every record restarts; needs one more read per flag |
| One hour before the start, for everything | One clock for every lane | Changes the bet: a system flagged 10 hours out is graded 9 hours later. Half of prop rows and about 1 in 10 game-line flags fire inside the last hour and have no such price |
| The last price before the start | Already stored | Not a price a follower of the alert had; house rule 0 bars it as a basis for these lanes |
| Best of every book, no filter (today's props) | Simple | Flatters: DraftKings is the best price on 45% to 86% of prop flags |

## What data it uses

| Price | Source |
|---|---|
| Game lines at the flag, 60 minutes after, one hour before the start | The price tape: DraftKings, FanDuel, Caesars, Novig and Kalshi every 20 minutes, Novig and Kalshi also every 5. Polymarket and ProphetX are not on it for game lines |
| Game lines 5 minutes after the flag, the three sportsbooks | `sharp/price_after.py`: one read per sport 5 minutes after the flag, in a job of its own (`price_after.yml`), so no flag waits for it. It stops at about 400 credits a day. Team sports only. If that read fails, the tape's next read (5 to 25 minutes after) is used and carries its own time |
| Newer prop lanes at the flag, three sportsbooks | Stored by the prop loop. Exchange prop prices are a later step |
| Older rows | One stored venue. They count in a filtered record only while that venue is on |

Until the per-book prices exist, a row that stored only one book counts in a filtered record only when that book is switched on; otherwise it is left out and counted as "no price recorded at your books", never as a loss or a win.

For each of the four moments a row keeps the price at every book that had the line and the list of books that were looked at, so "had no line" and "was never looked at" stay different. The field layout is in BOOK_FILTER.md.

All figures above are top-down descriptions of prices we recorded. No closing-line value is used as a bar anywhere in this rule.
