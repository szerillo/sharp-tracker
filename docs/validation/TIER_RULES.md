# Sizing tiers for validated systems (board_r10 follow-up)

Written 11/18/2026 at Sean's request, to replace the keep / watch / paper only / retire verdicts with tiers he can size from. Committed
before the re-scoring script was run. Honest limit: the inputs (walk-forward results, p-values, the live record) were already visible from
the first audit and Kirk's pull, so this is not blind the way VALIDATION_PLAN.md was. The thresholds below were written once and are not
tuned afterwards; any later change is dated at the bottom with its reason. Recommendations only: no tier in the tool is changed by this.

## Inputs per system (all from sharp/validate_systems.py and sharp/validate_followup.py)

- Walk-forward (WF): every season from the third on, bet blind with the variant fitted on earlier seasons only. ROI, N, and its gate 4
  permutation p (p_wf). This is the main evidence, because the variant is never chosen on the seasons it is scored on.
- Search-adjusted p (p_grid, gate 2) and plain single-filter p (p_single), in-sample.
- Live record: data/state/fills.jsonl, graded fills for the rule's tag (paper prefix ignored), voids excluded, per unit risked at the
  filled price.
- Combined estimate: a normal (precision-weighted) update. Prior = WF ROI with standard error sd / sqrt(N_wf), sd = the per-bet profit
  standard deviation in the walk-forward bets. Live = live ROI with standard error sd / sqrt(N_live), using the same sd (a live sample
  this small cannot estimate its own spread). Output: combined ROI, its standard error, and P(true ROI > 0).

## Tiers

- **Tier A, real money, full size.** All of: p_wf < 0.01; WF N >= 100; WF ROI >= +5%; combined P(ROI > 0) >= 0.975; p_grid < 0.20 or
  a live record of 50+ bets with ROI > 0; and no live collapse (not 20+ live bets at ROI <= -10%).
  Why p_grid still counts here: Sean built most screens while able to see every season, holdout included, so the walk-forward does
  not fully remove the search. A weak search-adjusted bar (0.20, not 0.05) or a real forward record covers that gap.
- **Tier B, real money, reduced size (half of Tier A).** Not Tier A, and all of: combined P(ROI > 0) >= 0.90; WF N >= 60; WF ROI > 0;
  p_wf < 0.05 or p_single < 0.05; no live collapse.
- **Tier C, paper.** Everything else. Logged and graded, no money.
- **Retire flag (Sean decides).** Combined ROI <= 0 and the live record is not winning (live units <= 0, or no live bets). A system
  that is winning live is never flagged on the historical test alone; it stays Tier C at worst.
- Systems with no replayable history (insufficient data) can reach Tier C only, whatever the live record, until a replay exists.

## Why these numbers

- P(ROI > 0) of 0.975 and 0.90 are the one-sided 2-sigma and 1.3-sigma points; full size needs the stronger one.
- WF N of 100 and 60: below about 60 blind bets at -110 the standard error of ROI is above 12 points, wider than any edge here.
- +5% WF ROI for full size: below that, ordinary price variation between shops and the close eats most of the edge.

## Version 2 (11/18/2026, after Sean's pushback): full backtest as the primary evidence

Written before re-scoring. Supersedes the tiers above; version 1 is kept for the record. Recommendations only, and nothing is retired.

Primary evidence: the Bet Labs record on Sean's saved screen as Bet Labs reports it at its own prices. Source from 11/19: data/betlabs/records.json
(sharp/betlabs_records.py; all-time record, per-season splits, record since saved, refreshed with the Bet Labs pull; history in records_history.jsonl).
Eras: seasons starting 2020 or earlier vs 2021 on, summed from its per-season splits. Before 11/19: data/research/betlabs_windows.json (pulled 11/6;
all years from 2003, 2003 to Feb 2021, Mar 2021 on). Significance is a one-sided z-test of ROI, with each window's per-bet spread worked out from
its own W-L and ROI (the average payout implied by them).

- **Tier A, full size.** Bet Labs all-time N >= 300 and p < 0.01; both eras (2003 to Feb 2021, Mar 2021 on) positive; the Mar 2021 on era p < 0.10.
- **Tier B, reduced size.** Not A, and: all-time p < 0.05 with both eras positive.
- **Tier C, paper.** Everything else, including any system whose edge exists only from 2020 on in Bet Labs (2003 to Feb 2021 negative or flat).

Overfitting checks (each moves a system down at most one tier, and each is written as one plain sentence in PUSHBACK.md):

1. Our own rebuild, on the same kind of data, shows no edge: in-sample ROI <= 0 and blind walk-forward ROI <= 0. If our rebuild used a different
   data source than Bet Labs (Open-Meteo instead of Bet Labs' wind, a US-book or Pinnacle 1H line, a different filter definition), it does not move
   the tier; it is flagged as "our rebuild may be the weak part".
2. The tool's live filter differs from the saved screen it is tested on ("different filters" in the 11/18 inventory): flagged, no move.

Not used: the live paper record (only as a tiebreak between two otherwise equal systems; none needed it), and the search-adjusted p, since the
variants Sean tried are not recorded anywhere. The plain single-filter p is shown instead.

## Changes

- 11/18/2026: written.
- 11/18/2026, later: version 2 added after Sean's pushback (full Bet Labs backtest as primary evidence).
- 11/19/2026: primary evidence source moved to data/betlabs/records.json (Sean's saved screens' full backtests, logged on every Bet Labs pull). Thresholds unchanged.
- 11/19/2026: nfl_home_dog_7510 moved from Tier B to Tier C on the board (Sean approved the PUSHBACK.md re-score: 0-3 since saved, all-time 119-87, p 0.071). Still bettable at 0.25u.
- 11/25/2026 (Sean via Kirk): version 2 applied, unchanged, to all 32 saved Tested:/Tracked: screens, not only the 17 scored on 11/18-19 (PUSHBACK.md section 5, sharp/validate_all_screens.py). To real money at 0.25u for games from 2026-11-26 00:30Z: bounce15_1h (paper to B), nhl_pl_fav_gap (paper to A), nhl_pl_fav_strong_opp (paper to A), nhl_pl_dog_bigml (C to A), nba_1h_under_hot_over (C to B), cfb_road_dog_low_total (C to B), cbb_under_good_over_drop (paper to B), cfb_road_streak_dog (paper to B). The tool splits nba_under_good_home_over_small and wind1014_cold follow their passing screens (tier A). Failures stay paper or tier C; nothing retired. Check 1 is applied only where a blind walk-forward of ours exists.
- 11/25/2026: vrest8_1h and mnf_1h match Bet Labs' Dome Closed flag for SoFi (counted as open); other roofed venues stay excluded.
- 11/27/2026 (Sean approved via Kirk, td_cbb_list_only): cbb_under_good_over_drop (screen 1792184) bets only games that a fresh Bet Labs pull (within 16 hours) lists on the screen. A game Bet Labs doesn't list, or any game when no fresh pull exists, is never bet; if our own reading of the filters passes, it shows as a `cbb_labs_gap` flag. Reason: Bet Labs' own picks return +4.0% at Pinnacle's close (502 games, 2020-26), while the tool's own version of the filters picked mostly other games (474 at -6.0%, 172 on Bet Labs' list). See docs/validation/betlabs_mismatch_2026-11-26.md. Tier stays B at 0.25u; thresholds unchanged. This is stricter than cfb_road_streak_dog, which bets its own trigger unless a fresh list leaves the game out (docs/drafts/cbb_labs_gate_2026-11-27.md).
- 12/2/2026 (Sean approved via Kirk, after docs/WEEKLY_RERANK_2026-12-02.md): cfb_q1_under_curve System A -> paper (sharp/curve_live.py tier P). 23-32, -2.47u flat on 55 flags (board units -4.1). Earlier fires keep their logged tier; new fires log as paper. Tests: tests/test_tier_changes_1202.py.
- 12/2/2026 (Sean via Kirk): nhl_p3_under_curve confirmed paper only (tier P since 11/24; last live bet started 11/20, none since). 14-28-14, -4.34u flat on 56. No code change needed; pinned by tests/test_tier_changes_1202.py.
- 12/2/2026 (Sean via Kirk): nba_momentum dropped from the board and the paper list (sharp/bet_log.py RETIRED; index.html hides retired rows from Paper rules). Its 58 graded rows (18-40, -6.18u) stay in bet_log.json with a `retired` note. It has not fired since it left RULES on 11/9; its evidence entry no longer carries the stale 11/18 tier C. The re-rank showed no reason to keep it.
- 12/2/2026 (Sean via Kirk): all tennis auto-betting paused. Matches starting from 2026-12-02T16:30Z log as paper (sharp/bet_log.py TENNIS_PAUSED_FROM); the board shows tennis_serve_dog as paper, not bet (index.html TENNIS_PAUSED). Reason: the serve-dog sample is mostly Challenger / non-tour matches (WEEKLY_RERANK_2026-12-02.md section 5). Resume = set TENNIS_PAUSED_FROM to None and TENNIS_PAUSED to false, on Sean's word.
- 12/2/2026 evening (Sean via Kirk), supersedes the nba_momentum line above: nothing is killed. nba_momentum is back in RULES at tier P (paper) and fires again, and it stays on the board's paper list; the `retired` tag and the paper-list filter are removed. Its 58 graded rows (18-40, -6.18u) were never deleted. Tests: tests/test_tier_changes_1202.py test_nba_momentum_on_paper.
- 12/2/2026 evening (Sean via Kirk): docs/checkpoint_rules_2026-11-02.md amended: the weekly review recommends KEEP / DEMOTE TO PAPER / PROMOTE only (no KILL; the retire line becomes the demote-to-paper line), and decisions use the full sample plus backtest/holdout; one week is context, never the deciding number. Test: tests/test_weekly_review_1202.py.
- 12/2/2026 evening (Sean via Kirk), weekly-review item A: stale_book (all sports) confirmed paper-only. Full sample 119 paper rows, 48-71, -3.77u, -12.4% fee-inclusive (90% range -28.8 to +4.1), both halves negative; 109 of the 119 are from the last 7 days. Backtest (Odds API 2020-26, 2%+): -2.7% on 1,575. It was already paper-only (cat paper P, board shows no units); no code change. Test: tests/test_weekly_review_1202.py test_A.
- 12/2/2026 evening (Sean via Kirk), weekly-review item B: NBA sharp watch flags confirmed paper. Full sample 66 flags, 26-40, -6.54u, -26.2% (90% range -44.9 to -7.0), p 0.031 at break-even, both halves negative; no backtest. Already paper since 11/10 (sharp flags carry no units outside soccer A/B and NBA B); no code change. Test: test_B.
- 12/2/2026 evening (Sean via Kirk), weekly-review item C: NBA big money watch flag confirmed paper. Full sample 226 NBA flags, 99-127, -10.19u, -14.8% (90% range -25.5 to -3.4), p 0.014, both halves negative (all sports: 908, -6.4%, p 0.023); no backtest. Watch flags have always been paper; no code change. Test: test_C.
- 12/2/2026 evening (Sean via Kirk), weekly-review item D: Sharp A NHL "top-200 also top-50" confirmed paper. Full sample 56 flags, 22-34, -4.85u net, -28.6% (90% range -48.3 to -8.5), p 0.035, both halves negative (meets the 11/24 retire line, now the demote-to-paper line); no backtest. Already paper since 11/10 (its 3 bets were flagged before 11/10); no code change. Test: test_D.
- 12/2/2026 evening (Sean via Kirk), weekly-review item E: Sharp A NFL "top-200 also top-50" confirmed paper. Full sample 33 flags, 7-26, -4.25u net, -47.2% (90% range -79.2 to -11.8), p 0.051, both halves negative (REVIEW line; n under 50); no backtest. Already paper since 11/10 (its 5 bets were flagged before 11/10); no code change. Test: test_E.
- 12/2/2026 evening (Sean via Kirk), weekly-review item F: cfb_road_dog_low_total NOT demoted; stays tier B live. Full sample 36 flags, 14-22, -2.42u, -25.2% (90% range -52.0 to +1.7), p 0.047, halves -3.5% / -46.5%, against a Bet Labs backtest of 527-381, +12.0% (p 0.0001; before 2021 +14.6%, since 2021 +6.0%, p 0.151). 36 live flags are too small to overturn 908 backtest bets and it is short of the demote line (50+ at 5% or 25+ at 1%). Re-read at 50 graded. Test: test_F.
- 12/17/2026 (Sean via Kirk, research/process/ASSISTS_PASSTD_DIVE_2026-12-17.md): prop-lane promotion bars read "closing value > 0" on moved Pinnacle closes only (sharp/promotion_bar.closing_value: close no-vig differs from the flag-time fair, or the line moved; 15+ moved rows or it does not pass; unchanged closes counted, never averaged). nhl_assists_gap (paper) is promoted only on: paper ROI > 0 on 150+ new one-look rows flagged from 12/18 ET, wins above the power no-vig fair, and moved-close closing value > 0. No tier changed. Tests: tests/test_promotion_bar_1217.py.
- 12/19/2026 ~11 PM ET (Sean approved; workspace research/process/SPLIT_HUNT_2026-12-19.md + BACKTEST_BETTABLE_ONLY_2026-12-19.md; details docs/research/LANE_CHANGES_1219.md; code sharp/lane_tiers.py section 20). From midnight ET 12/20: nhl_sog_under_gap -> PAPER (whole history leaves the record); nhl_assists_gap bets forwards only, never on the 2nd night of a back-to-back (skipped rows paper as nhl_assists_gap_cut_paper; record re-scored by the rule over its whole history; stop note, doc only: move to paper if real money is worse than 2-10 under the new rule); nba_reb_under_star_home_or_dog bets only lines all 3 of DK/FD/Caesars post (others paper as nba_reb_under_star_home_or_dog_thin_paper; record re-scored). New paper lanes: nba_ast_under_playoffs, nba_pts_under_ot_last. Paper tags: travel_1000 on dog-B2B threes rows, opp_allows_lot on threes-gap tag rows. Tests: tests/test_lanes_split_1219.py.
