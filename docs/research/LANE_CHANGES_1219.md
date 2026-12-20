# Lane changes, Dec 19 2026 (Sean approved ~11 PM ET)

Sources (workspace): `research/process/SPLIT_HUNT_2026-12-19.md`, `research/process/BACKTEST_BETTABLE_ONLY_2026-12-19.md`, code and exact
definitions in `research/process/split_hunt_1219/hunt.py`. Code here: `sharp/lane_tiers.py` section 20, `sharp/props_paper_lanes.py`
(assists), `sharp/props_paper_1217.py` (rebounds, new paper lanes, tags), `sharp/bet_log.py`. Tests: `tests/test_lanes_split_1219.py`.
Everything applies to rows flagged (or games starting, for SOG) from `LANES_1219_FROM` = 2026-12-20T05:00Z (midnight ET).

| Lane | Before | After |
|---|---|---|
| nhl_sog_under_gap | live 0.25u | **paper** (logging and grading continue). Earlier games keep their call; the whole history leaves the record |
| nhl_assists_gap | live 0.25u, Shin EV 4%+ | live 0.25u, Shin 4%+ **and** a forward **and** team not on the 2nd night of a back-to-back. Skipped rows -> `nhl_assists_gap_cut_paper` |
| nba_reb_under_star_home_or_dog | live 0.25u pilot | live 0.25u pilot, **only lines all 3 of DK / FD / Caesars post at flag time**. Thinner rows -> `nba_reb_under_star_home_or_dog_thin_paper` |
| nba_ast_under_playoffs | - | **new paper**: NBA assists unders in the playoffs (ESPN season type 3), Pinnacle main line, every player |
| nba_pts_under_ot_last | - | **new paper**: NBA points unders, team on a back-to-back whose last game went to overtime |
| tags (paper) | - | `travel_1000` / `b2b_miles` on dog-B2B threes rows; `opp_threes_allowed` / `opp_allows_lot` on threes-gap tag rows |

Definitions (the split hunt's):
- **Position** (assists): F / D / G. Source: ESPN team roster (`position.abbreviation` C/LW/RW/F = F, D, G). The hunt used the majority
  position in the player's earlier box scores; on the 46 assists rows logged so far the two agree 46 of 46. Unknown = no bet.
- **Back-to-back** (assists): the player's team has a game on the ET day before (`data/nhl/schedule.json`). Unknown = no bet.
- **3 US books**: `book_prices` on the row (the under at that line, flag time) has a usable DK, FD and Caesars price.
- **Bettable** (new paper lanes): Pinnacle quote <= 10 min old, price = best FanDuel / Caesars (no DK), 2+ of DK / FD / Caesars post the
  under at the line, price >= 1.20, heavy-favourite rule (cost 1/p + 1.16c above -250 needs the fair to beat it).
- **Overtime last night**: the team's previous-day game has 5+ periods in ESPN's line score (the hunt: 250+ team minutes).
- **Travel**: great-circle miles from last night's home arena to tonight's; tag at 1,000+.
- **Opponent allows a lot of threes**: the opponent's earlier games this season (5+) averaged 13.5+ threes made against it (the hunt's
  top-tercile cut on its training rows, from `data/boxscores/nba.jsonl.gz`, now in the props job checkout).

Record (1u flat, THE RECORD; board build of 12/20 03:48Z before the change, then the same rows under the new rules):
- nhl_sog_under_gap: 33-34, +3.70u (68 rows) -> **out of the record** (paper).
- nhl_assists_gap: 5-7, +0.27u -> **3-6, -2.48u** (out: Dunn and Broberg, defensemen; Arvidsson, back-to-back).
- nba_reb_under_star_home_or_dog: 3-4, -0.93u -> **2-3, -0.93u** (out: Kessler 1-book line, Kuzma 2-book line).

Stop note (Kirk, doc only, no automatic stop): if NHL assists real money goes worse than 2-10 under the new rule, recommend paper.
