# Which bets count as one position (sizing rule sheet, 11/29/2026)

For Kirk. One page that summarizes `docs/validation/correlation_ml_totals.md` (Parts 1 to 3). Measured at Pinnacle's closing lines
in CFB, NFL, NBA, NHL and CBB regular-season games, 2020 to 11/28/2026. Threshold set before the tests: |phi| >= 0.15 counts as one
position. Paper research only; nothing here changes a rule or a size. Pre-registrations: f1a56cf9de (Part 1), b89d972471 (Part 2),
9516c1b75b with correction af8f545705 (Part 3).

## Count as ONE position when sizing

| Pair (same game) | phi by sport | Two-bet variance vs independent |
|---|---|---|
| Team total + game total, same direction (team Under + game Under) | +0.49 to +0.63 | 1.49 to 1.63x (measured 11/29) |
| Team total + the side that wins with it (team Over + that team's spread or ML; team Under + the other team's spread or ML, e.g. JXST TT Under + DEL -2.5) | +0.23 to +0.61 (spread +0.36 to +0.61) | 1.25 to 1.61x |

## Count as SEPARATE bets

| Pair | Largest phi measured (300+ games) | Two-bet variance vs independent |
|---|---|---|
| Side (ML or spread) + same-game total, any direction (fav + Over, dog + Under) | +0.118 (CFB -400+ favorite spread + Over); every sport overall within +/-0.05 | at most 1.05x overall, 1.12x worst band |
| Totals in different games on the same night (a card of unders) | +0.039 (NFL kickoffs within an hour); every sport within +/-0.01 overall | about 1% more for a 2 to 5 bet card; 15 to 20% across a whole 30+ game CBB or CFB slate |

## A partial hedge (less risk than two bets)

| Pair (same game) | phi | Two-bet variance vs independent |
|---|---|---|
| Team total + the side that wins against it (team Over + the other team's side; team Under + that team's side) | -0.33 to -0.61 | 0.39 to 0.62x |
| Team total + game total, opposite directions (team Over + game Under) | -0.49 to -0.63 | 0.37 to 0.47x (measured 11/29) |

## Not measured yet

- First half vs full game (needs first-half closing lines and halftime scores; a data build, not a single run).
- Player props vs game total or side.
- MLB, soccer, tennis: not in these tests.

## Notes

- "Dog + Under correlates, fav + Over only slightly": the two are the same phi (each is the other with both results flipped). The dog
  side's lift is about 2.3x larger in CFB and NBA (a dog win raises the Under's hit rate about 2 points; a favorite win raises the
  Over's under 1 point), but 2 points is not a stacked position.
- Closing lines only; a bet taken earlier at a different number is a different pair. Team totals are implied from the closing spread
  and total, not posted team-total lines.
