# Side and total correlation: is "favorite ML + Over" one position? (td_corr_backtest)

Asked by Sean 11/28/2026. Paper research only; no rule, sizing or board change. Results go below the pre-registration, which was
committed before any outcome was computed.

## Pre-registration (written and committed before looking: f1a56cf9de, 11/28/2026 6:47 PM ET)

**Data.** `data/oddsapi/odds.sqlite` (games + results), Pinnacle closing lines only (`pin_close_home/away` are Pinnacle's de-vigged
closing win probabilities; `pin_close_sp` the home spread; `pin_close_tot` the total). Sports: CFB, NFL, NBA, NHL, CBB. Games starting
2020-01-01 through 2026-11-28 with a final score, both closing ML probabilities, a closing spread and a closing total. Regular season
only (`sharp/rule_replay.regular_season`: ESPN season type 2; blank type counts as regular except the 2020 NHL/NBA bubble). Nothing is
filled from another book; a game missing any Pinnacle close is dropped. Counts by sport are reported. Known gap before looking: NFL
2024-2026 Pinnacle ML closes exist for only about half the games.

**Definitions.**
- Favorite = the side with the higher closing de-vigged probability; exact 0.5 games are dropped from the ML and spread sections.
- ML result: favorite won (overtime and shootouts count, as ML bets settle). Spread result: favorite covered the closing spread; a push
  is dropped from that pair. Over result: final total above the closing total; a push is dropped from that pair.
- Price bands on the favorite's fair closing price: -100 to -200 (p 0.500 to 0.667), -200 to -400 (0.667 to 0.800), -400 and longer
  (0.800+). The dog is the mirror (+100 to +200, +200 to +400, +400+).
- Total size: within each sport, thirds (low, mid, high) of the closing total over the whole sample.
- phi = the Pearson correlation of the two 0/1 results, with a 95% interval (Fisher z, n - 3).

**What phi can and cannot say.** phi is the same number for a pair and for both its complements: phi(favorite ML, Over) =
phi(dog ML, Under). So "dog + Under correlates, favorite + Over only slightly" cannot be a difference in phi. It can be a difference in
lift, which is reported for both:
- lift(Over | favorite wins) = P(Over | favorite wins) - P(Over)
- lift(Under | dog wins) = P(Under | dog wins) - P(Under)
Both equal cov / P(that side wins), so the dog's lift is larger by P(fav wins) / P(dog wins). Both lifts are reported, not chosen
after the fact.

**Outputs.**
1. phi(fav ML win, Over) by sport, by price band, by total third; n, 95% interval, and both lifts.
2. The same for spread: phi(fav covers, Over).
3. Joint rates for the 4 combos (fav+Over, fav+Under, dog+Over, dog+Under) against the independence product, for ML and for spread.
4. Risk of holding two bets: each bet 1 unit at its fair closing price (ML pays 1/p - 1, loses 1; spread and total at even money, +1
   or -1), the variance of the 2-bet P/L against the sum of the two variances (the independent case). Ratio = 1 + 2 cov / (var1 + var2).
5. Control: team total vs game total. A team's implied total = (closing total + favorite margin) / 2 for the favorite, (total -
   margin) / 2 for the dog; result = the team scored over it (exact hit dropped). phi(team over, game over), both teams, per sport.

**Decision rule (set now).** A pair with |phi| >= 0.15 counts as one position when sizing; below that, independent. Applied per sport,
and per price band where the band has 300+ games. If the 95% interval straddles 0.15, it is reported as "borderline" and the point
estimate decides.

**Script.** `sharp/research/corr_ml_totals.py` (committed with the results). Run once; any re-run with changed definitions gets a
dated note here.

## Results (pre-registration f1a56cf9de; run once at 6:47 PM ET 11/28/2026, 23:47:41Z, 36 seconds after it; committed 9223734e3f 6:50 PM; `sharp/research/corr_ml_totals.py`, numbers in `data/research/corr_ml_totals.json`)

Answer: at the closing line, the side result and the total result are close to independent in all five sports. No pair reaches the
pre-registered |phi| >= 0.15 in any sport or any band with 300+ games. The control (team total vs game total) comes out at
0.49 to 0.63, so the method does pick up a real correlation where one exists.

### 1 and 2. phi by sport (95% interval), with both lifts

| Sport | Games | ML: phi(fav wins, Over) | Over lift if fav wins | Under lift if dog wins | Spread: phi(fav covers, Over) | Control: phi(fav team over, game Over) |
|---|---|---|---|---|---|---|
| CFB | 4,687 | +0.027 (-0.002, +0.056) | +0.8 pts | +2.2 pts | +0.050 (+0.021, +0.079) | +0.556 |
| NFL | 1,346 | +0.012 (-0.042, +0.066) | +0.4 | +0.9 | -0.037 (-0.092, +0.017) | +0.556 |
| NBA | 7,317 | +0.027 (+0.004, +0.050) | +0.9 | +2.0 | -0.002 (-0.025, +0.021) | +0.618 |
| NHL | 7,698 | -0.004 (-0.027, +0.019) | -0.2 | -0.3 | +0.042 (+0.019, +0.064) | +0.531 |
| CBB | 25,770 | -0.009 (-0.021, +0.003) | -0.3 | -0.7 | -0.019 (-0.031, -0.006) | +0.630 |

ML n is a little below games (ML ties and total pushes dropped). "Lift" = how many points the second bet's win rate rises when the
first one wins. Sean's direction is right where there is any effect at all (CFB, NBA): the dog-and-Under lift is about 2.3 times the
favorite-and-Over lift, as the pre-registration said it must be (same phi, divided by the smaller dog win rate). But it is about 2
points, not a stacked position. In NHL and CBB it is zero or slightly the other way.

By favorite price band (phi, n):

| Sport | ML -100 to -200 | ML -200 to -400 | ML -400+ | Spread -100 to -200 | Spread -200 to -400 | Spread -400+ |
|---|---|---|---|---|---|---|
| CFB | +0.021 (1,641) | +0.026 (1,388) | +0.032 (1,602) | +0.017 (1,599) | +0.010 (1,355) | **+0.118** (1,573), interval to +0.166 |
| NFL | +0.005 (747) | +0.027 (453) | +0.015 (121, under 300) | -0.051 (725) | -0.033 (445) | +0.044 (117, under 300) |
| NBA | +0.010 (3,594) | +0.033 (2,346) | +0.031 (1,293) | +0.000 (3,530) | -0.001 (2,304) | -0.011 (1,276) |
| NHL | -0.010 (5,954) | +0.022 (1,315) | -0.017 (42, under 300) | +0.029 (5,954) | +0.092 (1,315) | +0.193 (42, under 300) |
| CBB | -0.014 (11,512) | -0.022 (7,526) | +0.005 (6,422) | -0.017 (11,289) | -0.036 (7,392) | -0.002 (6,312) |

By total third, the largest is CFB spread in low totals (under 50): +0.086 (1,471), and NHL spread at a 5.5 total: +0.096 (1,895).
Every ML cell by total third is within +/-0.042.

The biggest real effect is big favorites laying points: CFB -400+ spread +0.118 (a heavy favorite that covers a big number tends to put up
points). That falls under the threshold; its interval reaches +0.166, which makes it "borderline", and by the pre-registered rule the
point estimate decides, so it counts as independent. NHL -400+ spread is +0.193, but on 42 games, which is under the 300-game floor.

### 3. Joint win rates (observed vs the independence product)

| Sport | fav ML + Over | fav ML + Under | dog ML + Over | dog ML + Under |
|---|---|---|---|---|
| CFB | 36.8% vs 36.2% | 36.3% vs 36.9% | 12.7% vs 13.3% | 14.2% vs 13.6% |
| NFL | 32.5% vs 32.2% | 34.1% vs 34.4% | 15.9% vs 16.2% | 17.6% vs 17.3% |
| NBA | 35.2% vs 34.6% | 33.0% vs 33.7% | 15.5% vs 16.1% | 16.3% vs 15.7% |
| NHL | 30.7% vs 30.8% | 30.6% vs 30.5% | 19.6% vs 19.5% | 19.2% vs 19.3% |
| CBB | 35.7% vs 35.9% | 35.6% vs 35.4% | 14.7% vs 14.5% | 14.1% vs 14.3% |

Spread: every combo is within 1.2 points of the product (largest: CFB favorite covers + Over 25.9% vs 24.6%; NHL puck-line favorite
covers + Over 20.8% vs 19.7%).

### 4. Risk of holding two bets

Variance of the 2-bet P/L over the independent case (1 unit each at the fair closing price; 1.00 = independent, 2.00 = one bet doubled):

| Sport | fav ML + Over | dog ML + Under | fav ML + Under | dog ML + Over | fav spread + Over | dog spread + Under |
|---|---|---|---|---|---|---|
| CFB | 1.022 | 1.014 | 0.978 | 0.986 | 1.050 | 1.050 |
| NFL | 1.000 | 1.009 | 1.000 | 0.991 | 0.963 | 0.963 |
| NBA | 1.015 | 1.021 | 0.985 | 0.979 | 0.998 | 0.998 |
| NHL | 0.996 | 0.998 | 1.004 | 1.002 | 1.042 | 1.042 |
| CBB | 0.988 | 0.994 | 1.012 | 1.006 | 0.981 | 0.981 |

The worst case anywhere with 300+ games is CFB -400+ favorite spread + Over at 1.118 (phi +0.118; NHL -200 to -400 puck line +
Over 1.092). Holding a side and a total in the
same game adds at most about 5% to the variance of the two bets in any sport overall. Counting them as one position would treat
them as 100% more.

### 5. The rule for Kirk

- **Side (ML or spread) + same-game total: independent.** Size each on its own, in all five sports and all price bands. No measured
  pair reaches |phi| 0.15 (largest with 300+ games: CFB big-favorite spread + Over, +0.118). This holds for both directions: fav +
  Over and dog + Under are the same phi.
- **Team total + same-game total, same direction: one position** (phi +0.49 to +0.63, every sport). A team Under plus a game Under
  counts as one bet when sizing. Opposite directions (team Over + game Under) partly offset.
- **Not measured here:** team total vs side (for example JXST team total Under + DEL -2.5) was not in the pre-registration, so it gets
  no rule from this test. It needs its own pre-registered run.

### Limits

- Closing lines only. A bet placed earlier at a different number is a different pair; the result says the close prices the
  side-total link, not that an early bet has none.
- NFL is the thinnest sample (1,346 games; Pinnacle ML closes for about half of 2024-2026), and its intervals are about +/-0.055.
- Regular season only. Pushes and ties are dropped from each pair.
- Measured on results, not P/L at actual prices; the variance ratios use fair closing prices.

## Part 2: team total vs side. Pre-registration (written and committed before looking, 11/29/2026 12:50 AM ET, b89d972471)

The 11/28 test left team total vs side unmeasured. Same data, filters, definitions and decision rule as above (Pinnacle closes,
CFB/NFL/NBA/NHL/CBB, 2020 to 11/28/2026 regular season, |phi| >= 0.15 = one position; 300-game floor per band; pushes dropped).

- Team total line: the database holds no team-total market, so each team's implied total from the closing lines is used, as in the
  control above: favorite (total + margin) / 2, dog (total - margin) / 2. Result: the team scored over it (exact hit dropped).
  Limit, stated now: a posted team-total line can differ from this by a half point or more, and its price is not known.
- Pairs, for the favorite and for the dog separately:
  1. team over its total vs the same team covering the closing spread;
  2. team over its total vs the same team winning the ML;
  3. team over its total vs the OTHER team covering (the JXST team total Under + DEL -2.5 case: phi(JXST over, DEL covers) is the same
     number with the sign flipped, as a JXST cover is a DEL non-cover).
- Reported per sport and by the favorite's price band, with n, 95% interval, joint rates against the product, and the 2-bet variance
  ratio (both legs at even money for spread and team total, ML at the fair close).
- Script: `sharp/research/corr_tt_side.py`. Run once.

## Part 2 results (pre-registration b89d972471; run once at 12:51 AM ET 11/29/2026, 05:51:01Z; committed b14806d2c7 12:53 AM; `sharp/research/corr_tt_side.py`, numbers in `data/research/corr_tt_side.json`)

Answer: a team total and a side in the same game are strongly correlated in every sport, every direction and every price band. They
are one position. Every phi below is far past 0.15, and every 95% interval is tight.

| Sport | Games | Fav team over + fav covers | Dog team over + dog covers | Fav team over + fav ML | Dog team over + dog ML |
|---|---|---|---|---|---|
| CFB | 4,687 | +0.518 (n 4,548) | +0.486 (4,537) | +0.371 (4,652) | +0.378 (4,641) |
| NFL | 1,346 | +0.443 (1,290) | +0.524 (1,299) | +0.424 (1,323) | +0.425 (1,332) |
| NBA | 7,317 | +0.402 (7,135) | +0.420 (7,129) | +0.392 (7,258) | +0.361 (7,252) |
| NHL | 7,698 | +0.609 (7,175) | +0.546 (7,262) | +0.566 (7,175) | +0.580 (7,262) |
| CBB | 25,770 | +0.376 (25,052) | +0.413 (25,037) | +0.325 (25,519) | +0.350 (25,504) |

Lowest in any band with 300+ games: CBB -400+ dog team over + dog ML, +0.234 (6,442). Spread pairs run +0.36 to +0.61 in every band.

The JXST case: JXST team total Under + DEL -2.5 is "JXST under" with "DEL covers". It equals the dog-team-over-vs-dog-covers phi
with both sides flipped: +0.41 to +0.55 by sport (CBB +0.413 to NHL +0.546). Strongly one position. A team Under + the other side's spread, or a team Over + its
own spread, both stack.

Joint rates (fav team over + fav covers vs the product): CFB 37.9% vs 24.9%, NFL 35.2% vs 24.1%, NBA 35.4% vs 25.3%, NHL 31.8% vs
17.0%, CBB 34.5% vs 25.1%.

Two-bet risk (variance of the 2-bet P/L over the independent case): team over + own cover 1.38 to 1.61 (NHL 1.61, CFB 1.52, NFL 1.44 to
1.52, NBA 1.40 to 1.42, CBB 1.38 to 1.41); team over + own ML 1.25 to 1.55. The opposite pairing (team over + the other side
covering) is a partial hedge: 0.39 to 0.62.

### Updated rule for Kirk (both parts)

- Side + same-game total: independent (part 1).
- Team total + same-game total, same direction: one position (part 1 control, +0.49 to +0.63).
- Team total + side that wins with it (team Over + that team's side; team Under + the other team's side): one position (+0.23 to +0.61).
- Team total + side that wins against it (team Over + the other team's side; team Under + that team's side): a partial hedge, not
  extra exposure.

Limit, as pre-registered: team totals here are implied from the closing spread and total, not the posted team-total line and price.


## Part 3: same-night totals across games. Pre-registration (written and committed before looking: 9516c1b75b, 11/29/2026 2:09 AM ET)

Question: when the board holds several totals in different games on the same night (a card of CBB unders, two NHL unders), are they
one position? Picked over first half vs full game, which needs first-half closing lines (the Odds API derivative pulls hold
snapshots, not closes, and the local copy is damaged) and halftime scores matched from the box scores: a data build, not one run.

Same data, games, filters and decision rule as Part 1 (Pinnacle closes, CFB/NFL/NBA/NHL/CBB, 2020 to 11/28/2026 regular season, total
pushes dropped, |phi| >= 0.15 = one position).

- Pairs: every pair of two different games in the same sport whose starts fall on the same US Eastern date. Result per game: Over
  (1) or Under (0) against its closing total.
- phi over all such pairs, per sport. Because pairs from one night share games, the 95% interval is from a bootstrap over nights
  (1,000 resamples of whole nights, seed 1128), not from the pair count.
- Also per sport: the same for pairs whose starts are within 60 minutes of each other (same window), and for pairs in the same
  conference (CFB and CBB, from the `conf` result field; skipped where it is blank).
- Card risk: for each night with 5+ games, the count of Overs; its variance across nights against the binomial variance from each
  night's own Over rate (dispersion ratio; 1.00 = independent). Plus the implied average pairwise phi from that ratio.
- Control (should be about 0): pairs of games in the same sport on dates exactly 7 days apart.
- Script: `sharp/research/corr_same_night.py`. Run once.

Correction to the Part 3 pre-registration, committed before running (af8f545705, 11/29/2026 2:09 AM ET):
- Card risk: the binomial variance uses the sport's pooled Over rate over the whole sample, not each night's own rate (a night's own
  rate is computed from the same count, which makes the ratio close to 1 by construction).
- Same-conference pairs are dropped: the `conf` result field is a conference-game flag (0 or 1), not the conference name, so it
  cannot pair games by conference. No substitute is used.

## Part 3 results (pre-registration 9516c1b75b, corrected af8f545705; run once 11/29/2026; `sharp/research/corr_same_night.py`, numbers in `data/research/corr_same_night.json`)

Deviation, found after the run: Part 3 kept every game with a closing total and a final score; Part 1 also required the ML and spread
closes. So Part 3 has more games (CFB 5,040 vs 4,687; NFL 1,733 vs 1,346; CBB 28,546 vs 25,770). Not re-run with Part 1's filter.

Answer: totals in different games on the same night are independent. No sport comes close to 0.15.

| Sport | Games | Nights | Same-night phi (95% night bootstrap) | Pairs | Within 60 min phi | Control, 7 days apart |
|---|---|---|---|---|---|---|
| CFB | 5,040 | 337 | +0.004 (-0.005, +0.012) | 94,877 | +0.009 (-0.006, +0.026) | -0.001 |
| NFL | 1,733 | 155 | +0.004 (-0.017, +0.025) | 8,288 | +0.028 (-0.005, +0.065) | -0.006 |
| NBA | 7,253 | 980 | +0.004 (-0.009, +0.017) | 27,037 | +0.009 (-0.008, +0.025) | -0.001 |
| NHL | 7,355 | 1,014 | -0.007 (-0.018, +0.003) | 29,214 | -0.013 (-0.028, +0.002) | -0.007 |
| CBB | 28,546 | 852 | +0.002 (0.000, +0.005) | 827,187 | +0.003 (-0.001, +0.007) | +0.000 |

Card risk (nights with 5+ games; variance of the night's Over count over the binomial variance at the sport's pooled Over rate):

| Sport | Nights | Games per night | Dispersion ratio | Implied pairwise phi |
|---|---|---|---|---|
| CFB | 135 | 32.5 | 1.17 | +0.004 |
| NFL | 118 | 12.2 | 1.03 | +0.003 |
| NBA | 827 | 8.2 | 1.04 | +0.005 |
| NHL | 714 | 8.9 | 0.93 | -0.008 |
| CBB | 790 | 35.9 | 1.15 | +0.003 |

A pairwise phi of +0.003 is nothing for 2 to 5 bets (variance up about 1%), and it only adds up across a whole slate: on a 36-game CBB
night it is the 15% shown. The pooled rate also folds in season drift in the Over rate, so these ratios are an upper bound.

Rule: totals in different games on the same night count as separate bets, in every sport.

### Part 3 on the pre-registered games (11/29/2026 2:50 AM ET; `--part1-filter`, `data/research/corr_same_night_part1.json`)

The deviation above, closed: the same script run once more on Part 1's games (closing ML and spread required too, pick'ems dropped).

| Sport | Games | Same-night phi (95% night bootstrap) | Pairs | Within 60 min phi | Control, 7 days apart | Dispersion ratio (implied pairwise phi) |
|---|---|---|---|---|---|---|
| CFB | 4,631 | +0.003 (-0.006, +0.012) | 77,091 | +0.007 | -0.003 | 1.15 (+0.004) |
| NFL | 1,325 | +0.006 (-0.019, +0.033) | 6,233 | +0.039 (-0.005, +0.080) | -0.009 | 1.05 (+0.005) |
| NBA | 7,233 | +0.005 (-0.008, +0.017) | 26,897 | +0.009 | -0.001 | 1.05 (+0.006) |
| NHL | 7,311 | -0.007 (-0.017, +0.003) | 28,872 | -0.012 | -0.008 | 0.93 (-0.008) |
| CBB | 25,460 | +0.004 (+0.001, +0.006) | 655,624 | +0.004 | +0.000 | 1.20 (+0.004) |

Same answer on both game sets: independent. The largest is NFL kickoffs within an hour, +0.039, with an interval that reaches +0.080,
still half the 0.15 bar.

## Addendum 11/29/2026 4:00 AM ET: two-bet variance for the Part 1 control (not pre-registered; descriptive)

Part 1 reported the control's phi but not its variance; the rule sheet had it derived from phi. Measured on the Part 1 games, both legs
at even money (variance of the 2-bet P/L over the independent case):

| Sport | Fav team total + game total, same direction (n) | Dog team total + game total, same direction (n) | Fav team Over + game Under |
|---|---|---|---|
| CFB | 1.556 (4,596) | 1.493 (4,585) | 0.444 |
| NFL | 1.556 (1,307) | 1.541 (1,316) | 0.444 |
| NBA | 1.618 (7,175) | 1.605 (7,169) | 0.382 |
| NHL | 1.531 (6,788) | 1.497 (6,875) | 0.469 |
| CBB | 1.630 (25,211) | 1.631 (25,196) | 0.370 |

