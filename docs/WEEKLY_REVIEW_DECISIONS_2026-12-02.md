# Weekly review: decisions on the remaining items (12/2/2026, evening)

Sean (via Kirk): never KILL; demote to paper instead. Judge on the full sample plus the backtest or holdout where one exists, never on the
last 7 days alone (now a standing rule: docs/checkpoint_rules_2026-11-02.md, 12/2 amendment). Supersedes the KILL calls in
docs/WEEKLY_RERANK_2026-12-02.md.

Numbers: data/state/bet_log.json built 2026-12-02T23:57Z; every flag of the rule (status bet, held, paper, pass; dropped left out); flat
0.25u; fee-inclusive (Novig 0.03 x p(1-p) from 12/1, Polymarket 0.11 x p(1-p) per contract, ProphetX 1% of winnings); p = chance of a
result this bad at break-even after fees; 90% range = bootstrap. Script: sharp/research/weekly_rerank.py.

The bar used for "the full sample supports paper": the 11/24 retire line read as the demote line (50+ graded at 5% or less with both
halves negative, or 25+ at 1% or less), or, for a rule with no backtest that already sits on paper, an all-time ROI below zero with a 90%
range below zero. A Bet Labs backtest outweighs a short live sample unless the live sample reaches the line.

| Item | n (all-time) | Record | Units, ROI (90% range) | p | Halves | Backtest / holdout | Status before | Decision |
|---|---|---|---|---|---|---|---|---|
| A. stale_book, all sports | 119 | 48-71 | -3.77u, -12.4% (-28.8 to +4.1) | 0.12 | -15.4% / -9.5% | Odds API 2020-26 at 2%+: -2.7% on 1,575; our 10/29-11/6 tape +15.8% on 71 | paper-only | **Paper-only confirmed.** No code change. Note: 109 of the 119 rows are from the last 7 days; the backtest is what supports paper. |
| B. NBA sharp watch | 66 | 26-40 | -6.54u, -26.2% (-44.9 to -7.0) | 0.031 | -34.7% / -15.6% | none | paper since 11/10 | **Paper confirmed.** Meets the demote line. No code change. |
| C. NBA big money watch | 226 | 99-127 | -10.19u, -14.8% (-25.5 to -3.4) | 0.014 | -19.0% / -10.4% | none (all sports 908, -6.4%, p 0.023) | paper (watch) | **Paper confirmed.** Meets the demote line. No code change. |
| D. Sharp A NHL "top-200 also top-50" | 56 | 22-34 | -4.85u, -28.6% (-48.3 to -8.5) | 0.035 | -49.4% / -7.9% | none | paper since 11/10 | **Paper confirmed.** Meets the demote line. No code change. |
| E. Sharp A NFL "top-200 also top-50" | 33 | 7-26 | -4.25u, -47.2% (-79.2 to -11.8) | 0.051 | -90.6% / -9.0% | none | paper since 11/10 | **Paper confirmed** (ROI and 90% range below zero; short of the 50-flag line). No code change. |
| F. cfb_road_dog_low_total | 36 | 14-22 | -2.42u, -25.2% (-52.0 to +1.7) | 0.047 | -3.5% / -46.5% | Bet Labs 527-381, +12.0% (p 0.0001); before 2021 +14.6%; since 2021 +6.0% (p 0.151) | tier B live | **Not demoted: sample too small to tell.** 36 live flags vs 908 backtest bets, short of the demote line. Stays B. Re-read at 50 graded. |

Items A to E were already paper on the board (sharp flags outside soccer A/B and NBA B carry no units since 11/10; watch and stale-book
rows are paper by category). Their live 'bet' rows were all flagged before 11/10. Each item has a test in tests/test_weekly_review_1202.py
that pins the paper (or, for F, live) status, and a dated line in docs/validation/TIER_RULES.md.

nba_momentum (from series A): back in RULES at tier P, firing on paper again and on the board's paper list; its record keeps growing.
