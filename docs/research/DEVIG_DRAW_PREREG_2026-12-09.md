# Pre-registration: de-vig method test and Lezana EPL draw / away test, 2026-12-09

Sean, Dec 9 ("implement the takeaways": @PODTerminal via @12Xpert on Shin vs power de-vig; @BettingIsCool on Lezana 2026, the EPL
"fear of the draw" paper), via Kirk. Research only: no tier, cap, size or schedule change. Written and committed BEFORE any score is
computed; the scoring script and its outputs come in a later commit. Inputs are pinned to main `374a481c86`.

## Test 1: de-vig method

Methods (Pinnacle decimal prices o_i, raw implied q_i = 1/o_i, booksum S = sum q_i):
- multiplicative (current): p_i = q_i / S
- additive: p_i = q_i - (S - 1) / n (n outcomes); a row where any p_i <= 0 is scored as multiplicative for every method (counted)
- power: p_i = q_i^k with k solved so that sum p_i = 1 (bisection, |sum - 1| < 1e-12)
- Shin: z solved so that the Shin probabilities p_i = (sqrt(z^2 + 4 (1 - z) q_i^2 / S) - z) / (2 (1 - z)) sum to 1 (bisection on z in [0, 0.4])

Datasets (the same rows for every method):
- PROPS: our live prop markets, NBA player_threes, NHL player_shots_on_goal, NHL player_total_saves. Fair = Pinnacle over / under at the
  same player and line in the T-60 snapshot (data/oddsapi/derivs/<sport>_props_t60m.jsonl.gz), every line where Pinnacle hangs both sides.
  Result = ESPN box score (data/boxscores/<sport>.jsonl.gz, matched as sharp/props_test.py does); pushes and players with no box line dropped.
  The scored probability is the UNDER (our side). Close = Pinnacle over / under at the same player and line in the T-10 snapshot
  (data/oddsapi/derivs/<sport>_props.jsonl.gz); rows without it are left out of the close score only.
- SOCCER: EPL 1X2 (home / draw / away), every game from 2021-08-01 with Pinnacle h2h in the stored Odds API history
  (data/oddsapi/compact/soccer.jsonl.gz). Fair = the Pinnacle snapshot nearest 6 h before the start among those 3 to 24 h before; close =
  the last Pinnacle snapshot before the start. Result = ESPN final (data/state/hist_schedule.json 'epl'), matched on the two teams
  (data/state/espn_teams.json names) and a start within 36 h.

Scores, per row: log loss (natural log) and Brier vs the result (3-way: sum over outcomes); mean absolute error vs the close target.
Close target = the mean of the four methods' de-vigged close probabilities (method-neutral; using one method's own close would favour it).

Decision (bar fixed now):
- Primary score = log loss. For each method m and dataset, the paired per-row difference d = logloss(m) - logloss(multiplicative);
  95% CI by bootstrap over games (2,000 resamples, seed 1209).
- A method BEATS multiplicative on a dataset when that CI's upper bound is below 0.
- SWITCH only if one method beats multiplicative on BOTH props and soccer. Otherwise keep multiplicative. Brier and close MAE are reported,
  not used for the call.
- Flag flips (no live change; Sean decides): for the winner, or if none for the method with the lowest props log loss (labelled
  information only), count the live props flags (data/state/props_paper.jsonl, threes / SOG / saves unders) whose EV at the flag
  (fair x book price - 1, rule 2%; threes 4%) changes side of its threshold when the fair is re-computed from the logged Pinnacle over /
  under at the flag.
- Trials: 3 methods x 2 datasets = 6.

## Test 2: Lezana EPL draw / away

- Games: the SOCCER rows above (EPL, 2021-08-01 on), each with a result.
- Price we could fill: exchanges (Novig, Kalshi, ProphetX) have no history before 2026 in the repo, so the best of DraftKings, FanDuel and
  Caesars (williamhill_us) h2h at the last snapshot before the start (books: no fee). A game with no US book price for an outcome is left
  out for that outcome (counted). Labelled as such in the table.
- Bets: every game, each outcome type (home win, draw, away win) bet flat 1u risk at that price. ROI = mean return; 95% CI by bootstrap
  over games (2,000, seed 1209). Also "underpriced vs the Pinnacle close": mean(result - Pinnacle no-vig close probability, multiplicative)
  per outcome type with a 95% CI.
- Bar to open a paper lane: n >= 300 bets for that outcome type AND the ROI 95% CI lower bound > 0 at the fill price. Otherwise no lane.
- Interaction: soccer sharp-A flags (data/state/bet_log.json, src sharp, cat 'sharp A', sport soccer, graded, not excluded; price = our cost)
  grouped by the outcome the flag backs: home win, away win, draw, 'not to win' (No on a team), other markets. ROI by group with a 95% CI
  (bootstrap over games), and the difference ROI(draw + away) - ROI(home) with a 95% CI. It skews to draws / away only if that difference's
  CI is above 0.
- Trials: 3 outcome types + 1 interaction = 4.

## Trial count

10 new trials (6 + 4), added to docs/research/TRIAL_REGISTRY.md in this same commit.
