# Sharp lanes: new status TRACKED (Sean, Dec 19)

> **Update Dec 20 (Sean):** NHL sharp A/B/C are TRACKED too ("Any sport with a sharp sample needs to go in there"). The "Still paper: NHL" lines below are superseded. See [RECORDS_TENNIS_NHL_1220.md](RECORDS_TENNIS_NHL_1220.md).

Sean: "May want to turn all non-NHL sharp stuff back on in the bet tracker, just to see how it continues to trend. I can always move them all back to paper, but put sizing as paper. We will however bet soccer, and I may need to start just betting all NBA sharp too?"

## What changed

- New lane status **tracked** (`sharp/lane_tiers.py` section 18). It counts in the record like a live lane: every graded row of the lane's history, 1u flat. Its real-money size is 0. It is never alerted as a bet and never auto-bet.
- **Tracked now:** every sharp-flag lane (grade A, B or C by sport) that is not live and not NHL. That is NFL A/B/C, college football A/B/C, NBA A and C, and college basketball A/B/C. Any new sport that shows up later (women's college basketball, MLB, soccer grade C) is tracked automatically.
- **Still paper:** NHL sharp A, B and C.
- **Still live (bet):** soccer sharp A and B, and NBA sharp B.
- **Watch signals** ("sharp watch") are not a lane and are never counted.
- **Board:** a tracked sharp row shows the blue pause flag with the word TRACKED in the size column, where it used to say "paper no units". The flag key at the top lists TRACKED ("counted, never bet"). On the bet tracker's Sharp tab, a tracked row is labelled "tracked, no units".
- **Sizing:** `sharp/bet_log.py size_units` returns 0 for any tracked-lane row flagged or starting from 2026-12-19 09:00 UTC. Older rows keep the size they had when they were tracked.
- **Never auto-bet (Mac side):** `tools/betting/autobet_scope.py` refuses any bet_log row the tracker stamped `lane_tier: tracked`. This covers sharp rows and prop rows. `place_lock.placing()` runs that check for every order that is not a manual Sean order, so it raises Blocked. Tests: `tools/betting/tests/test_sharp_tracked_1219.py`.
- **To move them all back to paper:** set `TRACKED_ON = False` in `sharp/lane_tiers.py`, or move single lanes back with `TRACKED_EXCLUDE`. Their whole history leaves the record on the next build.

## Per-lane records (Sharp flags tab: flat 1u a flag at the logged price, whole history)

Source: bet_log built 2026-12-19T09:16Z. CLV is the average closing value in no-vig points against the close.

| Lane | Status now | Before (counted) | After (counted) | CLV |
|---|---|---|---|---|
| sharp A soccer | live | 70-66, +11.12u, +8.2% | same | +0.08 on 129 |
| sharp B soccer | live | 4-4, -0.07u, -0.9% | same | -0.66 on 4 |
| sharp B nba | live | 55-43, +7.03u, +7.2% | same | -0.82 on 96 |
| sharp A nba | tracked | not counted | 44-50, -5.31u, -5.6% | -0.22 on 93 |
| sharp C nba | tracked | not counted | 8-10, -3.13u, -17.4% | +1.22 on 18 |
| sharp A nfl | tracked | not counted | 38-44, -4.99u, -6.1% | +0.21 on 76 |
| sharp B nfl | tracked | not counted | 10-3, +3.72u, +28.6% | -0.57 on 12 |
| sharp C nfl | tracked | not counted | 7-6, +0.41u, +3.2% | +0.77 on 13 |
| sharp A cfb | tracked | not counted | 56-56, -4.45u, -4.0% | +0.32 on 89 |
| sharp B cfb | tracked | not counted | 10-4, +11.41u, +81.5% | +0.84 on 11 |
| sharp C cfb | tracked | not counted | 3-5, -2.17u, -27.1% | +1.01 on 7 |
| sharp A cbb | tracked | not counted | 6-12, -7.42u, -41.2% | -4.33 on 17 |
| sharp B cbb | tracked | not counted | 23-12, +7.84u, +22.4% | -0.36 on 30 |
| sharp C cbb | tracked | not counted | 46-36, +7.44u, +9.1% | +0.24 on 74 |
| sharp A nhl | paper | not counted | not counted (38-54, -18.40u, -20.0%) | |
| sharp B nhl | paper | not counted | not counted (2-7, -2.17u, -24.1%) | |
| sharp C nhl | paper | not counted | not counted (6-3, +3.59u, +39.9%) | |
| **Sharp flags tab total** | | **129-113, +18.08u, +7.5%** (CLV -0.31 on 229) | **380-351, +21.44u, +2.9%** (CLV -0.11 on 669) | |

## NBA sharp: A vs B, and "bet all NBA sharp?"

| Slice | Sample | Record | Units | ROI | CLV (pts) | Beat close | First half / second half ROI |
|---|---|---|---|---|---|---|---|
| NBA A, whole history | 94 | 44-50 | -5.31u | -5.6% | -0.22 | 48% | +1.5% / -12.8% |
| NBA B, whole history | 98 | 55-43 | +7.03u | +7.2% | -0.82 | 40% | +6.7% / +7.6% |
| **NBA A+B together** | 192 | 99-93 | +1.72u | **+0.9%** | -0.52 | 44% | +3.7% / -1.9% |
| NBA A since B went live (11/24) | 42 | 18-24 | -4.14u | -9.9% | -0.49 | 51% | |
| NBA B since 11/24 | 45 | 25-20 | +0.70u | +1.5% | -0.49 | 39% | |
| NBA A+B since 11/24 | 87 | 43-44 | -3.44u | -4.0% | -0.49 | 45% | |
| NBA A in December | 26 | 8-18 | -7.28u | -28.0% | -1.04 | | |
| NBA B in December | 35 | 20-15 | -0.02u | -0.1% | -0.37 | | |

None of these is statistically clear: the t-statistics are A -0.50, B +0.69 and A+B +0.12. Earlier research says the same:
- PAPER_SLICES (Dec 17): NBA A was -11.7%, with CLV -1.40.
- PAPER_SLICES (Dec 17): NBA B was +5.6%, with CLV -1.80. Its favourites slice was dropped.
- TRACKER_SIGNAL_HUNT R3: the sharp accounts pick the right side, but they pay about 0.6 points over Pinnacle's fair price. That leaves their own CLV negative, and copying them later does not work.

**Recommendation: no, don't bet all NBA sharp.** Over the whole history, betting A and B together would have been about break-even: +1.7u on 192 bets (+0.9%), which is less than the fees and price slippage cost. Since NBA B went live on 11/24, A and B together lost 4.0%.

NBA A is the part that loses, and it got worse in December (-28% on 26). Adding it would weaken the one NBA lane that has made money. NBA B is also soft: +1.5% since it went live, about even in December, and it loses to the close on 60% of flags. Keep NBA A as tracked (counted, not bet) and leave NBA B as it is. NBA B reaches 100 graded flags (its planned re-read) in about 2 more flags. Read it then, and judge it on its live-period record, not on the early paper rows.
