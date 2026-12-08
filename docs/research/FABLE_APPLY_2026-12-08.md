# fable-apply-1208: the reversible parts of the 12/8 review, ready to merge

Branch `fable-apply-1208`, off `research-fable-1208` (814b3f4963). Code commit 03b2f5debd; outputs in the commit after it.

**Not done here:** nothing was merged, deployed or scheduled, and no tier, size, limit, auto-bet or secret was touched.
**Sean decides separately on:** the props fix, the NTFY secret, the demotion rule, the latch policy, props at 2 minutes, and Pacers ML.

## The five items

1. **Close source.**
   - `bet_log.close_source()` labels every no-vig close as `pinnacle`, `novig_mid`, `kalshi` or `other`, read from Tape.novig_pin's source.
   - On the 12/8 18:02Z build: 4,860 Pinnacle closes and 3,347 Novig mids.
   - Research scripts now read Pinnacle closes only by default (`sharp/research/closes.py`). Pass `--all-closes` for every close.
   - This applies to `joint_signals.py`, `tier_recheck.py` and `fable_review.py`.
   - `tier_recheck.py --all-closes` reproduces the committed 12/8 table byte for byte. The 12/5 and 12/8 re-run commands now say `--all-closes`.
2. **Tag sources.**
   - The board label stays "sharp flag against".
   - `sharp_against_src` lists which source sits behind it.
   - On the 12/8 18:02Z build: 508 rows have accounts only, 5 have a flag only, and 272 have both.
3. **Bet latch (report only).**
   - `bet_log.py` calls `bet_latch.report()` after `board_status`. It writes `data/state/bet_latch.jsonl` (append-only, merged row by row) and `data/state/bet_flips.json`, plus one count line in the build log.
   - `signals.yml` commits the two files, so the latch persists between runs.
   - It never changes a row (tested).
   - Replaying the 22 snapshots (fixture `tests/fixtures/latch_replay_1208.json.gz`) finds exactly the 10 known flips: 3 held, 3 paper, 4 pass, Pacers ML included.
   - Negative case: with Pacers kept as a bet, it finds 9.
4. **Alert-secret guard.** Every job that sends phone alerts now ends with an `alert secret guard` step (`if: always()`) that fails red when `NTFY_TOPIC` is empty:
   - `pages.yml/check`, `prices_fast.yml/fast`, `props.yml/props`, `signals.yml/signals`, `tests.yml/unit`, `tracker.yml/grade`.
   - `python3 sharp/alert_guard.py list` prints the list.
   - **If the secret is still empty when this merges, all six jobs turn red on every run until it is set.** That is the point of the guard.
5. **Latency measurement.**
   - `sharp/research/build_latency.py` reads every step's start and end from the Actions run history (100 successful runs per workflow) and prints p50 / p95.
   - No schedule changed.

## Replay diff (the live board and live-money rows did not change)

- **Script:** `sharp/research/replay_diff.py`. It runs bet_log's own row logic from both refs on the same snapshot: tag_bets, then the held flags, then board_status. NOW is set to the snapshot's build time.
- **Comparison:** every field of every row, except the two new fields.

| Snapshot | Built | Rows | Live-money rows | Diffs (live-money) | Replay equals the published board fields |
|---|---|---|---|---|---|
| 3c0197ae28 | 2026-12-07T04:43:46Z | 9,141 | 698 | 0 (0) | 9,141 / 9,141 |
| 7e2a9ff81d | 2026-12-07T16:54:30Z | 9,178 | 703 | 0 (0) | 9,178 / 9,178 |
| c525a9aa57 | 2026-12-08T04:47:04Z | 9,290 | 708 | 0 (0) | 9,290 / 9,290 |
| 5bd420cc7f | 2026-12-08T06:41:53Z | 9,302 | 708 | 0 (0) | 9,301 / 9,302 |
| 286456682d | 2026-12-08T18:02:09Z | 9,388 | 712 | 0 (0) | 9,388 / 9,388 |

- **`index.html`** is unchanged between the two refs, so the page renders the same data the same way.
- **Negative control:** the code before the 12/6 tag change (6d996ceeea) against research-fable-1208, on 5bd420cc7f, gives 1,297 diffs (187 on live-money rows). The harness does catch a real change.
- **Outside check (for Kirk, from a clean clone):**

      git clone --filter=blob:none https://github.com/szerillo/sharp-tracker.git && cd sharp-tracker && git checkout fable-apply-1208
      python3 sharp/research/replay_diff.py origin/research-fable-1208 03b2f5debd out.json 3c0197ae28 7e2a9ff81d c525a9aa57 5bd420cc7f 286456682d
      # exits 0 when every diff is 0

## Latency: where the build time goes

The bet log is built in `signals.yml`. The `fast` runs are on-demand.

### pages.yml / deploy

100 successful runs, 2026-12-08T02:59:32Z to 2026-12-08T17:49:41Z. Queue wait p50 2.83 / p95 6.78 min; job p50 6.92 / p95 8.8 min; spacing between runs p50 8.93 / p95 14.55 min.

| Step | Runs | p50 min | p95 min | Mean min |
|---|---|---|---|---|
| debounce (4 minutes since the last successful publish) | 100 | 3.9 | 3.92 | 3.44 |
| Run actions/checkout@v4 | 100 | 2.5 | 3.85 | 2.55 |
| let the artifact register | 100 | 0.33 | 0.35 | 0.33 |
| Run actions/deploy-pages@v4 | 102 | 0.12 | 0.68 | 0.19 |
| Run actions/upload-pages-artifact@v3 | 100 | 0.05 | 0.07 | 0.05 |
| Set up job | 100 | 0.03 | 0.07 | 0.03 |
| Run actions/configure-pages@v5 | 100 | 0.02 | 0.02 | 0.01 |
| check the page script parses before publishing (a syntax error blanks the whole board) | 100 | 0.0 | 0.05 | 0.01 |
| assemble site | 100 | 0.0 | 0.02 | 0.0 |
| Post Run actions/checkout@v4 | 100 | 0.0 | 0.02 | 0.0 |
| Complete job | 100 | 0.0 | 0.02 | 0.0 |

### pages.yml / check

100 successful runs, 2026-12-08T02:59:32Z to 2026-12-08T17:49:41Z. Queue wait p50 9.82 / p95 14.37 min; job p50 1.45 / p95 2.02 min; spacing between runs p50 8.93 / p95 14.55 min.

| Step | Runs | p50 min | p95 min | Mean min |
|---|---|---|---|---|
| board check (every sized open bet visible on the live page) | 100 | 0.95 | 0.97 | 0.96 |
| install the browser | 100 | 0.32 | 0.85 | 0.49 |
| Run actions/setup-node@v4 | 100 | 0.07 | 0.08 | 0.06 |
| Run actions/checkout@v4 | 100 | 0.03 | 0.08 | 0.03 |
| Set up job | 100 | 0.02 | 0.05 | 0.01 |
| log Grade C sharp rows (sharp accounts plus money or a price move, no flag) for the bet tracker | 100 | 0.0 | 0.02 | 0.01 |
| Post Run actions/setup-node@v4 | 100 | 0.0 | 0.02 | 0.0 |
| Post Run actions/checkout@v4 | 100 | 0.0 | 0.02 | 0.0 |
| Complete job | 100 | 0.0 | 0.0 | 0.0 |

### signals.yml / signals

100 successful runs, 2026-12-07T08:34:51Z to 2026-12-08T17:40:18Z. Queue wait p50 1.95 / p95 10.05 min; job p50 15.4 / p95 17.92 min; spacing between runs p50 20.37 / p95 30.5 min.

| Step | Runs | p50 min | p95 min | Mean min |
|---|---|---|---|---|
| Run actions/checkout@v4 | 100 | 4.02 | 5.22 | 4.17 |
| offers to rest (Kalshi and Novig sides whose best bid is 3c+ under Pinnacle's fair; paper, 11/10) | 100 | 3.6 | 4.23 | 3.5 |
| exchange money split, tape check, tennis, MMA steam and the late pass, in parallel | 100 | 3.35 | 4.13 | 3.3 |
| parlay prices against their legs (two- and three-leg Kalshi parlays off the trade feed; paper, 11/10) | 100 | 1.73 | 2.48 | 1.75 |
| bet tracker | 100 | 1.25 | 1.65 | 1.23 |
| board audit (open bets on the board, freshness, duplicates, feeds; red banner + phone alert on a new failure) | 100 | 0.2 | 0.97 | 0.37 |
| commit | 100 | 0.33 | 0.68 | 0.37 |
| stale-book paper lean (a bettable venue 2%+ better than Pinnacle's fair right after Pinnacle moved toward the side; 11/6) | 100 | 0.18 | 0.33 | 0.2 |
| Run pip install -q numpy pandas | 100 | 0.18 | 0.22 | 0.18 |
| read the latest system-bet files from main (owned by the tracker job; this checkout may predate its last commit) | 100 | 0.02 | 0.05 | 0.02 |
| Set up job | 100 | 0.02 | 0.05 | 0.01 |
| women's college basketball spreads, two paper rules (dogs +7 to +10, follow a 1+ point move; one Odds API credit a pull, every 18 minutes at most; 11/10) | 100 | 0.0 | 0.02 | 0.01 |

### tracker.yml / grade

100 successful runs, 2026-12-01T02:41:07Z to 2026-12-08T16:44:16Z. Queue wait p50 0.07 / p95 0.65 min; job p50 29.53 / p95 37.62 min; spacing between runs p50 61.02 / p95 633.68 min.

| Step | Runs | p50 min | p95 min | Mean min |
|---|---|---|---|---|
| Run python3 sharp/export.py | 100 | 5.92 | 8.83 | 6.03 |
| price database from the last 4 days of ticks (the full 10-day build took 27 min) | 100 | 5.75 | 7.92 | 5.78 |
| Run python3 sharp/weights_fit.py | 100 | 3.32 | 4.85 | 3.31 |
| Run python3 sharp/grade.py | 100 | 3.0 | 3.93 | 3.05 |
| systems engine (pre-registered rules -> paper fills) | 100 | 2.88 | 4.05 | 2.93 |
| Run actions/checkout@v4 | 100 | 2.6 | 4.15 | 2.79 |
| move-based sharp signals (Pinnacle steam, exchange lead, juice, timing, limits) on the tick log | 100 | 0.98 | 1.22 | 0.98 |
| season logs (ESPN scores + DK close) for the systems engine | 100 | 0.92 | 1.58 | 0.95 |
| Novig settled-market history -> catalog (needs NOVIG_* secrets; skips without them) | 100 | 0.53 | 0.68 | 0.55 |
| commit | 100 | 0.53 | 1.35 | 0.54 |
| Novig public tape (new days only; publishes after midnight ET) | 100 | 0.48 | 0.72 | 0.5 |
| import real fills from the exchanges (Novig / Kalshi keys; skips without them) | 100 | 0.5 | 0.58 | 0.5 |


**The two speedups that save the most.** Both are proposals; nothing is changed here.

1. **Build the bet tracker before the paper side feeds in the signals job.**
   - Two paper side feeds run before the bet tracker: "offers to rest" (p50 3.6 min) and "parlay prices" (p50 1.73 min).
   - Moving them after the tracker, or into their own job, gets bet_log.json committed about 5.3 minutes sooner every run.
   - Runs start back to back, 20.4 minutes apart at the median, so the spacing should fall toward about 15 minutes. That meets the 15-minute rule.
2. **Narrow the signals checkout.**
   - The checkout takes 4.0 min at p50 (5.2 at p95). It pulls all of `data/` except `data/oddsapi/`, from a 53 GB repository.
   - Checking out only the paths the job reads, the way the props job does, should save about 2 to 3 minutes a run.
   - This needs a measured path list first.

## Shadow report: the proposed CLV demotion rule, today

Report only; no tier file is read or written. The rule needs 50 or more real-money bets with a Pinnacle close, CLV t of -3 or lower, and flat ROI at or below 0.

bet_log built 2026-12-08T18:02:09Z; closes: pinnacle only. Rule: 50+ real-money bets with a close, CLV t <= -3.0, flat ROI <= 0.

| Lane / rule | n | Record | Flat ROI | n with close | CLV pts (t) | Shadow verdict | Same read, other close set |
|---|---|---|---|---|---|---|---|
| tennis | 112 | 57-55 | -7.5% | 107 | -1.78 (-7.03) | DEMOTE (shadow) | 108 closes, CLV t -6.99: DEMOTE (shadow) |
| sharp A / soccer | 79 | 36-43 | -7.2% | 56 | -0.92 (-2.51) | approaching | 73 closes, CLV t -2.66: approaching |
| system / xch_homedog_fade | 73 | 52-21 | +0.6% | 71 | -0.88 (-6.85) | approaching | 73 closes, CLV t -6.64: approaching |
| props / nhl_prop_under_gap | 50 | 28-22 | +17.1% | 0 |  | keep | 0 closes, CLV t None: keep |
| curve / cfb_q1_under_curve | 44 | 20-24 | -10.7% | 0 |  | keep | 0 closes, CLV t None: keep |
| props / nba_threes_under_gap | 34 | 20-14 | +19.2% | 0 |  | keep | 0 closes, CLV t None: keep |
| sharp A / cfb | 17 | 8-9 | -12.5% | 2 | -2.42 (None) | keep | 8 closes, CLV t None: keep |
| curve / cfb_tt_under_curve | 15 | 5-10 | -38.6% | 0 |  | keep | 6 closes, CLV t None: keep |
| sharp B / nba | 15 | 11-4 | +35.8% | 8 | +0.51 (None) | keep | 14 closes, CLV t 0.58: keep |
| curve / nhl_p1_spread_curve | 12 | 7-5 | -8.8% | 11 | -3.96 (-18.61) | keep | 11 closes, CLV t -18.61: keep |
| mma / mma_steam_fav | 7 | 6-1 | +33.8% | 3 | +0.61 (None) | keep | 3 closes, CLV t None: keep |
| sharp A / nfl | 6 | 1-5 | -69.7% | 2 | +0.32 (None) | keep | 5 closes, CLV t None: keep |
| sharp B / cbb | 6 | 4-2 | +29.6% | 1 | -2.57 (None) | keep | 4 closes, CLV t None: keep |
| curve / nhl_p3_under_curve | 5 | 0-5 | -100.0% | 0 |  | keep | 0 closes, CLV t None: keep |
| sharp A / cbb | 5 | 3-2 | +11.8% | 1 | -3.78 (None) | keep | 4 closes, CLV t None: keep |
| sharp watch / nba | 4 | 2-2 | -9.1% | 1 | -1.02 (None) | keep | 4 closes, CLV t None: keep |
| sharp A / nhl | 3 | 0-3 | -100.0% | 3 | +0.33 (None) | keep | 3 closes, CLV t None: keep |
| sharp B / soccer | 3 | 3-0 | +119.4% | 1 | -1.27 (None) | keep | 1 closes, CLV t None: keep |
| curve / cbb_1h_total_curve | 2 | 2-0 | +87.0% | 1 | -2.14 (None) | keep | 2 closes, CLV t None: keep |
| sharp B / cfb | 1 | 1-0 | +117.4% | 0 |  | keep | 1 closes, CLV t None: keep |

- **It moves one lane today: tennis.** Tennis auto-betting has been paused since 12/2.
- **`xch_homedog_fade` does not move.** Its CLV t is -6.85, but its flat 1u ROI at the logged price is +0.6%. The 12/8 review said this rule would demote it, quoting -0.9% ROI at the board's sizing. Under the rule as written, it does not.
- **Soccer sharp A is approaching:** 56 Pinnacle closes, CLV t -2.51.
