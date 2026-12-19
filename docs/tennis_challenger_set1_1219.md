# Tennis first-set favourite: is Challenger worth it? (12/19)

Sean (12/19): "Are the records updating for the Challenger set 1 bets? Are those markets even available anywhere? Is it worth it?"

## 1. Why Challenger rows were not graded (fixed)

- The first-set grader in `sharp/tennis_watch.py` had three results sources: ESPN, a Kalshi ticker stored on the row, and Flashscore.
  - ESPN only covers ATP and WTA tour events.
  - The Kalshi ticker was only logged for the tour set series (KXATPSETWINNER / KXWTASETWINNER).
  - Flashscore broke when the site was redesigned around 12/17: the listing reader read no times and no names. It had also only ever opened match pages that had a parsed start time, so 499 listed matches were never opened.
- Fix:
  - `sharp/tennis_kalshi_results.py` now stores Kalshi set-1 settlements for every level: KXATPSETWINNER, KXWTASETWINNER, KXATPCHALLENGERSETWINNER, KXWTACHALLENGERSETWINNER, KXITFSETWINNER and KXITFWSETWINNER.
  - Checked against existing grades: 62/62 agree with the ESPN and Flashscore grades, and 74/74 agree with Flashscore first sets.
  - Flashscore now uses the new page selectors. A listing with no times and no names now fails loudly. A row with no listed time falls back to when it was first seen.
  - `loggers/tennis_lines.py` now logs Kalshi Challenger and ITF set-1 quotes.
- Backfill: 27 of the 33 stuck rows are now graded.
  - The 6 left are 3 Challenger rows from 11/17-11/20, 2 qualifying rows (11/01 and 11/23) and 1 row labelled ATP main on 12/09.
  - Kalshi's Challenger set series only starts 11/24, Flashscore only starts 12/10, and ESPN does not carry these matches. Kalshi also has no set-1 market for the 12/09 match.

## 2. Record by level (all tennis_fs_fav rows, 1u flat at the logged price, Oct 25 - Dec 19)

| level | rows | graded | W-L | units | ROI | CLV vs no-vig close (avg, cents) | CLV > 0 | Pinnacle set-1 limit (median) |
|---|---|---|---|---|---|---|---|---|
| Main draw (ATP/WTA) | 45 | 44 | 30-14 | +2.06 | +4.7% | -0.68 | 7/42 | $1,975 |
| Challenger | 44 | 40 | 32-8 | +8.43 | +21.1% | -0.62 | 9/43 | $750 |
| Qualifying | 5 | 3 | 2-1 | +0.67 | +22% | -0.81 | 2/5 | $1,138 |
| Exhibition | 6 | 6 | 6-0 | +3.63 | +61% | -0.09 | 3/6 | $2,250 |

The live lane (record since the 12/10 reset) is a separate cut: 26-13, +4.16u at 1u.
Challenger CLV is negative on average: only 9 of 43 rows beat the no-vig close. The +21% is about 2 standard errors on 40 bets, and the closing line does not back it.

## 3. Could we actually fill at our price? (trades after the flag, before the start, at or better than the logged price)

| level | Kalshi set-1 listed | Kalshi pregame $ (median) | Kalshi or Polymarket at-or-better: at least $25 | at least $100 |
|---|---|---|---|---|
| Main draw | 44/45 | $847 | 29/45 (64%) | 25/45 (56%) |
| Challenger | 37/44 | $8 | 10/44 (23%) | 8/44 (18%) |
| Qualifying | 3/5 | $10 | 1/5 | 0/5 |

- Polymarket listed a set-1 market for 30 of the 44 Challenger matches, but almost no trading happened before the start (median $0).
- Novig quoted set 1 on every Challenger row, but no size is logged. The spread is about 5.5 cents, with 77% of quotes wider than 4 cents, the same as on tour rows.
- ProphetX: the logger has no tennis.
- No Slam or Masters qualifying events fell in the window (it is the off-season). The 5 qualifying rows are too few to judge. Australian Open qualifying (January) is the first real test.

## 4. Recommendation (staged for Sean, nothing applied)

1. **Keep Challenger on paper.** It is cheap now: Kalshi grades it automatically. Do not make it live: there is no closing-line value, fills were possible on only about 1 in 5 rows, and the Pinnacle limit is about a third of main draw's.
2. **Slam and Masters qualifiers: not live yet.** n=5, with thin Kalshi volume. Re-check after Australian Open qualifying (January 2027) with at least 20 rows. Promote only if CLV is above 0 and at least half the rows were fillable for $100.
3. **Do not drop Challenger tracking.** It costs nothing and is the biggest sample for the rule.
