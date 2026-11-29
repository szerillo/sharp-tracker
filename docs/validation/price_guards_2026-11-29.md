# What the two system price guards blocked (11/29/2026)

Pre-registration: none. A descriptive count of recorded skip reasons; no hypothesis is tested and no rule rests on it. Committed 4b4174231d, 11/29 1:52 AM ET.

Background: the 11/28 rules review listed two guards I added on 11/7 without Sean asking, both in `sharp/systems.py` paper_fill: a main
spread or total is not filled past -150/+150 (puck and run lines exempt), and not filled more than 8 points worse than fair. Both
decide whether a real-money system bet fills, so they were marked ASK SEAN. This measures what they did. Read only; nothing changed.

Data: the reason a triggered rule did not fill is recorded only since 11/27 (`system_fires.json` games[].no_fill). Sampled 36 of 142
versions from 11/27 13:00Z to 11/29 06:00Z.

| Reason a triggered rule did not fill | Count (game x rule x sampled version) |
|---|---|
| more than 30 h to start (fills inside 30 h) | 111 |
| more than 168 h to start | 4 |
| past -150/+150 on a main line | 2 |
| under 1 h to start: shown, not filled (Sean's 11/7 window) | 2 |
| no bettable venue quotes this total | 2 |
| more than 8 points worse than fair | 0 |

The -150/+150 guard hit one game: nhl_loss_streak_over on CAR @ NYR, best "bettable" price Kalshi -488 on the total. The rule had
already filled that game on 11/28 at Novig -122 (over 5.5, lost); the guard refused only the later Kalshi quote, which is not a real
market. No other hit. So far neither guard has stopped a bet at a real price. Two days of reasons is a small window; the earlier
history was not recorded.
