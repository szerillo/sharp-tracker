# Angles from the EVergreen teardown (Dec 12)

Input: Kirk's teardown `research/competitors/evergreenbets/REPORT.md` (competitor numbers are claims unless marked verified).
Our data: main `c6253c1c29` (bet_log built 2026-12-12 09:15 UTC), `data/research/novig_maker_history.txt`, `data/state/novig_quoter_record.json`.
No outcome was split by any new filter before writing this file: the only numbers read were volumes, field coverage and results that were
already published on main (maker study, paper-quoter record, lane record cards).

## The scale everything is measured in

Real-money bets (board status "bet"), games starting Oct 31 to Dec 11 (6 weeks): **107 a week, average 0.29u (about $146 at $500/u),
about $15,600 risked a week. One ROI point across the whole book is worth about $156 a week.** Venue mix of those bets: Novig 207,
Polymarket 163, DraftKings 112, FanDuel 60, Kalshi 52, Caesars 43. A filter that touches 10% of bets and improves them by 10 ROI points is
worth about $156 a week; anything that does not touch real-money volume is worth $0 until it creates a new lane.

## 1. Approaches

| # | Approach | Hypothesis | Data we already have | Still needed | Pre-registered test (metric, n, bar, holdout) | Expected edge | Build | Risk |
|---|---|---|---|---|---|---|---|---|
| A | Entry timing per lane | Some lanes fire early and the price keeps moving our way (or away); a lane-level "place in the last 30 min" or "place at the flag" rule changes the price on the same bet | bet_log `close_board` (each venue's bettable price at the close), `price`, `lead_h`, `depth` on every graded fire | Nothing for the read; a scheduled re-check in `place` to act on it | Spec 1 below. Metric is price only (same bet, same outcome), so the ROI difference is exactly the price difference: no outcome variance | 0 to 2 ROI pts on affected lanes | 1 day | Waiting can lose the bet (market pulled, depth gone); a close snapshot is not a fill |
| B | Sharp moved since open (EVergreen's "Pinnacle down since open") | Fires against the sharp move since our first tape point lose; fires with it win | bet_log `move_at_flag` (Pinnacle no-vig or main-line move from our first tape point to the flag) on 2,353 of 3,688 non-watch fires in 6 weeks; prior: 11/5 Polymarket re-score, with the move +5.5%, against it -8.4% out of sample (comment in `sharp/bet_log.py`) | Nothing | Spec 2 below | 5 to 10 ROI pts on the "against" slice (about 13% of real-money bets) | Hours | "First tape point" is not the true open; the slice is small |
| C | Novig maker quoting (live) | Bids 1c under Pinnacle fair in the last hour earn the close edge without paying spread | Public tape study (14M maker fills); a pre-registered paper quoter (`docs/novig_quoter_prereg.md`, 11/12) with a forward record 11/13 to 12/10 | Its registered evaluation (due after 11/26, not on file); then a live pilot is Sean's money call | Spec 3 below | Paper record: +0.74c close edge, about $47 a day expected at $100 quotes; settled so far -0.4% | Evaluation 1 day; live 1 to 2 weeks | Adverse selection on news; settled results lag the close mark (see Spec 3) |
| D | Pinnacle-limit weighting / "firm number" flag | Fair prices from low-limit Pinnacle lines (early, props) are noisy; fires priced off a firm (high-limit) number do better | `depth.pinnacle_limit` on 291 of 640 real-money bets (quartiles $2,000 / $4,500 / $7,500), logged by `loggers/lines.py` (maxRiskStake) | Nothing to test; a weighted fair is a code change in `fair.py` | ROI at our price by limit tercile, all graded fires, holdout = games after registration; bar: bottom-tercile ROI at least 5 pts under the top, one-sided p < 0.05, n >= 300 per tercile | 0 to 1 pt book-wide | 2 to 3 days | Limit is a proxy for time to start; must control for lead time |
| E | Kalshi late-flow expansion (NBA, CBB, NFL) | The NHL flow lane's mechanism (late one-sided taker dollars) carries to other Kalshi books | Kalshi trade tape (`data/kalshi/trades5`), `sharp/kalshi_flow.py`, `flow_grid.py`; the 10/29 audit found only NHL survived the taker fee | Nothing | Same rule (share >= 0.30, $500+, last 6h), other sports, paper forward 6 weeks; bar: n >= 150, ROI at our price after the fee > 0 with CI > 0 | Unknown; NHL lane +54.44u on 633 at flat 1u but z +1.70 | 3 to 5 days | The NHL lane itself is not yet significant |
| F | Quote-age gate + feed-lag breaker in `place` | Fills on quotes older than N seconds are worse than the quote | bet_log has no quote timestamp | Log quote time at placement (`tools/betting/place.py`, outside this repo) | None needed to switch on: it only refuses stale quotes. Log for 4 weeks, then report fill price minus quoted price by quote age | Protective | 1 day | Blocks some good fills if N is too tight |
| G | Crowding monitor | Exchange screens with auto-take (EVergreen Autopilot, "hundreds of thousands of bets") now take the stale Novig/Kalshi quotes our lanes would take | Novig public tape, Kalshi tape, Pinnacle tape | Nothing | Time from a Pinnacle move to the Novig price catching up, by week, Aug to Dec; bar for alarm: median half-life down 50%+ since November | Defensive | 1 to 2 days | Descriptive only |
| H | Replay EVergreen's published bot rule on our archive | Their v3 rule (EV 3 to 6.9% vs Pinnacle no-vig, -150 to +200) earns at book prices | Odds API game-line snapshots: Pinnacle + FD / DK / Caesars (and offshore, never cited); 2 to 3 pulls a day | Their "8+ books, under 60 s" rule cannot be replicated (7 books, 3-hour pulls) | Adapted rule, games after registration, 8 weeks; bar: n >= 300, ROI > 0 at the US-book price, CI > 0 | Prior is low: the 12/10 props search found 0 of 22,944 EV cells passing | 1 to 2 days | Stale-snapshot bias in our favour; label as adapted |
| I | EV upper cap (stale-price guard) | EV above about 7% is a wrong or stale price | `fair_at_flag` on every fire | Nothing | Not worth a test today: fires at 7%+ edge run 1.7 a week (0 to 3%: 150 a week; below 0: 364 a week). Our lanes are not EV screens | About $0 | Hours | None |
| J | Cross-exchange locks | Kalshi / Novig / Polymarket prices cross after fees | `sharp/arb_scan.py` on 5 and 10-minute ticks | Sub-minute quotes to know if a lock was takeable | Count locks >= 1% after fees with both legs >= $125 depth and a 60 s life; no ROI test (riskless if filled) | Small | 1 week | Leg risk; lifetimes shorter than our tick |
| K | Originated props at T-60 | Prop gaps pay more early, with CLV | 12/10 props search | Alternates stat map | Already run: 0 survivors; only NBA threes unders and NHL assists show positive CLV | Low | n/a | n/a |

## 2. Ranking: expected dollars a week at Sean's scale vs build cost

| Rank | Approach | Bets touched a week | Expected $ a week (range, [I]) | Build | Why this rank |
|---|---|---|---|---|---|
| 1 | B. Sharp moved since open | about 14 real-money bets ("against") | $0 to $200 | Hours | Cheapest; one prior result already points the same way; acts by removing bets, no new risk |
| 2 | A. Entry timing per lane | all 107 | $0 to $310 | 1 day | Outcome-free metric, so it resolves fast with low variance |
| 3 | C. Novig maker (registered evaluation, then a pilot) | new volume, about $2,700 a day filled on paper at $100 quotes | -$100 to +$400 | 1 day eval; 1 to 2 weeks live | Largest uncapped upside; the test is already registered and overdue |
| 4 | D. Pinnacle-limit weighting | up to 107 | $0 to $150 | 2 to 3 days | Data is logged; effect likely small after lead-time control |
| 5 | E. Kalshi flow expansion | new lane | $0 to $300 | 3 to 5 days | Depends on a mechanism not yet significant in NHL |
| 6 | F. Quote-age gate | about 70 exchange bets | protective | 1 day | Do it as hygiene, not research |
| 7 | G. Crowding monitor | 0 | defensive | 1 to 2 days | Tells us whether exchange lanes are getting crowded |
| 8 | H. EVergreen rule replay | new lane | $0 to $100 | 1 to 2 days | Mainly verifies their claim |
| 9 | J. Cross-exchange locks | new | small | 1 week | Needs faster data |
| 10 | I. EV cap | 1.7 fires | about $0 | Hours | Irrelevant to our lanes today |
| 11 | K. Props at T-60 | n/a | low | n/a | Already tested |

## 3. Test specs for the top 3 (registered by the commit that adds this file)

### Spec 1 (approach B): sharp moved since open
- Rows: every graded non-watch fire in bet_log (live and paper, all lanes), counted rows only, excluded rows out, with `move_at_flag`.
- Groups: AGAINST = `move_at_flag.pts` <= -1.0 (moneylines: no-vig probability points; spreads and totals: line points <= -0.5);
  WITH = pts >= +1.0 (lines >= +0.5); FLAT = the rest. Fires without `move_at_flag` are reported, not tested.
- Grading: flat 1u at the logged price (favourites to win 1u, even or plus money risking 1u). ROI at our price; CLV beside it, not used.
- Spans: PRIMARY = games starting 2026-10-31 to 2026-12-11 (exists, not yet read by this split). CONFIRM = games starting after this
  commit through 2027-01-09.
- Bar: AGAINST ROI minus (WITH + FLAT) ROI <= -5 pts, one-sided p < 0.05 with standard errors clustered by game, AGAINST ROI < 0,
  AGAINST n >= 300, in BOTH spans. Reported by family (system, sharp, tennis, paper) as description only.
- Power: with about 600 AGAINST fires and about 2,000 others, the difference has a standard error near 4.6 pts; a true -8 pt gap passes
  about 55% of the time in one span. This is a two-span test, so a pass is strong and a fail is not proof of no effect.
- Trials: 1 (plus 4 descriptive splits, not tested).
- If it passes: recommend that AGAINST fires on real-money lanes go to paper (display only until Sean says otherwise).

### Spec 2 (approach A): entry timing per lane
- Rows: every graded fire on an exchange or US book (Novig, Kalshi, Polymarket, FanDuel, DraftKings, Caesars) with `close_board` holding
  the same venue, `lead_h` >= 0.5, games starting after this commit through 2027-01-09 (decision span); Oct 31 to Dec 11 is reported for
  sizing only.
- Metric per bet: `close_board[venue]` minus `price` in implied-probability points (positive = the price got worse by waiting; negative =
  waiting would have paid less). Converted to ROI points at the bet's price for the dollar figure. No outcomes needed: same bet, same result.
- Per lane, and pooled across live lanes. Standard errors clustered by game.
- Bar per lane: mean <= -0.75 pts with 90% CI upper bound < 0, n >= 60 bets on >= 30 games, and same-venue depth at the close at least the
  stake on >= 80% of those bets (`depth`). Holm across the live lanes tested.
- Trials: one per lane tested (about 33) + 1 pooled.
- If a lane passes: recommend "place in the last 30 minutes" for that lane; if a lane shows the opposite (mean >= +0.75, CI lower > 0),
  recommend "place at the flag, never wait".

### Spec 3 (approach C): Novig maker, run the registered test as written
- Run `docs/novig_quoter_prereg.md` exactly: games 2026-11-13 to 2026-11-26, the five groups, its three bars and the go/no-go. Nothing is
  re-tuned. Report 2026-11-27 to 2026-12-10 as a second window separately (not part of the decision).
- Forward record already published on main (`data/state/novig_quoter_record.json`, 11/13 to 12/10, 3,113 fills, $75,827 filled):

| Group | Fills | Games | Close edge (c) | 90% low | Next reading (c) | Settled P&L | Settled ROI | Expected at close |
|---|---|---|---|---|---|---|---|---|
| All headline groups | 3,113 | 728 | +0.74 | +0.66 | +1.02 | -$301 | -0.4% | +$1,324 |
| Game moneyline | 869 | 254 | +0.63 | +0.40 | +1.01 | +$708 | +3.8% | +$393 |
| Game spread | 526 | 210 | +0.84 | +0.68 | +1.01 | +$466 | +3.1% | +$267 |
| Game total | 952 | 305 | +0.72 | +0.65 | +1.07 | -$2,254 | -10.3% | +$322 |
| Period lines | 446 | 184 | +0.92 | +0.75 | +1.04 | +$381 | +2.8% | +$255 |
| Team totals | 320 | 164 | +0.66 | +0.72 | +0.68 | +$397 | +6.1% | +$87 |
| Player props (logged, not tested) | 1,461 | 226 | +0.75 | +0.73 | +0.91 | -$775 | -3.1% | +$399 |

- The close edge and next-reading marks are positive in every group. Game totals settled $2,576 under what their close edge implies on
  $21,902 filled: that is the registered bar 3 (settled not worse than the close by more than 2 standard errors) and it may fail there.
  New registered diagnostic (1 trial): per sport, game-total fills, settled minus close-expected per game; if it is under -2 standard errors
  in 2 or more sports, treat Pinnacle's total close as not a valid mark for Novig totals and keep totals out of any pilot.
- If GO: a live pilot is Sean's money decision; registered caps stay ($100 quotes, $300 a game, $2,500 open), failing groups excluded.

## 4. The teardown: what is wrong or missing

1. **The maker study window is Aug 3 to Nov 11 (101 days), not "Aug 3 to Dec 10".** Dec 10 was the build date.
2. **The +2.17% maker ROI is dollar-weighted and leans on whales.** Fills of $10k+ (3,585 of 14M) made +13.18% and carry about 39% of all
   maker profit. At Sean's size: $100 to $1k fills +0.99% (z 3.1, clustered by event); under $100 +1.16%. Plan on about 1%, not 2 to 3%.
3. **It is the average incumbent maker's ROI, not a new entrant's.** Our own registered paper quoter is the right evidence, and it is on
   file: close edge +0.74c, settled -0.4% over 4 weeks. The teardown never cites it, and its registered evaluation was never written up.
4. **The EV cap (gap #2, "high value") barely applies to us.** Our fires are system, sharp and flow signals, mostly priced at or above fair
   at the flag: 364 a week below 0 edge, 150 at 0 to 3%, 5.5 at 3 to 7%, 1.7 at 7%+.
5. **"Sharp moved since open" is not new for us.** bet_log already logs it (`move_at_flag`), and the 11/5 Polymarket re-score found +5.5%
   with the move vs -8.4% against out of sample. What is missing is the test on system and tennis lanes (Spec 1).
6. **Pinnacle limits are already on every fire** (`depth.pinnacle_limit`), not only in loggers. The test is immediate (approach D).
7. **A quote-age gate cannot be judged from our data yet:** bet_log has no quote timestamp; it has to be logged in `place` first.
8. **Fees are missing from their claims.** Kalshi's taker fee (0.07 x p x (1 - p), about 1.75 pts at 50c) eats most of a 3% EV at Kalshi;
   their exchange ROI posts do not say whether fees are netted.
9. **Fill realism is missing.** We log depth at the flag (`novig_qty`, Polymarket depth); they publish edges shown, not fills at size.
10. **Crowding is our risk, not just theirs.** 750+ users with Autopilot on Novig and Kalshi take the same stale quotes our exchange lanes
    need. Approach G measures it.

**Claims we can check with our own data:** (a) maker profit by time to start: yes, done, and the structure holds (last hour +2.99%,
1 to 6h +2.39%, 6 to 24h +1.45%, 24h+ -0.13%), but at about 1% for our size; (b) "Pinnacle down since open" ROI swing: yes, Spec 1;
(c) the bot rule: only an adapted version (approach H); (d) the EV-above-7% stale claim: yes on the game-line archive (inside H);
(e) whether Autopilot volume moved the Novig tape: yes, approach G. **Not checkable with our data:** subscriber counts, promoter ROIs,
the SharpPulse record (it is a page, not our data), their in-play paper record.

## 5. Product: signals plus a self-hosted auto-bet runner

What has to be true for it not to destroy our own edge:
1. **The lanes sold must already pass their own bar.** Today none does: 0 of 106 rules survived the 12/9 sweep's correction, 0 of 22,944
   props cells passed on 12/10, and the best live lane by record (Kalshi NHL flow, +54.44u on 633) sits at z +1.70. "Compete on proof"
   has no proof yet. Start with the free public graded log only.
2. **Capacity per lane is known before a lane is sold:** median fillable depth at the bet-to price vs (subscribers x stake). Our real-money
   bets go mostly to Novig, Polymarket and Kalshi, where books are thin.
3. **Sean's own fills come first or his lanes stay private.** Selling a lane he also bets is a disclosure issue; sell delayed or separate lanes.
4. **Every signal is hashed before the start.** Per-day pick files with sha256 exist on `lane-card-1209` (not merged).
5. **User keys never touch Sean's machines;** the runner is local; check each exchange's API terms on third-party automation first.
6. **Grade subscribers' fills, not shown prices.** The plan's own bar (3 lanes with n >= 300 and CLV CI > 0) is CLV-based; for tails and
   systems the bar is ROI at fills (Sean, Dec 8).

## NOTES FOR SEAN (delete before publishing)

- **Two Novig API private keys are attached in this chat thread** (`novig-api-key-sz31.pem`, `novig-api-key-kirk-tracker.pem`). Rotate
  both. They were not opened for this work.
- Decisions: run Specs 1 to 3 (research only, about 2 days of work); whether a live Novig maker pilot happens if Spec 3 says GO.
- The Novig quoter's registered evaluation (due after 11/26) was never written up; Spec 3 does it.
