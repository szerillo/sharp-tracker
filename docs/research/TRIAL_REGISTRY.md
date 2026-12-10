# Trial registry (multiple-testing count)

Every scored hypothesis adds its trials here. Started 12/9 (Kirk asked for the count to be kept in one place); earlier rounds are
entered from their own reports, with where each number comes from. A bar quoted as "N trials" uses that round's own count.

| Date | Round | Where | Trials | Running total |
|---|---|---|---|---|
| 2026-12-08 | Tier recheck (stricter bar) | commit 2e6e81b322 | 257 | 257 |
| 2026-12-09 | Tail slippage / lane rules | branch tail-slippage-1209 @ cd913a1974 (bar quoted at 579 trials, cumulative) | 322 | 579 |
| 2026-12-09 | Edge hunt (derivatives, props, signals) | branch edge-hunt-1209 @ b4b9ca55a0 | 1,158 | 1,737 |
| 2026-12-09 | Plateau grids, props + soccer | branch plateau-1209 @ 2352bf7953 (49 + 36 settings) | 85 | 1,822 |
| 2026-12-09 | Full rule sweep | branch rule-sweep-1209 @ 743965df6a (106 rule x sport rows) | 106 | 1,928 |
| 2026-12-09 | De-vig method (prereg) | docs/research/DEVIG_DRAW_PREREG_2026-12-09.md | 6 | 1,934 |
| 2026-12-09 | Lezana EPL draw / away + sharp-A interaction (prereg) | docs/research/DEVIG_DRAW_PREREG_2026-12-09.md | 4 | 1,938 |

Not counted (no new hypothesis scored): replays, reruns, plumbing fixes, the props sizing stake math (its bars are in its own prereg).
The rule sweep's 19 plateau grids (755 settings) are robustness checks inside its 106 trials, not added again.
