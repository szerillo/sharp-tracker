# Props data audit + why the prop lanes were missed (12/9)

Research branch `props-dive-1209`. Nothing here touches tools/betting, LIVE_LANES or props_live.json.
Pass bar for the prop search: `docs/research/PROPS_DIVE_PREREG_1209.md` (committed 9ef41f30af before any cell was scored).
The full search moves to a Fable brief (`tools/claude_push/prompts/td_fable_props_search_1210.txt` in Kirk's workspace).

## Part A: why NHL assists / NBA points unders / NFL pass TDs sat on paper (root cause -> structural fix)

1. **The live scanner never asked for those markets.** `sharp/props_live.py` PLAN pulls only `player_threes` (NBA), `player_total_saves,player_shots_on_goal` (NHL),
   `player_rush_yds,player_anytime_td` (NFL). So no forward rows existed, and a lane with no forward rows can never meet the paper bar.
   Fix: the scanner's market list should come from the lane table (lane_tiers): naming a lane adds its market to the pull the same day.
2. **Unders only, hard-coded.** props_live keeps only the under side (`best = max(... 'under' ...)`). NHL assists' edge is mostly overs (375 of 404 train bets
   in the dive's rows), so it was invisible to the live rule. Fix: side is a lane parameter, not code.
3. **Paper logging started 12/9.** `lane_tiers.PAPER_CANDIDATES` named the three lanes, but nothing logged them until `sharp/props_paper_lanes.py` (12/9).
   Paper status with no logger = no forward record = stuck on paper. Fix: a lane can't be named a candidate without a logger writing rows (test it).
4. **The edge hunt tested pre-summed season cells, not bets.** `edge_hunt_seasons.py` read `props_<sport>.json` cells (W-L by season), held out one
   season, and ran BH across 533 cells. NHL assists and NFL pass TDs never reached the near-miss list. Most of the held-out NFL season was only about 10 weeks.
   Fix: test per bet, with a date split and per-game clustered errors.
5. **The backtest counted one prop several times.** `props_test.py` appends one row per book, so a prop at FD, DK and Caesars counts as 3 bets.
   NBA threes unders "2,551 bets" are ~2,016 unique props at the best book. NHL assists "489" are ~430. n and t were overstated.
   Fix: one bet per prop at the best price we can actually get.
6. **Fee not in the grade.** props_test grades the raw book price. The Novig taker fee (0.03 p(1-p)) is about 1.5-1.9 ROI points on these prices,
   which is the whole edge for NBA points unders (+2.3% raw). Fix: grade net of fee by default.
7. **The archive went stale.** The prop snapshot archive (`oddsapi_derivs.yml --props`) and box scores (`box_scores.yml`) were dispatch-only backfills, last run
   11/6-11/9. NBA/NHL all-market snapshots stop 2026-06-14: they were pulled 11/6, before the 11/8 `recent()` fix that adds this season's games.
   The 2026 MLB season was never pulled. Fix: `.github/workflows/props_archive.yml` (daily, below).
8. **No CLV for most markets.** Early snapshots exist only for NBA threes (T-60/T-180), NHL SOG and saves (T-60), and NFL (T-180 rush and ATD; T-360 all markets from 10/2024).
   So CLV, the co-primary props check, can't be measured for NBA points or NHL assists. Fix: `core60` pull (all Pinnacle-quoted markets at T-60, from 2025-01-01).
9. **Markets we can't grade were silently dropped.** NHL anytime goal (~4,100 games) had no stat mapping in props_test. Also NBA double-double, MLB total bases
   (ESPN box has no doubles/triples), NHL power-play points (no PP split in the box). Fix: map NHL ATG (done in props_dive_build), add a box source with
   2B/3B and PP points, and count ungraded lines in every report.
10. **Markets never pulled:** alternates (alt lines), NBA turnovers and blocks+steals, NHL goals, NFL rush/rec TDs, tackles and sacks. Fix: `extra` pull.
11. **No Pinnacle, no fair.** Pinnacle doesn't quote NBA combos, blocks or steals, NHL blocked shots or PPP, NFL combo yards, or MLB batter hits/runs/RBIs/walks
    (0% two-way below). The gap rule can't see them. Fix: a book-consensus or Circa/BetOnline fair as a second reference (in the Fable brief).
12. **Gap thresholds were hand-picked** (2%, "4%+" bucket) with no plateau check. Fix: a threshold grid plus the plateau bar in the prereg.

## Data status (12/10 00:00 ET)

Odds API credits: 14,970,341 left (props_cycle.jsonl, 12/10 02:33Z).
"Box games covered" = games quoted / box-score games in the same months. "Lines grade" = player lines whose box-score stat was found.
"PIN two-way" = player lines where Pinnacle quotes both sides (the no-vig and close reference).

- mlb_props: 7111 games (116 with no books), snapshots 2023-05-03 .. 2025-11-01T22:45; box scores to 2026-10-29
- nba_props: 4061 games (73 with no books), snapshots 2023-05-03 .. 2026-06-14T00:25; box scores to 2026-11-06
- nba_props_t180m: 4207 games (68 with no books), snapshots 2023-05-03 .. 2026-11-08T23:05; box scores to 2026-11-06
- nba_props_t60m: 4207 games (73 with no books), snapshots 2023-05-03 .. 2026-11-09T01:05; box scores to 2026-11-06
- nfl_props: 1220 games (253 with no books), snapshots 2023-09-08 .. 2026-11-09T01:05; box scores to 2026-11-06
- nfl_props_t180m: 1220 games (250 with no books), snapshots 2023-09-07 .. 2026-11-08T22:15; box scores to 2026-11-06
- nfl_props_t360m: 644 games (38 with no books), snapshots 2024-10-13 .. 2026-11-08T19:15; box scores to 2026-11-06
- nhl_props: 4254 games (28 with no books), snapshots 2023-05-03 .. 2026-06-14T23:45; box scores to 2026-11-06
- nhl_props_t60m: 4536 games (32 with no books), snapshots 2023-05-03 .. 2026-11-09T00:05; box scores to 2026-11-06
- soccer_props: 4532 games (3038 with no books), snapshots 2024-04-27 .. 2026-05-29T18:30; box scores to None
- wnba_props: 835 games (12 with no books), snapshots 2023-05-20 .. 2025-10-10T23:45; box scores to 2025-10-11

| League | File | Market | Games | First | Last | Box games covered | Gap months (box games, no quote) | Lines grade | PIN two-way | Books (games) |
|---|---|---|---|---|---|---|---|---|---|---|
| mlb | mlb_props | batter_hits | 6995 | 2023-05-03 | 2025-11-01 | 89% | 5: 2024-02..2026-10 | 96% | 0% | FD 6968 DK 6949 MGM 6865 BR 6860 BOV 6418 BOL 6296 CZR 4918 |
| mlb | mlb_props | batter_total_bases | 6995 | 2023-05-03 | 2025-11-01 | 89% | 5: 2024-02..2026-10 | 0% | 87% | FD 6965 DK 6947 PIN 6875 BR 6857 MGM 6831 CZR 6587 BOL 6297 BOV 4530 |
| mlb | mlb_props | batter_home_runs | 6994 | 2023-05-03 | 2025-11-01 | 89% | 5: 2024-02..2026-10 | 95% | 43% | FD 6969 MGM 6844 BR 6803 PIN 6741 CZR 6588 BOV 5435 BOL 4854 DK 3856 |
| mlb | mlb_props | batter_runs_scored | 6993 | 2023-05-03 | 2025-11-01 | 89% | 5: 2024-02..2026-10 | 98% | 0% | DK 6952 MGM 6864 BR 6857 FD 6461 CZR 4915 BOV 2680 PIN 30 |
| mlb | mlb_props | batter_rbis | 6991 | 2023-05-03 | 2025-11-01 | 89% | 5: 2024-02..2026-10 | 98% | 0% | DK 6950 MGM 6865 BR 6854 FD 6035 CZR 4915 BOV 1900 |
| mlb | mlb_props | batter_hits_runs_rbis | 6974 | 2023-05-03 | 2025-11-01 | 88% | 5: 2024-02..2026-10 | 99% | 0% | DK 6954 BOV 6796 MGM 5323 BOL 4201 CZR 1666 |
| mlb | mlb_props | pitcher_strikeouts | 6974 | 2023-05-03 | 2025-11-01 | 88% | 5: 2024-02..2026-10 | 98% | 96% | DK 6917 FD 6887 PIN 6880 BR 6795 MGM 6784 BOL 6271 BOV 5661 CZR 4833 |
| mlb | mlb_props | pitcher_hits_allowed | 6925 | 2023-05-03 | 2025-11-01 | 88% | 5: 2024-02..2026-10 | 98% | 96% | DK 6850 PIN 6788 BOV 6636 BOL 6218 MGM 4860 CZR 4776 |
| mlb | mlb_props | pitcher_earned_runs | 6920 | 2023-05-03 | 2025-11-01 | 88% | 5: 2024-02..2026-10 | 98% | 96% | DK 6837 PIN 6785 MGM 6750 BOV 6642 BOL 5035 CZR 4310 |
| mlb | mlb_props | pitcher_walks | 6859 | 2023-05-03 | 2025-11-01 | 87% | 5: 2024-02..2026-10 | 99% | 0% | DK 6796 BOV 6239 CZR 4297 MGM 2382 |
| mlb | mlb_props | batter_walks | 6793 | 2023-05-03 | 2025-11-01 | 86% | 5: 2024-02..2026-10 | 99% | 0% | DK 6790 MGM 2520 |
| mlb | mlb_props | pitcher_outs | 6567 | 2023-05-03 | 2025-11-01 | 83% | 5: 2024-02..2026-10 | 99% | 95% | PIN 6346 DK 6340 MGM 5674 BOV 4352 CZR 4166 BR 3313 BOL 3271 FD 2683 |
| mlb | mlb_props | pitcher_record_a_win | 6319 | 2023-05-03 | 2025-11-01 | 80% | 5: 2024-02..2026-10 | 0% | 0% | DK 6236 CZR 4086 BOL 3320 BOV 811 |
| nba | nba_props | player_points | 3986 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 95% | 69% | DK 3947 FD 3915 BR 3901 CZR 3866 PIN 3866 BOV 3863 BOL 3859 MGM 3821 |
| nba | nba_props | player_assists | 3985 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 96% | 37% | DK 3942 BR 3893 FD 3887 CZR 3859 BOL 3858 PIN 3857 BOV 3855 MGM 3818 |
| nba | nba_props | player_points_rebounds_assists | 3985 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 96% | 62% | DK 3937 BR 3892 FD 3867 BOL 3858 MGM 3831 BOV 3782 PIN 3738 CZR 2479 |
| nba | nba_props | player_rebounds | 3985 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 95% | 35% | DK 3945 BR 3896 FD 3886 CZR 3874 PIN 3863 BOV 3862 BOL 3860 MGM 3784 |
| nba | nba_props | player_threes | 3985 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 95% | 58% | DK 3944 BR 3896 FD 3892 CZR 3861 BOL 3856 BOV 3854 MGM 3775 PIN 3716 |
| nba | nba_props | player_double_double | 3982 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 0% | 26% | DK 3948 MGM 3852 FD 3709 PIN 3673 CZR 2972 BR 2424 BOV 2417 |
| nba | nba_props | player_points_assists | 3974 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 96% | 0% | DK 3937 FD 3868 MGM 3840 BOV 3777 CZR 2479 BR 1132 |
| nba | nba_props | player_points_rebounds | 3974 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 96% | 0% | DK 3937 FD 3870 MGM 3840 BOV 3805 CZR 2478 BR 1132 |
| nba | nba_props | player_rebounds_assists | 3973 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 96% | 0% | DK 3918 FD 3867 MGM 3839 BOV 3772 CZR 2477 BR 1130 |
| nba | nba_props | player_blocks | 3949 | 2023-05-04 | 2026-06-14 | 94% | 2026-10, 2026-11 | 96% | 0% | MGM 3839 DK 3416 FD 3189 BR 1872 BOV 1752 CZR 1627 BOL 860 PIN 2 |
| nba | nba_props | player_steals | 3887 | 2023-05-04 | 2026-06-14 | 92% | 2026-10, 2026-11 | 95% | 0% | FD 3633 DK 3597 MGM 1985 BR 1927 BOV 1668 CZR 1630 |
| nba | nba_props_t180m | player_threes | 4139 | 2023-05-04 | 2026-11-09 | 94% | 0 | 94% | 63% | DK 4090 BR 4048 FD 4042 BOL 4022 BOV 4015 CZR 4011 PIN 3893 MGM 3854 |
| nba | nba_props_t60m | player_threes | 4134 | 2023-05-04 | 2026-11-09 | 94% | 0 | 95% | 60% | DK 4090 FD 4041 BR 4038 BOL 4005 CZR 4003 BOV 3992 MGM 3884 PIN 3845 |
| nfl | nfl_props | player_anytime_td | 967 | 2023-09-08 | 2026-11-09 | 86% | 3: 2024-08..2026-08 | 44% | 33% | DK 964 FD 957 CZR 956 BR 954 PIN 923 MGM 864 BOV 834 BOL 678 |
| nfl | nfl_props | player_reception_yds | 965 | 2023-09-08 | 2026-11-09 | 86% | 3: 2024-08..2026-08 | 86% | 83% | DK 956 BR 955 BOL 953 PIN 953 FD 951 MGM 910 BOV 872 CZR 818 |
| nfl | nfl_props | player_pass_tds | 963 | 2023-09-08 | 2026-11-09 | 86% | 3: 2024-08..2026-08 | 95% | 95% | BR 955 BOL 953 PIN 951 FD 950 DK 944 MGM 852 CZR 816 BOV 686 |
| nfl | nfl_props | player_receptions | 963 | 2023-09-08 | 2026-11-09 | 86% | 3: 2024-08..2026-08 | 88% | 83% | DK 955 BOL 953 FD 948 PIN 936 BR 932 MGM 896 BOV 872 CZR 817 |
| nfl | nfl_props | player_pass_yds | 962 | 2023-09-08 | 2026-11-09 | 86% | 3: 2024-08..2026-08 | 95% | 90% | DK 956 BR 955 BOL 953 FD 951 PIN 939 CZR 815 MGM 777 BOV 689 |
| nfl | nfl_props | player_rush_yds | 962 | 2023-09-08 | 2026-11-09 | 86% | 3: 2024-08..2026-08 | 86% | 83% | BR 954 DK 953 BOL 951 PIN 950 FD 948 MGM 910 BOV 871 CZR 815 |
| nfl | nfl_props | player_pass_interceptions | 960 | 2023-09-08 | 2026-11-09 | 85% | 3: 2024-08..2026-08 | 95% | 56% | DK 955 BOL 951 FD 778 MGM 766 BR 704 BOV 654 PIN 560 CZR 531 |
| nfl | nfl_props | player_pass_completions | 956 | 2023-09-08 | 2026-11-09 | 85% | 3: 2024-08..2026-08 | 95% | 91% | BOL 948 BR 928 PIN 919 DK 893 FD 802 MGM 694 BOV 677 CZR 526 |
| nfl | nfl_props | player_rush_attempts | 956 | 2023-09-08 | 2026-11-09 | 85% | 3: 2024-08..2026-08 | 93% | 26% | DK 892 FD 791 BR 776 MGM 774 BOV 576 BOL 520 CZR 466 PIN 375 |
| nfl | nfl_props | player_pass_attempts | 955 | 2023-09-08 | 2026-11-09 | 85% | 3: 2024-08..2026-08 | 95% | 92% | BOL 947 PIN 933 DK 892 FD 801 BR 770 MGM 763 BOV 677 CZR 525 |
| nfl | nfl_props | player_rush_reception_yds | 893 | 2023-10-06 | 2026-11-09 | 83% | 3: 2024-08..2026-08 | 94% | 0% | FD 808 DK 752 MGM 739 BR 656 BOV 309 CZR 148 |
| nfl | nfl_props | player_pass_rush_yds | 878 | 2023-10-06 | 2026-11-09 | 82% | 3: 2024-08..2026-08 | 96% | 0% | FD 728 DK 711 MGM 696 BR 620 BOV 322 CZR 131 |
| nfl | nfl_props_t180m | player_anytime_td | 970 | 2023-09-08 | 2026-11-09 | 86% | 3: 2024-08..2026-08 | 44% | 32% | DK 967 FD 958 BR 957 CZR 954 PIN 923 MGM 856 BOV 837 BOL 681 |
| nfl | nfl_props_t180m | player_rush_yds | 963 | 2023-09-08 | 2026-11-09 | 86% | 3: 2024-08..2026-08 | 86% | 85% | BR 957 DK 956 FD 950 BOL 950 PIN 950 MGM 908 BOV 871 CZR 811 |
| nfl | nfl_props_t360m | player_reception_yds | 605 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 86% | 80% | DK 600 BR 598 FD 597 BOL 595 PIN 594 BOV 587 MGM 576 CZR 457 |
| nfl | nfl_props_t360m | player_anytime_td | 604 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 55% | 33% | DK 603 FD 598 BOL 598 CZR 593 BR 593 BOV 592 MGM 563 PIN 560 |
| nfl | nfl_props_t360m | player_pass_interceptions | 604 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 95% | 33% | DK 599 BR 598 BOL 595 MGM 569 FD 450 BOV 446 PIN 204 CZR 173 |
| nfl | nfl_props_t360m | player_pass_tds | 604 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 95% | 95% | DK 602 BR 599 FD 598 BOL 597 PIN 591 MGM 575 BOV 482 CZR 459 |
| nfl | nfl_props_t360m | player_pass_yds | 604 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 95% | 94% | DK 602 FD 600 BR 599 BOL 597 PIN 592 MGM 575 BOV 486 CZR 459 |
| nfl | nfl_props_t360m | player_receptions | 604 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 87% | 80% | DK 600 FD 595 BOL 595 BR 594 PIN 592 BOV 583 MGM 575 CZR 458 |
| nfl | nfl_props_t360m | player_rush_yds | 603 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 85% | 81% | DK 599 BR 597 FD 596 BOL 595 PIN 593 BOV 581 MGM 574 CZR 457 |
| nfl | nfl_props_t360m | player_pass_attempts | 600 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 95% | 94% | BOL 592 PIN 581 MGM 565 DK 539 BOV 476 FD 454 BR 450 CZR 167 |
| nfl | nfl_props_t360m | player_rush_attempts | 600 | 2024-10-13 | 2026-11-09 | 83% | 2025-08, 2026-08 | 92% | 40% | MGM 556 DK 535 BOL 519 FD 451 BR 449 PIN 374 BOV 350 CZR 132 |
| nfl | nfl_props_t360m | player_rush_reception_yds | 599 | 2024-10-13 | 2026-11-09 | 82% | 2025-08, 2026-08 | 93% | 0% | DK 590 FD 575 BR 574 MGM 567 BOV 321 CZR 147 |
| nfl | nfl_props_t360m | player_pass_completions | 598 | 2024-10-13 | 2026-11-09 | 82% | 2025-08, 2026-08 | 95% | 95% | BOL 591 BR 591 PIN 580 MGM 563 DK 537 BOV 476 FD 455 CZR 166 |
| nfl | nfl_props_t360m | player_pass_rush_yds | 592 | 2024-10-13 | 2026-11-09 | 81% | 2025-08, 2026-08 | 95% | 0% | MGM 554 BR 540 DK 517 FD 484 BOV 289 CZR 131 |
| nhl | nhl_props | player_shots_on_goal | 4221 | 2023-05-03 | 2026-06-15 | 93% | 6: 2023-09..2026-11 | 97% | 90% | DK 4212 PIN 4205 MGM 4146 BOL 4099 BOV 3995 FD 3983 BR 3878 CZR 2532 |
| nhl | nhl_props | player_assists | 4221 | 2023-05-03 | 2026-06-15 | 93% | 6: 2023-09..2026-11 | 98% | 95% | DK 4212 PIN 4207 MGM 4145 CZR 2191 BOV 1499 FD 632 |
| nhl | nhl_props | player_points | 4221 | 2023-05-03 | 2026-06-15 | 93% | 6: 2023-09..2026-11 | 97% | 92% | DK 4212 PIN 4207 MGM 4145 BOL 4101 CZR 2102 FD 1627 BOV 1499 BR 1030 |
| nhl | nhl_props | player_power_play_points | 4219 | 2023-05-03 | 2026-06-15 | 93% | 6: 2023-09..2026-11 | 0% | 0% | MGM 4145 BR 3764 DK 2842 CZR 2101 BOV 1489 FD 630 |
| nhl | nhl_props | player_blocked_shots | 4157 | 2023-05-03 | 2026-06-15 | 91% | 6: 2023-09..2026-11 | 97% | 0% | MGM 3655 DK 3209 CZR 1019 |
| nhl | nhl_props | player_goal_scorer_anytime | 4109 | 2023-10-23 | 2026-06-15 | 92% | 5: 2024-09..2026-11 | 81% | 30% | BR 4086 FD 4065 BOV 4046 DK 4041 PIN 4028 MGM 3844 CZR 3561 |
| nhl | nhl_props | player_total_saves | 4034 | 2023-11-02 | 2026-06-15 | 94% | 5: 2024-09..2026-11 | 98% | 86% | PIN 3783 MGM 3268 BOV 3076 DK 2832 BOL 2484 CZR 1819 FD 1799 |
| nhl | nhl_props_t60m | player_shots_on_goal | 4504 | 2023-05-03 | 2026-11-09 | 92% | 3: 2023-09..2025-09 | 96% | 89% | DK 4494 PIN 4484 MGM 4386 BOL 4384 FD 4271 BOV 4260 BR 3883 CZR 2534 |
| nhl | nhl_props_t60m | player_total_saves | 4141 | 2023-11-02 | 2026-11-09 | 90% | 2024-09, 2025-09 | 97% | 89% | PIN 3838 BOV 3144 MGM 3132 DK 2978 BOL 2598 FD 1954 CZR 1737 |
| wnba | wnba_props | player_points | 823 | 2023-05-20 | 2025-10-11 | 94% | 0 | 89% | 24% | BOV 800 FD 762 DK 720 BR 572 CZR 529 MGM 510 BOL 414 PIN 242 |
| wnba | wnba_props | player_rebounds | 823 | 2023-05-20 | 2025-10-11 | 94% | 0 | 92% | 24% | BOV 795 FD 758 DK 698 BR 567 CZR 526 MGM 506 BOL 415 PIN 241 |
| wnba | wnba_props | player_assists | 817 | 2023-05-20 | 2025-10-11 | 93% | 0 | 89% | 25% | BOV 772 FD 741 DK 562 BR 544 CZR 498 MGM 497 BOL 414 PIN 238 |
| wnba | wnba_props | player_threes | 758 | 2023-06-21 | 2025-10-11 | 90% | 0 | 91% | 15% | BOV 719 FD 718 MGM 489 BR 477 BOL 415 DK 398 CZR 295 PIN 116 |
| wnba | wnba_props | player_points_rebounds_assists | 607 | 2023-07-18 | 2025-10-11 | 78% | 2023-09 | 96% | 0% | FD 530 BOL 408 BR 315 BOV 304 MGM 226 DK 158 |


### Gaps that matter
- NBA and NHL all-market T-15: missing 2026-10 onward (the whole current season). NBA T-60/T-180 threes and NHL T-60 SOG/saves run to 11/9, then stop.
- NFL (all files): missing 11/9 onward (about 5 weeks).
- MLB: the whole 2026 season missing (archive ends 2025-11-01). WNBA: 2026 missing.
- Box scores (all leagues): stop 11/6 (dispatch-only workflow). The live props grader is unaffected because it fetches ESPN directly.
- Soccer props: no box-score source and Pinnacle quotes in only 46 games, so the market can't be tested.

## Fix shipped on this branch (merge to main to run)

`.github/workflows/props_archive.yml`, daily 5:37 AM ET, plus one run when the file lands on main:
- `box`: box scores for every final in hist_schedule.json (free).
- `t15`: every prop market at T-10, resumable. This is the backfill for this season, NFL after 11/9 and the 2026 MLB season.
- `core60`: Pinnacle-quoted markets at T-60 from 2025-01-01 -> `<sport>_props_core_t60m.jsonl.gz` (CLV for the test span).
- `extra`: alternates + never-pulled markets from 2026-09-01 -> `<sport>_props_extra.jsonl.gz`.
- `loggers/oddsapi_derivs.py`: `--tag` (a new market list gets its own file; old names unchanged) and `--since`. Tests: `tests/test_props_archive_1209.py`.
- Budget, enforced in code: `--floor 12000000` on every pull, so at most ~2.97M credits (19.8% of 14.97M).
  Estimate: backfill ~1.1M (t15 ~0.42M, core60 ~0.6M, extra ~0.06M); steady state ~5-6k credits a day in season.

## Part B status (stopped on Sean's redirect, 12/10 ~00:15 ET; the full search goes to Fable)

The scripts ran once against the pre-registered bar (`sharp/research/props_dive_build.py`, `props_dive_score.py`): 4,251 cells, 0 candidates, 0 pass BH.
At this many cells BH needs a test t near 4, and the best cell was 2.81. These are orientation numbers, not results.
The control as pre-registered (results scrambled across the whole sport) is invalid. It produced 231-329 "survivors" per scramble because it mixes
base rates across markets. The Fable brief replaces it with a fair-price null: each result drawn from Pinnacle's no-vig.
