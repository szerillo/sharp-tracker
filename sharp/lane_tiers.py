"""12/9 lane reset (Sean via Kirk, Dec 9 17:53 ET; corrected 20:04 ET; docs/research/LANE_RESET_1209.md). Which lanes are real money.

Correction (Kirk, 20:04 ET): "everything else stays paper" meant the PAPER rules not on Sean's promote list stay paper; live lanes stay live.
  1. Every lane live before the reset (PRE_RESET_LIVE, read off main's board on 12/9) stays live and keeps its own call, except
     cfb_q1_under_curve and nhl_p3_under_curve (PAPER_ALWAYS: Sean never bet them, every row is paper and leaves the real-money P&L).
     Tennis: live only at ATP main draws. No tennis lane was live before the reset (all tennis paused since 12/2), so the only live tennis
     lane is tennis_fs_fav, at ATP main; serve dog stays paper at every level.
  2. Promoted to live at 0.25u, existing caps (PROMOTED): kalshi_nhl_flow; tennis_fs_fav at ATP main.
  3. Sean's list items that are under n 30 or fail the gate keep their pre-reset tier: xch_homedog_fade (live), nba_1h_under_hot_over
     (live, tier B), nhl_bounce_home_ml (paper), nba_badteams_under (paper), tennis_serve_fav (paper). Listed for Sean, not changed.
  4. 'stale book price' (stale_book, stale_book_sb4) is RETIRED: no new rows, history kept as paper.
  5. NHL props are split into two live lanes, nhl_saves_under_gap and nhl_sog_under_gap (props_live.json rows carry live true); overs are
     not flagged. Backtest candidates (NHL assists gap, NBA points unders, NFL pass TDs) are paper: no scanner logs them.
Rows for games starting before LANE_RESET_FROM keep the call they had (PAPER_ALWAYS and RETIRED apply to every row).
  6. 12/9 21:40 ET (Sean on the 16 move-to-paper candidates from the rule sweep: "some yes, not all, not soccer"; Kirk's pick):
     cfb_tt_under_curve, cfb_road_dog_low_total and tennis_serve_dog (every tour level) go to paper for games from LANE_RESET_FROM
     (MOVED_TO_PAPER). Soccer sharp A/B, sharp B NBA, NHL saves/SOG unders, NBA threes unders, xch_homedog_fade and the small-sample lanes stay live.
Watch signals are untouched. Re-tiering is Sean's call: edit PRE_RESET_LIVE / PROMOTED / MOVED_TO_PAPER."""
import json, os, re

LANE_RESET_FROM = '2026-12-10T05:00:00Z'      # 12 AM ET Thu 12/10 (moved up from 10 AM by Kirk 12/9 ~22:30 ET; merge landed ~03:30Z): games starting from here follow this table
LIVE_SIZE = 0.25
# 1. live before the reset (bet_log / system_fires on main, 12/9 23:06 UTC; docs/research/LANE_RESET_1209_tables.md 'Before' column)
PRE_RESET_LIVE = frozenset({
    'awfuldog', 'bounce15_1h', 'cbb_1h_total_curve', 'cbb_bigloss_vs_top5', 'cbb_under_good_over_drop', 'cfb_homefav_7510_under',
    'cfb_hot_over_low_total', 'cfb_q1_under_curve', 'cfb_road_dog_low_total', 'cfb_road_streak_dog', 'cfb_tt_under_curve', 'cfb_wind14',
    'mma_steam_fav', 'mnf_1h', 'nba_1h_under_hot_over', 'nba_threes_under_gap', 'nba_under_good_home_over', 'nba_under_good_home_over_small',
    'nfl_home_dog_7510', 'nhl_early_home_fav_qual', 'nhl_p1_spread_curve', 'nhl_pl_dog_bigml', 'nhl_pl_fav_gap', 'nhl_pl_fav_strong_opp',
    'nhl_prop_under_gap', 'sharp A soccer', 'sharp B nba', 'sharp B soccer', 'vrest8_1h', 'wind1014', 'wind1014_1h', 'wind1014_cold',
    'xch_homedog_fade'})
PAPER_ALWAYS = {'cfb_q1_under_curve': 'Sean never bet it (12/9): every row is paper', 'nhl_p3_under_curve': 'Sean never bet it (12/9): every row is paper'}
RETIRED = {'stale_book': 'retired 12/9 (Sean): sample is big enough; history kept, no new rows', 'stale_book_sb4': 'retired 12/9 with stale_book (same angle, sb4 variant)'}
# 6. 12/9 21:40 ET (Sean): pre-reset live (or formerly live) lanes moved to paper for games from LANE_RESET_FROM; earlier rows keep their call
MOVED_TO_PAPER = {
    'cfb_tt_under_curve': 'paper 12/9 (Sean): rule sweep -40.7%, n 31',
    'cfb_road_dog_low_total': 'paper 12/9 (Sean): rule sweep -24%, n 36',
    'tennis_serve_dog': 'paper 12/9 (Sean): real money -14.1%, n 62; every tour level',
}
# 2. promoted to live at 0.25u
# 9. 12/9 23:40 ET (Sean): tennis resumes for ATP and WTA MAIN DRAW only. tennis_fs_fav and tennis_serve_fav are live systems there (0.25u);
# every row of these lanes below main draw (Challenger, WTA 125, ITF, Qualifying, Team event, Unknown) is paper, history included, so the
# live record is ATP/WTA rows only. tennis_serve_dog: ATP/WTA main split n 11 (9-2) < 30 -> stays paper (MOVED_TO_PAPER) at every level.
# Level: the match's Kalshi market first (data/kalshi/fast_meta_tennis.json ticker series), then the 12/9 research row levels
# (data/research/tennis_levels_1209_rows.json, Kalshi history first), then the event record (tennis_level).
TENNIS_LIVE_LEVELS = ('ATP main', 'WTA main')
TENNIS_RESUME_FROM = '2026-12-10T06:00:00Z'
TENNIS_MAIN_ONLY = ('tennis_fs_fav', 'tennis_serve_fav', 'tennis_serve_dog')
# 12/29 [tennis tour only] (Sean: "make sure its running on ATP and WTA matches only (not challenger or anything else)"). Staged by helper tennis-plan-1229.
# (a) Kalshi files ATP 250 QUALIFYING under KXATPMATCH with titles like "2026 ATP Stockholm Semi Finals" (no 'qualifying' word), so the main series alone
#     is not proof of main draw. Four Nov 7-8 Stockholm qualifying rows were stamped 'ATP main' through the 12/9 research rows; they are fixed by id here.
# (b) From TENNIS_ROUND_FROM a main answer also needs a known MAIN-DRAW ROUND from an ESPN record (the match's own or its named twin). No round yet =
#     'Unknown' (paper) until ESPN lists the match; rows are re-stamped every build, so the label upgrades by itself.
# (c) Team events and exhibitions named by any source are never main draw (United Cup, Laver Cup, Hopman Cup, ATP Cup were missing from the word list).
# R2 12/29 (fresh review, REVIEW.md): the store never keeps the ESPN women's "main or 125" answer, holds a WTA label through the 14-to-21-day gap, never
#     overrides a Kalshi series conflict, is never wiped when damaged; 'canberra' reads Challenger; the round rule starts Dec 29.
# (d) Level inputs roll off (events.json 3 weeks, fast_meta_tennis 2 weeks). data/tennis/levels_seen.json keeps the first definite answer per event so a
#     January tour row does not decay to 'Unknown' in February (23 of 26 Dec 10-14 rows had already decayed from Challenger to Unknown on 12/29).
TENNIS_ROUND_FROM = '2026-12-29T00:00:00Z'      # R2 (review 6): was 2027-01-01, five minutes before Brisbane qualifying could start; Dec 29 changes no label on file
WTA_UNSEPARABLE = 'WTA (main or 125'            # R2: the start of tennis_level()'s "don't know yet" answer for ESPN women's rows; never a level to keep
QUAL_FIX_1229 = frozenset({'tv:187449:tennis_serve_fav', 'th:187453', 'th:187454', 'tv:187455:tennis_serve_dog'})   # Stockholm qualifying, ESPN rounds 'Qualifying 1st Round' / 'Qualifying Final'
TEAM_WORDS = ('billie jean king', 'davis cup', 'united cup', 'laver cup', 'hopman cup', 'atp cup')
EXHIBITION_WORDS = ('exhibition', 'six kings', 'kooyong', 'world tennis league', 'ultimate tennis showdown', 'battle of the sexes')
MAIN_ROUND_WORDS = ('round 1', 'round 2', 'round 3', 'round 4', 'round of', 'quarterfinal', 'semifinal', 'final', 'group stage', 'round robin')
# 12/29 1:21 PM ET (Sean, tennis lanes; helper tennis-board-1229). ATP and WTA main draw only, nothing auto-placed:
#  - tennis_fs_fav stays live, 0.25u.
#  - tennis_hot_fav is a bet at GRAND SLAMS ONLY, 0.1u, from the 2027 Australian Open. Those rows get a lane of their own (HOT_FAV_SLAM), so the
#    record, the pings and the gates follow it by themselves; every other hot favourite stays in the paper lane tennis_hot_fav, alerts off.
#  - tennis_serve_fav goes to paper for matches starting after his decision (MOVED_TO_PAPER_1229). Serve dog and hot dog stay paper.
# A Grand Slam is read from the tournament NAME, whole name only (slam_name): 'Exhibition Six Kings Slam', 'US Open Juniors' or no name at all = not a
# Slam = paper. The main-draw check (row_level) applies on top.
HOT_FAV_SLAM = 'tennis_hot_fav_slam'
HOT_FAV_SLAM_FROM = '2027-01-16T00:00:00Z'      # the day before the 2027 Australian Open main draw starts; no Slam is played before it
SLAM_NAMES = {'australian open': 'Australian Open', 'roland garros': 'Roland Garros', 'french open': 'Roland Garros', 'wimbledon': 'Wimbledon', 'us open': 'US Open'}
PAPER_1229_FROM = '2026-12-29T18:21:00Z'
MOVED_TO_PAPER_1229 = {'tennis_serve_fav': 'paper 12/29 (Sean): -3.8% on 337 bets outside the years it was found'}
LANE_SIZE = {HOT_FAV_SLAM: 0.1}                 # units, live promoted lanes that are not LIVE_SIZE
PROMOTED = {
    HOT_FAV_SLAM: dict(cat='tennis', levels=TENNIS_LIVE_LEVELS, start_from=HOT_FAV_SLAM_FROM, why='live 12/29 (Sean): Grand Slams only, 0.1u'),
    'kalshi_nhl_flow': dict(cat='lean C'),
    'tennis_fs_fav': dict(cat='tennis', levels=TENNIS_LIVE_LEVELS),
    'tennis_serve_fav': dict(cat='tennis', levels=TENNIS_LIVE_LEVELS, start_from=TENNIS_RESUME_FROM),
}
K_SERIES = {'KXATPMATCH': 'ATP main', 'KXWTAMATCH': 'WTA main', 'KXATPSETWINNER': 'ATP main', 'KXWTASETWINNER': 'WTA main',
            'KXATPCHALLENGERMATCH': 'Challenger', 'KXWTACHALLENGERMATCH': 'Challenger', 'KXITFMATCH': 'ITF', 'KXITFWMATCH': 'ITF',
            'KXATPCHALLENGERSETWINNER': 'Challenger', 'KXWTACHALLENGERSETWINNER': 'Challenger', 'KXITFSETWINNER': 'ITF', 'KXITFWSETWINNER': 'ITF'}   # 12/19: set-1 series below tour level
# 5. NHL props split (by market) into two lanes; nhl_prop_under_gap stops being a lane of its own
PROPS_SPLIT = {'player_total_saves': 'nhl_saves_under_gap', 'player_shots_on_goal': 'nhl_sog_under_gap'}
PAPER_CANDIDATES = ()   # 12/9 23:25 ET (Sean): the three backtest candidates are live now (PROPS_LIVE_1209)
# 7. 12/9 23:25 ET (Sean): prop lanes from sharp/props_paper_lanes.py go LIVE at flat 0.25u (big backtest samples), same guardrails as the
# other props lanes (exchange fill at/better than the book price, placement lock, $800/order, -500 floor, held check). Rows flagged from
# PROPS_LIVE_FROM on, fresh Pinnacle quote and a positive strict-fair edge (props_paper_lanes.is_live). Their CLV log stays in props_paper_lanes.jsonl.
PROPS_LIVE_1209 = ('nhl_assists_gap', 'nba_points_under_gap', 'nfl_pass_td_gap')
PROPS_LIVE_FROM = '2026-12-10T05:00:00Z'
# 10. 12/10 ~11:00 ET (Sean): nba_points_under_gap -> PAPER (no row of it had been logged yet: props_paper_lanes.jsonl was empty, so no
# history changes). nhl_assists_gap stays live (NHL assists are listed on Novig, PM-US and Kalshi; venue_compare quotes Novig/PM-US/ProphetX).
# nfl_pass_td_gap stays live at 0.25u: PROPS_LANE_SIZE overrides the 0.5u props default for that lane only; the auto-bettor reads it from the
# props_live row (size_u) via tools/betting/props_scan.py (unit_dollars).
PROPS_TO_PAPER_1210 = {'nba_points_under_gap': 'paper 12/10 (Sean)'}
# 12/10 ~18:56 ET (Sean): nhl_assists_gap starts at 0.25u too (was the 0.5u props default).
PROPS_LANE_SIZE = {'nfl_pass_td_gap': 0.25, 'nhl_assists_gap': 0.25}
# 11. 12/16 ~22:10 ET (Sean, "go 1-3" on research/process/TRACKER_BACKTEST_2026-12-16.md): kalshi_nhl_flow -> PAPER for games starting from
# PAPER_1216_FROM (pooled -0.3% at our price on 758, Dec 10+ live 59-66 -14.5%). Rows for earlier games keep their call (live record intact).
# Logging continues: rows are still written, graded and shown under 'Paper rules'.
PAPER_1216_FROM = '2026-12-17T03:30:00Z'      # 10:30 PM ET Wed 12/16
# 12/18 (Sean): the NBA under small-drop slice (total down only 0.5-1.0) to paper for games from PAPER_1218_FROM; it was tier A only because its
# parent Bet Labs screen passed on 11/25; our own test of the slice: 215-210 (-1.4%). The 1.5+ drop rule (nba_under_good_home_over) stays live.
# Earlier games keep their call.
PAPER_1218_FROM = '2026-12-19T01:00:00Z'      # 8 PM ET Fri 12/18 (after tonight's 7:30 PM game)
MOVED_TO_PAPER_1218 = {'nba_under_good_home_over_small': 'paper 12/18 (Sean): own slice 215-210 (-1.4%); tier A only via the parent screen'}
MOVED_TO_PAPER_1216 = {'kalshi_nhl_flow': 'paper 12/16 (Sean): pooled -0.3% at our price on 758, Dec 10+ 59-66 -14.5% (TRACKER_BACKTEST_2026-12-16)'}
# 12. 12/16 (Sean, same "go 1-3"): STOP ALERTING on these lanes (already paper / off LIVE_LANES; every one is n >= 30 with the ROI 90% range
# all below 0 at our price). Logging and grading continue. No phone push, no Telegram alert, never placeable. Rows carry alert_off.
NO_ALERT_LANES = {
    'sharp A nhl': 'alerts off 12/16 (Sean): 33-52, -27.4% at our price, 90% range -44 to -11',
    'nba_momentum': 'alerts off 12/16 (Sean): 48-62, -15.9% at our price, 90% range -32 to -0',
    'tennis_hot_fav': 'alerts off 12/16 (Sean): 40-25, -16.8% at our price, 90% range -30 to -3',
}
# 13. 12/17 (Sean, on research/process/TRACKER_REEVAL_2026-12-16.md): nhl_pl_dog_bigml, nfl_pass_td_gap and nhl_assists_gap -> PAPER for
# games starting from PAPER_1217_FROM. Earlier games keep their call (the live record is intact). Logging and grading continue (rows still
# written, graded and shown under 'Paper rules'). Kept live: nhl_sog_under_gap, nba_threes_under_gap, cbb_under_good_over_drop.
PAPER_1217_FROM = '2026-12-17T09:00:00Z'      # 4 AM ET Thu 12/17
MOVED_TO_PAPER_1217 = {
    'nhl_pl_dog_bigml': 'paper 12/17 (Sean): replay holdout -2.7% on 168, live 6-7 (TRACKER_REEVAL_2026-12-16)',
    'nfl_pass_td_gap': 'paper 12/17 (Sean): replay train -13.8%, holdout +0.7% on 122, live 4-5 (TRACKER_REEVAL_2026-12-16)',
    'nhl_assists_gap': 'paper 12/17 (Sean): replay holdout -5.2% on 213 (both sides, as the lane bets), live 7-19 (TRACKER_REEVAL_2026-12-16)',
}
# 14. 12/17 (Sean, on research/process/ASSISTS_PASSTD_DIVE_2026-12-17.md): nhl_assists_gap's promotion bar = sharp/promotion_bar.nhl_assists_bar:
# paper ROI > 0 on 150+ new one-look rows (flagged from 12/18 ET), wins above the power no-vig fair, closing value > 0 on moved Pinnacle closes
# only. Every prop lane's "closing value > 0" ignores rows whose Pinnacle close equals the flag (promotion_bar.closing_value). Advice only.
# 15. 12/17 (Sean, PROPS_FOLLOWUPS_2026-12-17): nine prop PAPER lanes (sharp/props_paper_1217.py), logging only, no money. Every row is
# 'paper P' on the board, history included; they are subtracted from LIVE_LANES so no later edit can make them live by accident.
PAPER_LANES_1217 = {
    'nba_threes_under_late': 'paper 12/17 (Sean): P1, NBA threes unders T-30 to T-9, best DK/FD/Caesars, gap 2%+',
    'nba_threes_tags': 'paper 12/17 (Sean): tags on the live NBA threes lane rows (no bets)',
    'nba_reb_under_star_home_or_dog': 'paper 12/17 (Sean): NBA rebounds unders, gap 2%+, star at home or underdog',
    'nba_ast_under_b2b': 'paper 12/17 (Sean): NBA assists unders, gap 2%+, team on a back-to-back',
    'nba_reb_under_highline_lowtotal': 'paper 12/17 (Sean): NBA rebounds unders, line 7.5+, game total under 222, every line',
    'mlb_k_gap': 'paper 12/17 (Sean): MLB pitcher strikeouts, gap 2%+, both sides (from opening day)',
    'nba_pra_under_betrivers_ref': 'paper 12/17 (Sean): NBA PRA unders 27.5+ at BetRivers, REFERENCE ONLY (no BetRivers account)',
    'nfl_rec_under_top_away': 'paper 12/17 (Sean): NFL receptions unders, receiving-yards line 60.5+, away team, every line',
    'nba_threes_under_dog_b2b': 'paper 12/17 (Sean): NBA threes unders, underdog on a back-to-back, every line',
    'nba_threes_under_dog_b2b_nopin': 'paper 12/17 (Sean): NBA threes unders, underdog on a back-to-back, players Pinnacle does not price (US consensus fair); backtest failed the pilot bar',
}
# 16. 12/17 ~11:00 ET (Sean, "re-promote NHL assists using the new method; if the other prop lanes SHOULD be profitable, promote them too";
# research/process/PROP_PROMOTE_2026-12-17.md in the workspace).
#  a. nhl_assists_gap back to LIVE at its 0.25u (PROPS_LANE_SIZE) for games starting from RELIVE_1217[lane]. New, stricter rule: a row is a
#     bet only when its EV on Pinnacle's SHIN no-vig fair is 4%+ (props_paper_lanes.is_live / shin_ev), on top of the old checks (fresh
#     Pinnacle, strict power-fair edge > 0). Games between PAPER_1217_FROM and the re-live time stay paper; earlier games keep their call.
#  b. Three of the 12/17 paper lanes go LIVE as PILOTS at 0.1u (PILOT_1217), rows flagged from PILOT_1217_FROM for games starting from it.
#     Each pilot stops itself (later rows stay paper) after 100 live rows or once its live rows are down 5u at the 1u-flat record scale
#     (sharp/props_paper_1217.pilot_decide; the decision is stamped on the row once, pilot_live true/false). Then Sean re-reviews.
#     A pilot row never stacks on a player/stat/side we already hold a live row on (same game).
RELIVE_1217 = {'nhl_assists_gap': '2026-12-17T21:00:00Z'}     # 4 PM ET Thu 12/17 (tonight's NHL slate starts 7 PM ET)
ASSISTS_SHIN_EV_MIN = 0.04
PILOT_1217_FROM = '2026-12-17T21:00:00Z'
PILOT_SIZE = 0.1
PILOT_MAX_ROWS = 100
PILOT_STOP_UNITS = -5.0       # DEFAULT pilot stop, 1u-flat record units on the TRACKER record (Sean 12/17 evening: the rows the tracker stamped
                              # live, graded at the tracker's flag price; never Sean's placed bets or fills). A lane in PILOT_STOP_UNITS_LANE overrides it.
# 12/17 ~21:30 ET (Sean: "-12.5u YES"; research/process/THREES_FLOOR_STOP_2026-12-17.md, pre-reg bce146a): the threes pilot stops at -12.5u
# on the same 1u-flat tracker record (was -5u). At -5u a lane with the train edge (+3.7%) false-stops in 44% of 100-row trials; at -12.5u
# 9.5%. It is a loss limit, not a verdict: -12.5u at 1u flat = -6.25u real at the 0.5u size (about -$3,100). Still 100 rows, then re-review.
PILOT_STOP_UNITS_LANE = {'nba_threes_under_dog_b2b': -12.5}


def pilot_stop_units(lane):
    """The 1u-flat tracker-record stop for a pilot lane: its own level in PILOT_STOP_UNITS_LANE, else PILOT_STOP_UNITS."""
    return PILOT_STOP_UNITS_LANE.get(lane, PILOT_STOP_UNITS)

# 12/17 ~2:25 PM ET (Sean, round 2): nba_reb_under_star_home_or_dog and nba_ast_under_b2b back to PAPER until they improve (no row had been
# stamped live: the pilot start was still ahead); nba_threes_under_dog_b2b raised to 0.25u. It never shares a player / stat / side with the
# 0.5u nba_threes_under_gap lane in either direction (props_paper_1217.pilot_decide + props_live threes_blocked + props_scan).
PILOT_1217 = {
    'nba_threes_under_dog_b2b': 'pilot 12/17 (Sean): 0.5u (4:30 PM; was 0.25u); train +3.7% (1,720) / holdout +5.8% (707) / this season +4.1% (152)',
}
# 12/17 ~4:30 PM ET (Sean, "stick with the underdog B2B bets; size to 0.5u"; research/process/LANE_SLICE_2026-12-17.md): the pilot goes to 0.5u.
# Its stop rule then: 100 live rows or -5u at the 1u-flat record scale. 12/17 ~21:30 ET (Sean): stop -12.5u (PILOT_STOP_UNITS_LANE above).
PILOT_LANE_SIZE = {'nba_threes_under_dog_b2b': 0.5}
# 12/17 ~4:30 PM ET (Sean, same call): the live 0.5u nba_threes_under_gap lane bets ONLY when the player's team is the UNDERDOG on Pinnacle's
# game moneyline, the same definition and price guard as the dog-B2B pilot (props_paper_1217.game_lines / team_favdog: an unreadable or
# missing game price, or a player not placed on one team, gives no underdog, so no bet). Stamped once on the row at flag time (favdog).
# Rows flagged from THREES_DOG_ONLY_FROM that are not 'dog' are PAPER under the sub-lane below (record keeps building); earlier rows keep
# their call. Slice: favourite side -2.3% train / -3.7% holdout; underdog side +5.2% / +21.4%; lane holdout +8.8% -> +22.2% without favs.
THREES_LANE = 'nba_threes_under_gap'
THREES_FAV_PAPER = 'nba_threes_under_gap_fav_paper'
THREES_DOG_ONLY_FROM = '2026-12-17T21:00:00Z'
SUBLANE_PAPER_1217 = {THREES_FAV_PAPER: 'paper 12/17 (Sean): nba_threes_under_gap rows where the player\'s team is the favourite or the game line is unreadable (the live lane bets underdogs only)'}
# 12/18 ~1:15 AM ET (Sean: "If the backtest shows the lane does better without them then yeah trim. I don't want to be stacking that many bets
# on a game. Run them still on paper (3 PT B2B Under Trim)"; research/process/THREES_SLICES_2026-12-17.md, pre-reg e88f191, ledger P-3PINDOM).
# A dog-B2B pilot row flagged from THREES_TRIM_FROM whose price-gap stamp says Pinnacle's no-vig under is THREES_TRIM_PTS or more points BELOW
# the US books' own no-vig under (pgap.pin_minus_dom <= -2.0) is never a bet: it is logged on PAPER under THREES_TRIM_PAPER at the price it
# had (props_paper_1217.pilot_decide). No pin_minus_dom (no two-sided US quote at the line, or a stamp error) = no trim (the row keeps the
# pilot's normal call). Backtest, 1u flat: train +3.7% -> +5.3% (1,720 -> 1,567 rows), holdout +5.8% -> +8.7% (707 -> 599).
THREES_PILOT_LANE = 'nba_threes_under_dog_b2b'
THREES_TRIM_PAPER = 'nba_threes_under_dog_b2b_trim'
THREES_TRIM_FROM = '2026-12-18T07:00:00Z'      # 2 AM ET Fri 12/18 (no NBA game between the change and this time)
THREES_TRIM_PTS = -2.0
SUBLANE_PAPER_1217[THREES_TRIM_PAPER] = ('paper 12/18 (Sean): 3 PT B2B Under Trim, underdog back-to-back threes-under rows where Pinnacle rates the under '
                                         '2+ pts less likely than the US books (pin_minus_dom <= -2); never bet, tracked at the price they had')
# 12/18 ~1:49 AM ET (Sean; workspace memory [b2b stack size]):
#  a. nba_reb_under_star_home_or_dog (NBA rebounds unders: star at home, or the underdog) goes LIVE as a pilot at 0.25u, rows flagged and
#     games starting from its own start (PILOT_LANE_FROM; the next slate). Same pilot stamp as the threes pilot (props_paper_1217.
#     pilot_decide: fresh Pinnacle, -500 floor, no second live bet on the same player / stat / side). Stop: 100 live rows or -12.5u at
#     the 1u-flat tracker record, the threes pilot's level (Sean: "same as the threes pilot"; the generic PILOT_STOP_UNITS default is -5u).
#     A rebounds row may sit on a player who also has a live threes row (different stat); the row logs it (also_live).
#  b. Underdog back-to-back threes pilot, stacked teammates: when 2+ rows of the pilot are LIVE (after the trim) for the same team in the
#     same game, each row stamped from THREES_STACK_FROM gets THREES_STACK_SIZE (0.25u) instead of 0.5u. Stamped ONCE at flag time
#     (size_u + stack on the row): a later teammate gets 0.25u, an earlier row keeps the size it was stamped (and filled) at. Rows that
#     flag together in one pass are counted together. The tracker record stays 1u flat; this is real-money sizing only.
PILOT_1217['nba_reb_under_star_home_or_dog'] = 'pilot 12/18 (Sean): 0.25u; train +7.6% / +3.4%, holdout +32.6% (66) / +23.4% (82); this season -16% (12) / -57% (17)'
PILOT_LANE_SIZE['nba_reb_under_star_home_or_dog'] = 0.25
PILOT_STOP_UNITS_LANE['nba_reb_under_star_home_or_dog'] = -12.5
PILOT_LANE_FROM = {'nba_reb_under_star_home_or_dog': '2026-12-18T09:00:00Z'}     # 4 AM ET Fri 12/18 (no NBA game before tonight)
THREES_STACK_SIZE = 0.25
THREES_STACK_FROM = '2026-12-18T09:00:00Z'


def pilot_from(lane):
    """The first flag / start time at which a pilot lane's rows can be live: its own PILOT_LANE_FROM, never before PILOT_1217_FROM."""
    return max(PILOT_1217_FROM, PILOT_LANE_FROM.get(lane, ''))


PROPS_LANE_SIZE.update({k: PILOT_LANE_SIZE.get(k, PILOT_SIZE) for k in PILOT_1217})
LIVE_LANES = frozenset(((PRE_RESET_LIVE - set(PAPER_ALWAYS) - {'nhl_prop_under_gap'}) | set(PROPS_SPLIT.values()) | set(PROMOTED) | set(PROPS_LIVE_1209) | set(PILOT_1217)) - set(MOVED_TO_PAPER) - set(PROPS_TO_PAPER_1210) - set(MOVED_TO_PAPER_1216) - set(MOVED_TO_PAPER_1218) - set(NO_ALERT_LANES) - (set(MOVED_TO_PAPER_1217) - set(RELIVE_1217)) - (set(PAPER_LANES_1217) - set(PILOT_1217)) - set(SUBLANE_PAPER_1217))
# 12/18 (Sean: "NFL rain live at 0.25u yeah"): the NFL rain-forecast under system (sharp/rain_under.py, tier B, 0.25u) is a live lane. It stops
# itself after 40 live bets (later fires log as nfl_rain_under_paper, never live) for Sean's review.
LIVE_1218 = {'nfl_rain_under': 'live 12/18 (Sean): 0.25u; 2022-26 68-43-2, +17.4% at real closing prices (113); stop after 40 live bets'}
LIVE_LANES = frozenset(set(LIVE_LANES) | set(LIVE_1218))
# 12/28 (Sean: "would like to implement this immediately"): NFL cold, home team against a visitor not used to it (sharp/cold_home.py, tier C, 0.25u).
# A lead, not a passed test. Sean decides each bet by reply, never auto-placed. After 25 live bets later fires log as nfl_cold_home_paper.
LIVE_1228 = {'nfl_cold_home': 'live 12/28 (Sean): 0.25u, his reply per bet; 82-45-4, +24.6% on 131 since 2006 (needed 150: not a passed test); stop after 25 live bets'}
LIVE_LANES = frozenset((set(LIVE_LANES) | set(LIVE_1228)) - set(MOVED_TO_PAPER_1229))      # 12/29 (Sean): serve favourite -> paper
# 19. 12/19 (Sean: "Paper the fade - a system that bets the Kalshi moves against. Backtest it, then continue to paper track it going forward").
# kalshi_fade (sharp/kalshi_fade.py): when a tracked game row gets 'Kalshi move against', log the side Kalshi moved toward at its real Kalshi
# ask at detection. PAPER ONLY: subtracted from LIVE_LANES here (no later edit above can make it live by accident), never in the record,
# size 0 in bet_log, no alert, no Action entry, no order. Backtest in the workspace: research/process/KALSHI_FADE_2026-12-19.md.
PAPER_LANES_1219 = {'kalshi_fade': ('paper 12/19 (Sean): Kalshi fade, bet the side Kalshi moved toward when it moved against a tracked row, at the '
                                    'Kalshi ask plus fee. Backtest Nov 4-Dec 18 after the fee: 617 bets +2.3% (z 0.6); older 70% +0.9%, newest 30% '
                                    '+5.6% but -0.1% entered at the flag check; price vs Kalshi close -0.8c: priced in, no proven edge')}
LIVE_LANES = frozenset(set(LIVE_LANES) - set(PAPER_LANES_1219))
# 20. 12/19 ~11 PM ET (Sean approved the split hunt changes; workspace research/process/SPLIT_HUNT_2026-12-19.md and
# BACKTEST_BETTABLE_ONLY_2026-12-19.md; definitions copied from research/process/split_hunt_1219/hunt.py). All from LANES_1219_FROM.
#  a. nhl_sog_under_gap -> PAPER for games starting from LANES_1219_FROM (Sean: too few flags had an exchange price as good as DraftKings; bettable-only backtest +4.6% / -0.3% / -4.7%). Paper now, so by the records
#     rule (section 17) its WHOLE history leaves the record. Logging and grading continue. Earlier games keep the call they had.
#  b. nhl_assists_gap (live 0.25u) bets only FORWARDS and never when the player's team is on the 2nd night of a back-to-back. Position
#     (F / D / G) and the team come from ESPN's team roster, back-to-back from data/nhl/schedule.json (team played the day before, ET days,
#     the split hunt's definition); stamped on the row (nhl_ctx, sharp/props_paper_lanes.stamp_nhl_ctx). Unknown position, team or rest =
#     no bet (fail closed). Rows flagged from LANES_1219_FROM that fail go to the paper sub-lane ASSISTS_CUT_PAPER (kept tracking). The
#     lane's record is re-scored by the new rule over its whole history (rule_now, section 17).
#     STOP NOTE (doc only, no auto stop): Kirk recommends moving the lane to paper if its real money goes worse than 2-10 under this rule.
#  c. nba_reb_under_star_home_or_dog (live 0.25u pilot) bets only lines ALL THREE US books (DK / FD / Caesars) post at flag time (book_prices
#     on the row); 2-book and 1-book rows go to the paper sub-lane REB_THIN_PAPER. Record re-scored by the same rule (rule_now).
#  d. New PAPER lanes (sharp/props_paper_1217.py; log only, never bet, never in the record): NBA assists unders in the PLAYOFFS (main
#     line, every player; ESPN season type 3, so it starts by itself when playoff games appear) and NBA points unders when the player's
#     team played OVERTIME the night before (back-to-back and last game had 5+ periods). Paper TAGS (never change a call): travel 1,000+
#     miles since last night on underdog back-to-back threes rows; opponent allows a lot of threes (13.5+ a game, the split hunt's train
#     tercile) on nba_threes_under_gap rows.
LANES_1219_FROM = '2026-12-20T05:00:00Z'      # midnight ET Sat 12/20 (no NBA / NHL game starts between Sean's OK and this time)
SOG_LANE_1219 = 'nhl_sog_under_gap'
MOVED_TO_PAPER_1219 = {SOG_LANE_1219: ('paper 12/19 (Sean): too few SOG flags had an exchange price as good as DraftKings; bettable-only backtest +4.6% train / -0.3% holdout / -4.7% this season')}
ASSISTS_LANE = 'nhl_assists_gap'
ASSISTS_CUT_PAPER = 'nhl_assists_gap_cut_paper'
REB_LANE = 'nba_reb_under_star_home_or_dog'
REB_THIN_PAPER = 'nba_reb_under_star_home_or_dog_thin_paper'
REB_MIN_BOOKS = 3
SUBLANE_PAPER_1217[ASSISTS_CUT_PAPER] = ('paper 12/19 (Sean): NHL assists rows the live lane skips: defensemen / goalies / unknown position, '
                                         'or the team on the 2nd night of a back-to-back (or rest unknown)')
SUBLANE_PAPER_1217[REB_THIN_PAPER] = ('paper 12/19 (Sean): NBA rebounds-unders rows whose line only 1 or 2 of DK / FD / Caesars posted at flag time '
                                      '(the live pilot needs all 3)')
PAPER_LANES_1217.update({
    'nba_ast_under_playoffs': 'paper 12/19 (Sean): NBA assists unders in the playoffs, Pinnacle main line, every player, FD/Caesars price, 2+ US books',
    'nba_pts_under_ot_last': 'paper 12/19 (Sean): NBA points unders, team played overtime last night, Pinnacle main line, FD/Caesars price, 2+ US books',
})
LIVE_LANES = frozenset(set(LIVE_LANES) - set(MOVED_TO_PAPER_1219) - {ASSISTS_CUT_PAPER, REB_THIN_PAPER, 'nba_ast_under_playoffs', 'nba_pts_under_ot_last'})
# 12/29: the small NBA test lanes (sharp/probe_lanes.py). Paper rows in every rule here. Subtracted from LIVE_LANES so no edit above can make one a live
# lane by accident; their record is out['probe_lanes'] in the bet log, counted from the first flag under the rule.
PROBE_LANES_1229 = {'nba_fade_momentum': 'test from 12/29: the other side of every NBA momentum flag, at the other side plus up to 3 cents before the fee',
                    'nba_unders_bol': 'test from 12/29: NBA player unders 2%+ over the BetOnline fair price at FanDuel or Caesars, read twice',
                    'nba_kalshi_follow': 'paper from 12/29: with an NBA Kalshi move, at the Kalshi ask plus fee or better'}
LIVE_LANES = frozenset(set(LIVE_LANES) - set(PROBE_LANES_1229))


# 18. 12/19 (Sean, [sharp tracked]: "turn all non-NHL sharp stuff back on in the bet tracker, just to see how it continues to trend ... put
# sizing as paper"). A third lane status, TRACKED: counted in THE RECORD exactly like a live lane (whole history, 1u flat; section 17) but
# real-money size 0, never alerted as a bet (sharp_live pushes say 'TRACKED, NOT A BET') and never auto-bet (bet_log size_units -> 0;
# the Mac-side autobet_scope / place_lock refuse any row whose lane_tier is 'tracked'). The board shows it as PAPER-style sizing: the blue pause
# flag with the word TRACKED. Tracked lanes are NOT in LIVE_LANES, so nothing that reads LIVE_LANES can treat them as bettable.
# Which lanes: every sharp-flag lane (grade A / B / C x sport) that is not live and not NHL: NFL, college football, NBA A and C, college
# basketball (men's and women's), any other sport that shows up later. NHL sharp lanes stay paper; soccer A/B and NBA B stay live (bet).
# Watch signals ('sharp watch') are never a lane. To move them all back to paper: TRACKED_ON = False (or drop a lane via TRACKED_EXCLUDE).
TRACKED_ON = True
TRACKED_GRADES = ('sharp A', 'sharp B', 'sharp C')
# 12/20 ~2:30 AM ET (Sean, [records tennis nhl]: "Put NHL back in the sharp sample too ... Any sport with a sharp sample needs to go in
# there"): NHL sharp A/B/C are TRACKED too (counted, whole history, 1u flat, size 0, never bet). 'sharp A nhl' keeps its alerts off
# (NO_ALERT_LANES only stops the push now; it no longer keeps a sharp lane out of the record). Soccer A/B and NBA B stay live.
TRACKED_EXCLUDE_SPORTS = ()                # was ('nhl',) on 12/19
TRACKED_EXCLUDE = frozenset()              # single lanes to keep on paper, e.g. 'sharp C cfb'
TRACKED_SPORTS_KNOWN = ('nfl', 'cfb', 'nba', 'cbb', 'nhl', 'wncaab', 'soccer', 'mlb', 'wnba', 'mma', 'tennis')   # listing only; is_tracked() takes any sport
TRACKED_WHY = 'tracked 12/19 (Sean): counted in the record (1u flat, whole history), real-money size 0, never bet'
# 12/19: rows flagged / starting from here in a tracked lane get size 0 whatever an older sizing rule says (history keeps its size)
TRACKED_FROM = '2026-12-19T09:00:00Z'


def is_tracked(lane):
    """True for a TRACKED lane (section 18): a sharp-flag lane '<sharp A|B|C> <sport>' that is not live and not excluded (12/20: NHL too)."""
    if not TRACKED_ON or not isinstance(lane, str) or lane in LIVE_LANES or lane in TRACKED_EXCLUDE: return False
    if lane in RETIRED or lane in MOVED_TO_PAPER or lane in MOVED_TO_PAPER_1216 or lane in MOVED_TO_PAPER_1217 or lane in MOVED_TO_PAPER_1218 or lane in MOVED_TO_PAPER_1219: return False
    g, _, sp = lane.rpartition(' ')
    return g in TRACKED_GRADES and bool(sp) and sp == sp.lower() and sp not in ('none', 'null', '?') and sp not in TRACKED_EXCLUDE_SPORTS


TRACKED_LANES = frozenset(l for l in (f'{g} {sp}' for g in TRACKED_GRADES for sp in TRACKED_SPORTS_KNOWN) if is_tracked(l))
# 21. 12/29 (Sean, [nhl sharp mains]: "NHL Sharp we havent been betting but want to see it with all mains on tracker"). 'Mains' = the lanes
# the Bet tracker shows first: the Bets tab (By rule table) and the Results by lane cards. A tracked lane listed here gets its own row and
# its own card there, labelled TRACKED, with its whole-history 1u-flat record. Display only: status, size (0), alerts (off) and the
# record rule are all unchanged; it is never in the Bets totals and never bet. Published as bet_log record_lanes.main_tracked.
MAIN_TRACKED = ('sharp A nhl',)
assert all(is_tracked(l) for l in MAIN_TRACKED), 'MAIN_TRACKED lists a lane that is not tracked'
# 22. 12/29 (Sean, [bet back paper]: "bet back fine moving to paper yeah"). The college basketball 'bet back' market signal (a price that
# came back after a move) becomes a PAPER lane of its own: 'bet back cbb'. It was a watch signal (never a lane, never in the record), so by
# the records rule (section 17: a lane's record = its current status over its whole history) every row, history included, is paper and
# out of the record; the page shows it under 'Paper / retired (not counted)' with its own line. Never bet, never alerted, size 0. The rows
# keep src / cat 'watch', so the tags and the market-signal tables that read them are unchanged. Other sports' bet back stays a watch signal.
PAPER_SIGNAL_LANES_1229 = {
    'bet back cbb': 'paper 12/29 (Sean): college basketball bet back, -6.9% on 954 at a price we could get (range -13.2% to -1.1%); logged and graded, never bet',
}


def signal_lane(b):
    """The paper lane of a market-signal row (section 22), or None: '<rule> <sport>' when that is in PAPER_SIGNAL_LANES_1229."""
    if b.get('src') != 'watch': return None
    ln = f"{b.get('rule')} {b.get('sport')}"
    return ln if ln in PAPER_SIGNAL_LANES_1229 else None


def counts_in_record(lane):
    """A lane whose whole history is in THE RECORD now: live (LIVE_LANES) or tracked (section 18)."""
    return lane in LIVE_LANES or is_tracked(lane)


def lane_status(lane):
    """'live' / 'tracked' / 'paper' for a lane right now (retired lanes read 'paper')."""
    return 'live' if lane in LIVE_LANES else 'tracked' if is_tracked(lane) else 'paper'


def threes_dog_ok(r):
    """12/17 4:30 PM (Sean): may a nba_threes_under_gap row be a live bet? Rows flagged before THREES_DOG_ONLY_FROM keep their call (True);
    later rows (or rows with no readable flag time: fail closed) only when stamped favdog 'dog' at flag time."""
    f = r.get('flagged')
    if isinstance(f, str) and f and f < THREES_DOG_ONLY_FROM: return True
    return r.get('favdog') == 'dog'


def relive_gap(lane, start):
    """True for a game in a re-promoted lane's paper window: from PAPER_1217_FROM up to (not incl.) its re-live time."""
    return lane in RELIVE_1217 and PAPER_1217_FROM <= (start or '') < RELIVE_1217[lane]


def live_at(lane, start):
    """True when `lane` was a live lane for a game starting at `start` (ISO): in LIVE_LANES, or moved to paper 12/17 and the game started
    before PAPER_1217_FROM. Props rows are re-checked against the lane list on every build, so this keeps their pre-move live record.
    12/17: a re-promoted lane (RELIVE_1217) is paper for games in its paper window. Pilot lanes are live only from PILOT_1217_FROM."""
    if relive_gap(lane, start): return False
    if lane in PILOT_1217 and (start or '') < pilot_from(lane): return False
    return (lane in LIVE_LANES or (lane in MOVED_TO_PAPER_1217 and (start or '') < PAPER_1217_FROM)
            or (lane in MOVED_TO_PAPER_1219 and (start or '') < LANES_1219_FROM))      # 12/19: SOG games before the move keep their live call (and size)


LIVE_CATS = ('system A', 'system B', 'lean C', 'tennis', 'sharp A', 'sharp B', 'sharp C')


def lane_of(b):
    """The lane a bet_log row belongs to: the rule for systems / curve / props / tennis / MMA / paper rules; grade x sport for sharp flags."""
    if b.get('src') == 'watch' or b.get('cat') == 'watch': return None
    if b.get('src') == 'sharp': return f"{b.get('cat')} {b.get('sport')}"
    if b.get('rule') == 'nhl_prop_under_gap':
        mk = str(b.get('id', '')).split('|')[1] if '|' in str(b.get('id', '')) else None
        return PROPS_SPLIT.get(mk, b.get('rule'))
    return b.get('rule')


def tennis_level(ev):
    """ATP main / WTA main / Challenger / ITF / Qualifying / Team event / Unknown from the tracker's event record (data/tennis/events.json),
    the same rules as sharp/research/tennis_levels.py step 2. Only an ESPN ATP main-draw match is 'ATP main'."""
    if not ev: return 'Unknown'
    tn = (ev.get('tournament') or '').lower(); rd = (ev.get('round') or '').lower(); tour = (ev.get('tour') or '').lower()
    if 'billie jean king' in tn or 'davis' in tn: return 'Team event'
    if 'qualif' in rd or '- qualifiers' in tn: return 'Qualifying'
    if 'challenger' in tn or 'wta 125' in tn: return 'Challenger'
    if tour == 'itf' or 'itf' in tn: return 'ITF'
    if ev.get('source') == 'espn' and tour == 'atp': return 'ATP main'
    if ev.get('source') == 'espn' and tour == 'wta': return 'WTA main' if 'wta finals' in tn else 'WTA (main or 125: not separable here)'
    return 'Unknown'


def load_tennis_events(root):
    try: return json.load(open(os.path.join(root, 'data', 'tennis', 'events.json')))
    except Exception: return {}


def load_tennis_levels(root):
    """(kalshi: event_id -> level from the Kalshi market series, hist: bet_log row id -> level from the 12/9 research rows)."""
    K = {}
    try:
        for t, m in json.load(open(os.path.join(root, 'data', 'kalshi', 'fast_meta_tennis.json'))).items():
            lv = K_SERIES.get(t.split('-')[0])
            if not lv or m.get('sport') != 'tennis': continue
            if 'qualif' in str(m.get('title') or '').lower(): lv = 'Qualifying'
            ev = str(m.get('event_id'))
            if 'Qualifying' in (K.get(ev), lv): K[ev] = 'Qualifying'; continue      # 12/19: one market titled qualifying (set-1 titles often are not): the lower level wins
            K[ev] = lv if K.get(ev) in (None, lv) else 'Unknown'      # series disagree -> Unknown (paper)
    except Exception: pass
    H = {}; HT = {}
    try:
        for r in json.load(open(os.path.join(root, 'data', 'research', 'tennis_levels_1209_rows.json'))):
            H[r['id']] = r.get('level')
            if r.get('tournament'): HT[r['id']] = r['tournament']      # 12/20: a named tournament for the whole-history check
    except Exception: pass
    S, err = {}, None
    try: S = read_level_store(root)                                 # 12/29: event_id -> {level, src, start, game, seen}
    except LevelStoreError as e: S, err = {}, str(e)                # R2 (review 7): readers carry on without the store (labels fail closed); 'seen_error' is for the caller to alert on
    return dict(kalshi=K, hist=H, hist_tn=HT, seen=S, seen_error=err)


class LevelStoreError(ValueError):
    """R2 (review 7): data/tennis/levels_seen.json exists but cannot be used (not JSON, merge-conflict marker, not an object)."""


def read_level_store(root):
    """The permanent level store as a dict. No file yet -> {}. A file that is there but damaged -> LevelStoreError (never an empty store)."""
    path = os.path.join(root, 'data', 'tennis', 'levels_seen.json')
    if not os.path.exists(path): return {}
    try: S = json.load(open(path))
    except Exception as e: raise LevelStoreError(f'{path}: unreadable ({type(e).__name__}: {e})')
    if not isinstance(S, dict) or not all(isinstance(v, dict) for v in S.values()): raise LevelStoreError(f'{path}: not an object of objects')
    return S


def main_round(rd):
    """12/29: True only for an ESPN round name that is main draw ('Round 1', 'Quarterfinal', 'Group Stage', ...); qualifying or empty -> False."""
    rd = str(rd or '').lower()
    return bool(rd) and 'qualif' not in rd and any(k in rd for k in MAIN_ROUND_WORDS)


def remember_levels(root, rows, now=None):
    """12/29: after stamping, keep the first definite level per tennis event in data/tennis/levels_seen.json. A lower level always replaces a main one;
    a main level never replaces a lower one; 'Unknown', the ESPN women's "main or 125" answer and answers that came from this store are never written.
    Returns how many entries changed. Raises LevelStoreError, writing nothing, when the file on disk is damaged (R2)."""
    path = os.path.join(root, 'data', 'tennis', 'levels_seen.json')
    S = read_level_store(root)              # R2 (review 7): a damaged file raises LevelStoreError here; nothing is written, the old file is left as it is
    n = 0
    for b in rows:
        lv, src = b.get('tour_level'), str(b.get('tour_level_src') or '')
        if not b.get('event_id') or not lv or lv == 'Unknown' or str(lv).startswith(WTA_UNSEPARABLE) or src.startswith('seen'): continue      # R2 (review 1): "main or 125" is "don't know yet", not a lower level
        k = str(b['event_id']); old = S.get(k)
        slam = {'slam': b['slam']} if b.get('slam') and lv in TENNIS_LIVE_LEVELS else {}      # 12/29: the Slam name too, or a January Slam bet turns paper and leaves the record in February
        if old and slam and old.get('level') == lv and not old.get('slam'): old.update(slam); n += 1
        if old and (old.get('level') == lv or old.get('level') not in TENNIS_LIVE_LEVELS): continue      # same answer, or a lower level already on file
        S[k] = dict(level=lv, src=src, start=b.get('start'), game=b.get('game'), seen=now or b.get('flagged'), **slam); n += 1
    if n:
        tmp = path + '.tmp'; json.dump(S, open(tmp, 'w'), separators=(',', ':'), sort_keys=True); os.replace(tmp, path)
    return n


def _last(n):
    t = [w for w in ''.join(ch if ch.isalpha() or ch in " -'" else ' ' for ch in str(n or '').lower()).replace('-', ' ').split() if w not in ('n', 'a')]
    return t[-1] if t else ''


def _named_twin(ev, tennis_events):
    """12/10: a Pinnacle / Novig copy of a match often has no tournament name; find the same match (same two last names, start within 12h)
    in a record that names its tournament (ESPN), so its level can be read. Returns that record or {}."""
    if not ev: return {}
    names = {_last((ev.get('home_team') or {}).get('displayName') or ev.get('home')), _last((ev.get('away_team') or {}).get('displayName') or ev.get('away'))} - {''}
    if len(names) < 1: return {}
    try:
        from datetime import datetime
        t0 = datetime.fromisoformat(str(ev.get('start')).replace('Z', '+00:00'))
    except Exception: return {}
    for k, o in (tennis_events or {}).items():
        if o is ev or not o.get('tournament'): continue
        on = {_last((o.get('home_team') or {}).get('displayName') or o.get('home')), _last((o.get('away_team') or {}).get('displayName') or o.get('away'))} - {''}
        if not (names <= on if len(names) == 1 else names == on): continue
        try:
            if abs((datetime.fromisoformat(str(o.get('start')).replace('Z', '+00:00')) - t0).total_seconds()) > 12 * 3600: continue
        except Exception: continue
        return o
    return {}


def _slam_key(n):
    """A tournament name as SLAM_NAMES spells it: Pinnacle writes 'ATP Australian Open - R1'. Only the tour word and a main-draw round are dropped."""
    n = ' '.join(str(n).lower().split())
    return re.sub(r' - (?:r\d+|r(?:ound)? of \d+|round \d+|qf|sf|f|quarter-?finals?|semi-?finals?|finals?)$', '', re.sub(r'^(?:atp|wta) ', '', n))


def slam_name(b, tennis_events=None, levels=None):
    """12/29: the Grand Slam a tennis row belongs to ('Australian Open', ...), False when its event is named and is not one, None when nothing names it.
    Every name we hold (the match's own record, its named twin, the row) must be the same Slam. The kept store answers only when no record names it."""
    ev = (tennis_events or {}).get(str(b.get('event_id'))) or {}
    names = [n for n in (ev.get('tournament'), _named_twin(ev, tennis_events).get('tournament'), b.get('tournament')) if n]
    if names:
        got = {SLAM_NAMES.get(_slam_key(n)) for n in names}
        return got.pop() if len(got) == 1 and None not in got else False
    s = (((levels or {}).get('seen') or {}).get(str(b.get('event_id'))) or {}).get('slam')
    return s if s in SLAM_NAMES.values() else None


def row_level(b, tennis_events=None, levels=None):
    """Tour level of a tennis row: Kalshi market series first, then the 12/9 research rows, then the event record.
    12/10 (Sean, fail closed): from TENNIS_RESUME_FROM a main-tour answer also needs a NAMED main-draw tournament (on the row, its event
    record, or the same match in a named record); otherwise 'Unknown' (paper). Kalshi's KXATPMATCH also lists Next Gen, and Pinnacle
    copies of Challenger / Next Gen matches arrive as tour 'ATP' with no tournament.
    12/20 (Sean, [records tennis nhl]: "No Challenger matches in record"): the named-tournament check covers the WHOLE history, not only rows
    from TENNIS_RESUME_FROM; the 12/9 research row's tournament (its Kalshi title) also counts as a name."""
    if b.get('id') in QUAL_FIX_1229: return 'Qualifying', 'fix_1229'
    lv, src = _row_level(b, tennis_events, levels)
    seen = ((levels or {}).get('seen') or {}).get(str(b.get('event_id'))) or {}
    if seen.get('level') and seen['level'] not in TENNIS_LIVE_LEVELS and lv in TENNIS_LIVE_LEVELS + ('Unknown',):
        return seen['level'], 'seen:' + str(seen.get('src') or '')                     # a lower level once on file always wins
    if lv in TENNIS_LIVE_LEVELS:
        ev = (tennis_events or {}).get(str(b.get('event_id'))) or {}
        tw = _named_twin(ev, tennis_events)
        if not (ev.get('tournament') or b.get('tournament') or ((levels or {}).get('hist_tn') or {}).get(b.get('id'))
                or tw.get('tournament')):
            if seen.get('level') == lv: return lv, 'seen:' + str(seen.get('src') or '')      # R5 (review R4): a Pinnacle-made record leaves events.json after 3 days, Kalshi's list lasts 14: verified while it was readable
            return 'Unknown', f'{src}: tournament unverified'
        if (b.get('start') or '') >= TENNIS_ROUND_FROM:
            rounds = [r for r in (ev.get('round') if ev.get('source') == 'espn' else None, tw.get('round') if tw.get('source') == 'espn' else None) if r]
            if not any(main_round(r) for r in rounds):
                if seen.get('level') == lv: return lv, 'seen:' + str(seen.get('src') or '')        # verified while the round was readable
                return 'Unknown', f'{src}: draw round unverified'
    elif seen.get('level') and ((lv == 'Unknown' and src != 'kalshi') or str(lv).startswith(WTA_UNSEPARABLE)):
        # R2 (review 2): inputs rolled off (Kalshi's list after 14 days leaves a women's row at "main or 125" before ESPN's goes at 21): keep the answer we had.
        # R2 (review 3): an 'Unknown' that Kalshi itself gave (two series disagree on the match) is a real answer and is never overridden by the store.
        return seen['level'], 'seen:' + str(seen.get('src') or '')
    return lv, src


def _row_level(b, tennis_events=None, levels=None):
    L = levels or {}
    ev = (tennis_events or {}).get(str(b.get('event_id'))) or {}
    tw = _named_twin(ev, tennis_events) if not (ev.get('tournament') or b.get('tournament')) else {}
    # 12/10 (Kirk): Next Gen ATP Finals is not regular main-draw play (sets to 4 games, no-ad): the set-1 / serve models were fit on standard
    # scoring, so it is 'Exhibition' (paper) whatever Kalshi's series says. Flagged to Sean.
    txt = f"{ev.get('tournament') or ''} {b.get('tournament') or ''} {ev.get('round') or ''} {tw.get('tournament') or ''} {tw.get('round') or ''}".lower()
    if 'next gen' in txt: return 'Exhibition', 'event'
    # 12/10 (Sean: Challenger rows showed as ATP on the board): any source that names a lower level wins over a main-tour series, so a
    # mislabelled Kalshi / Pinnacle row can never read as main draw. Fail closed: only positive main-draw evidence makes 'ATP/WTA main'.
    lower = ('Team event' if any(k in txt for k in TEAM_WORDS) else 'Qualifying' if 'qualif' in txt else 'Challenger' if ('challenger' in txt or 'wta 125' in txt or 'canberra' in txt)      # R2 (review 5): Workday Canberra International is a WTA 125 that ESPN lists unmarked
             else 'ITF' if ('itf' in txt or 'futures' in txt) else 'Exhibition' if any(k in txt for k in EXHIBITION_WORDS) else 'Juniors' if 'junior' in txt else None)
    lv = (L.get('kalshi') or {}).get(str(b.get('event_id')))
    if lv and lv not in TENNIS_LIVE_LEVELS: return lv, 'kalshi'
    if lower: return lower, 'event'
    if lv: return lv, 'kalshi'
    lv = (L.get('hist') or {}).get(b.get('id'))
    if lv: return lv, 'research_1209'
    return tennis_level((tennis_events or {}).get(str(b.get('event_id')))), 'event'


def is_tennis_row(b, lane=None):
    """12/20: a row of one of OUR tennis lanes (tennis_* rules, or a sharp flag on a tennis match). Expert tails are not lanes."""
    lane = lane if lane is not None else lane_of(b)
    return str(lane or '').startswith('tennis') or (b.get('src') == 'sharp' and str(b.get('sport') or '').lower() == 'tennis')


def is_main_draw(level):
    """True only for a verified ATP/WTA main-draw level (12/10, fail closed: Unknown / unverifiable / Exhibition / Challenger -> False)."""
    return level in TENNIS_LIVE_LEVELS


def apply(b, tennis_events=None, levels=None):
    """Set the lane-reset call on one bet_log row (call after the row's own category is set and its start is reconciled).
    Touches only: PAPER_ALWAYS and RETIRED lanes (every row -> 'paper P'), PROMOTED lanes (games from LANE_RESET_FROM -> live at 0.25u, tennis
    at ATP main only), and the NHL props split (b['lane'] names the split lane; the row keeps its call). Every other row is left as it was.
    Marks b['lane'], b['lane_tier'] ('live' / 'paper' / 'retired'), b['lane_why'] on the rows it touches."""
    lane = lane_of(b)
    if lane is None:
        sl = signal_lane(b)                                         # 12/29 [bet back paper]: label only; the row stays a watch row (size 0, never a bet)
        if sl: b['lane'] = sl; b['lane_tier'] = 'paper'; b['lane_why'] = PAPER_SIGNAL_LANES_1229[sl]
        return b
    if is_tennis_row(b, lane):                                      # 12/20 [records tennis nhl]: every tennis row, whole history, gets its tour level
        lv, src = row_level(b, tennis_events, levels); b['tour_level'] = lv; b['tour_level_src'] = src
        b['slam'] = slam_name(b, tennis_events, levels)             # 12/29: Grand Slam name / False / None (unknown = not a Slam bet)
        if lane == 'tennis_hot_fav' and b['slam'] and lv in TENNIS_LIVE_LEVELS and (b.get('start') or '') >= HOT_FAV_SLAM_FROM: lane = HOT_FAV_SLAM
    if lane in NO_ALERT_LANES: b['alert_off'] = True                # 12/16: every row (history too) is flagged no-alert; its call is untouched
    if b.get('src') == 'sharp' and is_tracked(lane):                # 12/19 [sharp tracked]: label only; the row's own call and size are untouched
        b['lane'] = lane; b['lane_tier'] = 'tracked'; b['lane_why'] = TRACKED_WHY
        return b
    if lane in PROPS_SPLIT.values(): b['lane'] = lane
    if lane in RETIRED:
        b['lane'] = lane; b['lane_tier'] = 'retired'; b['lane_why'] = RETIRED[lane]; b['retired'] = True; b['cat'] = 'paper P'
        return b
    if lane in PAPER_ALWAYS:
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = PAPER_ALWAYS[lane]; b['cat'] = 'paper P'
        return b
    if lane in SUBLANE_PAPER_1217:                                   # 12/17 4:30 PM: threes favourite-side rows, every row paper
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = SUBLANE_PAPER_1217[lane]; b['cat'] = 'paper P'
        return b
    if lane in PAPER_LANES_1217 and not (lane in PILOT_1217 and b.get('pilot_live') is True):      # 12/17: the nine paper lanes, every row (pilot rows stamped live excepted)
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = PAPER_LANES_1217[lane]; b['cat'] = 'paper P'
        return b
    if str(lane).startswith('tennis'):     # 12/9 23:40 (Sean): below ATP/WTA main draw = paper; 12/20 (Sean): every tennis lane, WHOLE history, Unknown = paper
        lv = b.get('tour_level')
        if lv not in TENNIS_LIVE_LEVELS:
            b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = f'paper: not ATP/WTA tour (tour level {lv}; tennis counts ATP/WTA tour-level matches only)'; b['cat'] = 'paper P'
            return b
    if (b.get('start') or '') < LANE_RESET_FROM: return b          # earlier games keep the call they had
    if (b.get('start') or '') >= LANES_1219_FROM and lane in MOVED_TO_PAPER_1219:      # 12/19 (Sean): SOG unders to paper
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = MOVED_TO_PAPER_1219[lane]; b['cat'] = 'paper P'
        return b
    if (b.get('start') or '') >= PAPER_1218_FROM and lane in MOVED_TO_PAPER_1218:
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = MOVED_TO_PAPER_1218[lane]; b['cat'] = 'paper P'
        return b
    # 12/16 (Sean, go 1-3): games from PAPER_1216_FROM. Sharp flags keep cat (it names the lane: '<grade> <sport>'); everything else -> 'paper P'
    if (b.get('start') or '') >= PAPER_1216_FROM and (lane in MOVED_TO_PAPER_1216 or lane in NO_ALERT_LANES):
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = MOVED_TO_PAPER_1216.get(lane) or NO_ALERT_LANES[lane]
        if b.get('src') != 'sharp': b['cat'] = 'paper P'
        return b
    # 12/17 (Sean, TRACKER_REEVAL_2026-12-16): games from PAPER_1217_FROM -> paper; earlier games keep their call
    if (b.get('start') or '') >= PAPER_1217_FROM and lane in MOVED_TO_PAPER_1217 and not (lane in RELIVE_1217 and (b.get('start') or '') >= RELIVE_1217[lane]):
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = MOVED_TO_PAPER_1217[lane]; b['cat'] = 'paper P'
        return b
    if (b.get('start') or '') >= PAPER_1229_FROM and lane in MOVED_TO_PAPER_1229:      # 12/29 (Sean): earlier matches keep the call they had
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = MOVED_TO_PAPER_1229[lane]; b['cat'] = 'paper P'
        return b
    if lane in MOVED_TO_PAPER:
        b['lane'] = lane; b['lane_tier'] = 'paper'; b['lane_why'] = MOVED_TO_PAPER[lane]; b['cat'] = 'paper P'
        return b
    spec = PROMOTED.get(lane)
    if not spec: return b                                           # pre-reset live lanes and paper lanes keep their own call
    if (b.get('start') or '') < spec.get('start_from', ''): return b
    b['lane'] = lane
    lv = (b.get('tour_level') or row_level(b, tennis_events, levels)[0]) if spec.get('levels') else None
    if not spec.get('levels') or lv in spec['levels']:
        b['lane_tier'] = 'live'; b['lane_why'] = spec.get('why', 'live 12/9 (Sean list, passed the n >= 30 / CI gate)') + (f'; tour level {lv}' if lv else ''); b['cat'] = spec['cat']
    else:
        b['lane_tier'] = 'paper'; b['lane_why'] = f'paper 12/9: tour level {lv} is not eligible (only {", ".join(spec["levels"])})'
    return b


# 8. 12/9 23:40 ET (Sean): size UP live props: 0.5u (to win 0.5u on favourites, risk 0.5u on plus money), rows flagged from PROPS_HALF_FROM.
# Per-order $800 cap (tools/betting/venues_enabled.json) unchanged. Records are kept at 1u flat (bet_log units_1u), apart from real stakes.
PROPS_LIVE_SIZE = 0.5
PROPS_HALF_FROM = '2026-12-10T06:00:00Z'


# 12/18 ~2:30 AM ET (Sean: "SOG 0.25u"; workspace memory [sog size]): NHL shots-on-goal unders go from the 0.5u props default to 0.25u for
# rows flagged from SOG_QUARTER_FROM. Earlier rows keep the 0.5u they were bet at (PROPS_LANE_SIZE_BEFORE). Records stay 1u flat.
SOG_LANE = 'nhl_sog_under_gap'
SOG_QUARTER_FROM = '2026-12-18T07:30:00Z'      # 2:30 AM ET Fri 12/18 (no NHL game between the change and this time)
PROPS_LANE_SIZE[SOG_LANE] = 0.25
PROPS_LANE_SIZE_BEFORE = {SOG_LANE: (SOG_QUARTER_FROM, PROPS_LIVE_SIZE)}     # lane -> (from, size for rows flagged before it)


def prop_size_u(lane, flagged=None):
    """Live props size in units: the lane's override (PROPS_LANE_SIZE, 12/10: nfl_pass_td_gap + nhl_assists_gap 0.25u; 12/18: SOG 0.25u)
    or the 0.5u props default. With a flag time before a lane's PROPS_LANE_SIZE_BEFORE cutoff, the size that row was bet at."""
    b = PROPS_LANE_SIZE_BEFORE.get(lane)
    if b and isinstance(flagged, str) and flagged and flagged < b[0]: return b[1]
    return PROPS_LANE_SIZE.get(lane, PROPS_LIVE_SIZE)


def size(b, size_now):
    """The row's size after the reset: 0.5u for a live props row flagged from PROPS_HALF_FROM, the live size for a promoted lane row, else unchanged.
    12/18: a pilot row with a stamped stake (stake_u, e.g. 0.25u for a stacked dog-B2B threes teammate) uses it."""
    su = b.get('stake_u')
    if (b.get('src') == 'props' and b.get('pilot_live') is True and isinstance(su, (int, float)) and not isinstance(su, bool) and 0 < su <= PROPS_LIVE_SIZE
            and size_now and size_now > 0 and not str(b.get('cat') or '').startswith('paper')): return su
    if (b.get('src') == 'props' and size_now and size_now > 0 and not str(b.get('cat') or '').startswith('paper')
            and live_at(lane_of(b), b.get('start')) and (b.get('flagged') or '') >= PROPS_HALF_FROM): return prop_size_u(lane_of(b), b.get('flagged'))
    if b.get('lane_tier') == 'live': return LANE_SIZE.get(b.get('lane'), LIVE_SIZE)
    return size_now


# 17. 12/19 (Sean, corrected the same night): "records follow the lane's CURRENT status, applied to its WHOLE history". THE RECORD = every
# graded row of a lane that is LIVE NOW (LIVE_LANES), whatever its call was when it was graded: rows from before it went live, from a
# paper stretch, and from its live stretches all count (NHL assists counts everything). A lane that is paper or retired NOW has its whole
# history out of the record (shown under 'Paper / retired (not counted)'). Records move as systems move: promote a lane later and its full
# history joins the record; demote it and it all leaves, on the next bet_log build with no other edit. Records stay 1u flat.
# Never in the record, whatever the lane: watch signals; tennis rows below ATP/WTA main draw (a tour-level slice, not the lane); duplicate
# rows (a second threes row on one player / stat / side, a threes row that yielded to the live pilot on the same bet); sub-lanes of their
# own (the threes favourite side, the 3 PT B2B Under Trim) follow their own status (paper).
NOT_A_RECORD_ROW = ('dup_player', 'yielded_to_pilot')
# 12/19 (Sean, [assists record]: "change the NHL assists record to whatever it would be narrowed with the new rule"): a live lane's record
# is its whole history FILTERED BY ITS CURRENT ENTRY RULE. The loader that knows a lane's flag-time prices stamps rule_now_ok on each row
# (props_paper_lanes.rule_now: fresh Pinnacle + strict edge, and for nhl_assists_gap Shin EV >= 4%; props_paper_1217.rule_now: the pilot
# lanes' per-row checks, incl. the 3 PT B2B Under Trim). rule_now_ok False -> out of the record, paper or live at the time. A row with no
# stamp is judged by the rest of this section only. Automatic: tighten a lane's rule in its rule_now and the next build re-scores history.
# Not applied yet: nba_threes_under_gap's underdog-only rule (12/17) - rows before it carry no favourite/underdog stamp (needs Sean's call).


def record_lane(b):
    """The lane a row is judged under for the record: the split / sub-lane apply() set, else lane_of()."""
    return b.get('lane') or lane_of(b)


def in_record(b):
    """(True/False, why) for one bet_log row (after apply()). See section 17."""
    lane = record_lane(b)
    if lane in PAPER_SIGNAL_LANES_1229:      # 12/29 [bet back paper]: a market signal that is a paper lane now: its whole history is out
        return False, f'lane is paper or retired now ({PAPER_SIGNAL_LANES_1229[lane]}); its whole history is out of the record (Sean 12/19)'
    if lane is None or b.get('cat') in ('watch', 'sharp watch'): return False, 'watch signal: never in the record'
    if not counts_in_record(lane):
        why = (RETIRED.get(lane) or PAPER_ALWAYS.get(lane) or MOVED_TO_PAPER.get(lane) or MOVED_TO_PAPER_1216.get(lane) or MOVED_TO_PAPER_1217.get(lane)
               or MOVED_TO_PAPER_1218.get(lane) or MOVED_TO_PAPER_1219.get(lane) or MOVED_TO_PAPER_1229.get(lane) or PROPS_TO_PAPER_1210.get(lane) or NO_ALERT_LANES.get(lane) or PAPER_LANES_1217.get(lane) or SUBLANE_PAPER_1217.get(lane) or PAPER_LANES_1219.get(lane) or 'not a live lane')
        return False, f'lane is paper or retired now ({why}); its whole history is out of the record (Sean 12/19)'
    if is_tennis_row(b, lane) and b.get('tour_level') not in TENNIS_LIVE_LEVELS:      # 12/20 (Sean): ATP/WTA tour only, every tennis lane, whole history
        return False, f"not ATP/WTA tour (tour level {b.get('tour_level') or 'Unknown'}): tennis records count ATP and WTA tour-level matches only (Sean 12/20)"
    # (12/20: the old test here, 'tour level' anywhere in lane_why, also matched the LIVE note 'live 12/9 ...; tour level ATP main', so a
    # verified main-draw row from 12/10 on would have been dropped; the level check above replaces it.)
    for k in NOT_A_RECORD_ROW:
        if b.get(k): return False, 'duplicate of another row on the same bet'
    # 12/19 ~8:45 PM (Sean): a live prop row the placer scratched on the player's own Kalshi line, or could not get down because of the
    # market, is kept on paper with the reason and is not in the record (sharp/record_outcomes.py; a fill always wins there).
    if b.get('record_off') in ('scratched', 'not_fillable'):
        return False, f"{b.get('record_off_why') or b['record_off']}; kept on paper, not in the record (Sean 12/19)"
    if b.get('rule_now_ok') is False:
        return False, f"fails the lane's current entry rule ({b.get('rule_now_why') or 'see rule_now'}); out of the record (Sean 12/19)"
    return True, None


def stamp_record(b):
    """Write in_record / rec_lane (and record_why when out) on a row. bet_log calls it for every row after board_status()."""
    ok, why = in_record(b)
    b['in_record'] = ok; b['rec_lane'] = record_lane(b)
    if why and not ok: b['record_why'] = why
    else: b.pop('record_why', None)
    return b
