"""12/9 lane reset (sharp/lane_tiers.py, sharp/research/lane_stats.py, systems.prior_pending, stale_book retirement).
Run: python3 -m unittest tests.test_lane_reset_1209"""
import os, sys, json, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT
from sharp.research.lane_stats import record, promote_decision, flat1

AFTER = '2026-12-20T00:00:00Z'; BEFORE = '2026-11-20T00:00:00Z'


def row(**k):
    b = dict(id='x', src='system', cat='lean C', rule='r', sport='nhl', event_id='1', start=AFTER, price=0.5, won=None, size=0.25)
    b.update(k); return b


class Gate(unittest.TestCase):
    def test_planted_negative_n12_lane_is_flagged_not_live(self):
        """Outside check: a fake n=12 lane on the promote list, every bet a winner, must come back 'flag to Sean'."""
        fake = [dict(price=0.5, won=1, event_id=str(i)) for i in range(12)]
        rec = record(fake, cluster='event_id')
        self.assertEqual(rec['n'], 12); self.assertGreater(rec['roi'], 0)
        dec, why = promote_decision(rec)
        self.assertEqual(dec, 'flag to Sean'); self.assertIn('n under 30', why)

    def test_ci_centered_below_zero_is_flagged(self):
        rows = [dict(price=0.5, won=1 if i % 3 == 0 else 0, event_id=str(i)) for i in range(60)]   # 20-40 at even money
        dec, why = promote_decision(record(rows, cluster='event_id'))
        self.assertEqual(dec, 'flag to Sean'); self.assertIn('centered below 0', why)

    def test_passing_lane_goes_live_unless_its_real_money_rows_fail(self):
        good = [dict(price=0.5, won=1 if i % 5 else 0, event_id=str(i)) for i in range(60)]
        bad = [dict(price=0.5, won=1 if i % 3 == 0 else 0, event_id=str(i)) for i in range(40)]
        self.assertEqual(promote_decision(record(good))[0], 'live')
        self.assertEqual(promote_decision(record(good), record(bad))[0], 'flag to Sean')
        self.assertEqual(promote_decision(record(good), record(bad[:12]))[0], 'live')      # under 30 real rows: the paper record decides

    def test_unit_rule(self):
        w, r = flat1(0.6, 1); self.assertEqual(w, 1.0); self.assertAlmostEqual(r, 1.5); self.assertEqual(flat1(0.4, 0), (-1.0, 1.0))   # favourite to win 1u; plus money risk 1u

    def test_live_lanes_match_the_committed_decision_table(self):
        D = json.load(open(os.path.join(ROOT, 'data', 'research', 'lane_reset_1209.json')))
        self.assertEqual(sorted(LT.LIVE_LANES), sorted((((set(D['live_set']) - set(LT.MOVED_TO_PAPER)) | (set(LT.PROPS_LIVE_1209) - set(LT.PROPS_TO_PAPER_1210)) | {'tennis_serve_fav'}) - set(LT.MOVED_TO_PAPER_1216) - (set(LT.MOVED_TO_PAPER_1217) - set(LT.RELIVE_1217)) | set(LT.PILOT_1217) | set(LT.LIVE_1218) | set(LT.LIVE_1228)) - set(LT.MOVED_TO_PAPER_1218) - set(LT.MOVED_TO_PAPER_1219) - set(LT.MOVED_TO_PAPER_1229) | {LT.HOT_FAV_SLAM}))   # 12/19: SOG unders -> paper   # 12/18 8 PM: NBA under small-drop slice -> paper   # 12/18: + NFL rain under   # 12/17 later: assists re-live + 3 pilots   # 12/17: 3 lanes -> paper   # 12/16 go 1-3: flow -> paper   # 12/9 23:40: + serve fav (ATP/WTA main)   # 12/9: Sean's move-to-paper call + 3 prop lanes live

    def test_live_set_is_pre_reset_live_plus_two_promotions_minus_the_two_curves(self):
        """Check (b), 12/9 correction: LIVE_LANES = the lanes live before the reset (read off main's board, recorded in the decision table)
        + kalshi_nhl_flow + tennis_fs_fav - cfb_q1_under_curve - nhl_p3_under_curve, with nhl_prop_under_gap split into saves / SOG unders."""
        D = json.load(open(os.path.join(ROOT, 'data', 'research', 'lane_reset_1209.json')))
        pre = (set(D['pre_reset_live']) - {'nhl_saves_under_gap', 'nhl_sog_under_gap'}) | {'nhl_prop_under_gap'}   # the table lists the split lanes
        self.assertEqual(set(LT.PRE_RESET_LIVE), pre)
        want = (((pre | {'kalshi_nhl_flow', 'tennis_fs_fav'}) - {'cfb_q1_under_curve', 'nhl_p3_under_curve', 'nhl_prop_under_gap'} | {'nhl_saves_under_gap', 'nhl_sog_under_gap'}) - set(LT.MOVED_TO_PAPER)) | (set(LT.PROPS_LIVE_1209) - set(LT.PROPS_TO_PAPER_1210)) | {'tennis_serve_fav'}
        want -= set(LT.MOVED_TO_PAPER_1216)                         # 12/16 (Sean, go 1-3): kalshi_nhl_flow -> paper
        want -= set(LT.MOVED_TO_PAPER_1217)                         # 12/17 (Sean): nhl_pl_dog_bigml, nfl_pass_td_gap, nhl_assists_gap -> paper
        want |= set(LT.RELIVE_1217) | set(LT.PILOT_1217)            # 12/17 later (Sean): assists re-live (Shin), three 0.1u pilots
        want |= set(LT.LIVE_1228)                                   # 12/28 (Sean): NFL cold home live 0.25u
        want |= set(LT.LIVE_1218)                                   # 12/18 (Sean): NFL rain under live 0.25u
        want -= set(LT.MOVED_TO_PAPER_1218)                         # 12/18 (Sean): nba_under_good_home_over_small -> paper
        want -= set(LT.MOVED_TO_PAPER_1219)                         # 12/19 (Sean): nhl_sog_under_gap -> paper
        want = want - set(LT.MOVED_TO_PAPER_1229) | {LT.HOT_FAV_SLAM}      # 12/29 (Sean): serve favourite -> paper; hot favourite live at Grand Slams
        self.assertEqual(set(LT.LIVE_LANES), want)
        self.assertNotIn('nhl_p3_under_curve', LT.LIVE_LANES); self.assertNotIn('stale_book', LT.LIVE_LANES)
        for lane in LT.LIVE_LANES:                                  # tennis: ATP/WTA main draw only (12/9 23:40 ET)
            if lane.startswith('tennis_'): self.assertEqual(LT.PROMOTED[lane]['levels'], ('ATP main', 'WTA main'))
        self.assertNotIn('tennis_serve_dog', LT.LIVE_LANES)


class Tiers(unittest.TestCase):
    def test_promoted_lane_is_live_at_quarter_unit_from_the_reset(self):
        b = LT.apply(row(src='paper', cat='paper P', rule='kalshi_nhl_flow', start='2026-12-12T00:00:00Z'))   # 12/16: games from PAPER_1216_FROM are paper
        self.assertEqual((b['lane_tier'], b['cat']), ('live', 'lean C')); self.assertEqual(LT.size(b, 0.25), 0.25)

    def test_earlier_games_keep_their_call(self):
        b = LT.apply(row(src='paper', cat='paper P', rule='kalshi_nhl_flow', start=BEFORE))
        self.assertEqual(b['cat'], 'paper P'); self.assertNotIn('lane_tier', b)

    def test_pre_reset_live_lanes_keep_their_call(self):
        for rule, cat in (('xch_homedog_fade', 'lean C'), ('wind1014', 'system A'), ('nba_threes_under_gap', 'lean C'), ('nba_1h_under_hot_over', 'system B'),
                          ('bounce15_1h', 'system B'), ('nhl_p1_spread_curve', 'lean C')):
            b = LT.apply(row(rule=rule, cat=cat))
            self.assertEqual(b['cat'], cat, rule); self.assertNotIn('lane_tier', b); self.assertEqual(LT.size(b, 0.25), 0.25)
        b = LT.apply(row(src='sharp', cat='sharp A', sport='soccer', rule='a top-50 account'))
        self.assertEqual(b['cat'], 'sharp A'); self.assertEqual(LT.size(b, 0.25), 0.25)

    def test_paper_rules_stay_paper(self):
        for rule in ('nhl_bounce_home_ml', 'nba_badteams_under', 'cfb_day_over', 'tennis_hot_dog'):
            b = LT.apply(row(rule=rule, cat='paper P'))
            self.assertEqual(b['cat'], 'paper P', rule)
            if rule.startswith('tennis'): self.assertEqual(b['lane_tier'], 'paper', rule)   # 12/10: every tennis lane is level-gated (fail closed)
            else: self.assertNotIn('lane_tier', b)

    def test_nhl_props_split_into_two_live_lanes(self):
        sog = LT.apply(row(src='props', rule='nhl_prop_under_gap', id='pr:abc|player_shots_on_goal|X|2.5'))
        sv = LT.apply(row(src='props', rule='nhl_prop_under_gap', id='pr:abc|player_total_saves|Y|27.5'))
        self.assertEqual((sog['lane'], sv['lane']), ('nhl_sog_under_gap', 'nhl_saves_under_gap'))
        self.assertEqual((sog['cat'], sv['cat']), ('lean C', 'lean C'))
        self.assertIn('nhl_saves_under_gap', LT.LIVE_LANES); self.assertNotIn('nhl_sog_under_gap', LT.LIVE_LANES)      # 12/19 (Sean): SOG to paper

    def test_part6_lanes_are_paper_in_every_row(self):
        for rule in ('cfb_q1_under_curve', 'nhl_p3_under_curve'):
            b = LT.apply(row(src='curve', rule=rule, cat='system A', start='2026-10-01T00:00:00Z'))
            self.assertEqual(b['cat'], 'paper P')

    def test_stale_book_is_retired_and_history_kept(self):
        b = LT.apply(row(src='paper', cat='paper P', rule='stale_book', start=BEFORE, won=1))
        self.assertTrue(b['retired']); self.assertEqual(b['won'], 1)
        src = open(os.path.join(ROOT, 'sharp', 'stale_live.py')).read()
        self.assertIn("if 'stale_book' in RETIRED", src)

    def test_tennis_first_set_favourite_live_only_at_atp_main(self):
        ev = {'1': dict(source='espn', tour='atp', tournament='Some ATP 250', round='Round 1'),
              '2': dict(source='pinnacle', tour='ATP', tournament='ATP Challenger Lima - R1'),
              '3': dict(source='espn', tour='atp', tournament='Some ATP 250', round='Qualifying 1st Round'),
              '4': dict(source='espn', tour='wta', tournament='Open Angers'), '5': None}
        out = {k: LT.apply(row(src='tennis', cat='paper P', rule='tennis_fs_fav', event_id=k), ev)['cat'] for k in ev}
        self.assertEqual(out, {'1': 'tennis', '2': 'paper P', '3': 'paper P', '4': 'paper P', '5': 'paper P'})
        b = LT.apply(row(src='tennis', cat='paper P', rule='tennis_serve_dog', event_id='1'), ev)
        self.assertEqual(b['cat'], 'paper P')                       # serve dog: paper at every level

    def test_watch_rows_untouched(self):
        b = LT.apply(row(src='watch', cat='watch', rule='Kalshi move'))
        self.assertNotIn('lane_tier', b)

    def test_reset_starts_after_the_merge(self):
        self.assertGreaterEqual(LT.LANE_RESET_FROM, '2026-12-10T05:00:00Z')   # 12/9: after the merge (landed ~03:30Z), before 10 AM ET


class MovedToPaper1209(unittest.TestCase):
    """12/9 21:40 ET (Sean on the 16 move-to-paper candidates: "some yes, not all, not soccer"; Kirk's pick)."""
    LIVE = {'awfuldog', 'bounce15_1h', 'cbb_1h_total_curve', 'cbb_bigloss_vs_top5', 'cbb_under_good_over_drop', 'cfb_homefav_7510_under',
            'cfb_hot_over_low_total', 'cfb_road_streak_dog', 'cfb_wind14', 'mma_steam_fav', 'mnf_1h', 'nba_1h_under_hot_over',
            'nba_threes_under_gap', 'nba_under_good_home_over', 'nfl_home_dog_7510', 'nhl_early_home_fav_qual',
            'nhl_p1_spread_curve', 'nhl_pl_fav_gap', 'nhl_pl_fav_strong_opp', 'nhl_saves_under_gap',      # 12/19 (Sean): nhl_sog_under_gap -> paper
            'sharp A soccer', 'sharp B nba', 'sharp B soccer', 'tennis_fs_fav', 'vrest8_1h', 'wind1014', 'wind1014_1h', 'wind1014_cold', 'xch_homedog_fade',
            # 12/9 23:25 ET (Sean): nhl_assists_gap / nfl_pass_td_gap live; 12/10: nba_points_under_gap -> paper; 12/17 (Sean): assists, pass TDs, nhl_pl_dog_bigml -> paper
            'tennis_hot_fav_slam',                                                 # 12/29 (Sean): Grand Slams only, 0.1u; tennis_serve_fav -> paper
            #                                              # 12/9 23:40 ET (Sean): live at ATP/WTA main draw; 12/16: kalshi_nhl_flow -> paper
            # 12/17 ~11:00 ET (Sean): nhl_assists_gap back live (Shin rule); three 0.1u pilots
            'nhl_assists_gap', 'nba_threes_under_dog_b2b',      # 12/17 r2: reb/ast pilots back to paper
            'nba_reb_under_star_home_or_dog',                    # 12/18 (Sean, [b2b stack size]): rebounds unders LIVE pilot at 0.25u
            'nfl_cold_home',                                     # 12/28 (Sean, "implement this immediately"): sharp/cold_home.py
            'nfl_rain_under'}                                    # 12/18 (Sean, "NFL rain live at 0.25u yeah"): sharp/rain_under.py; 12/18 nba_under_good_home_over_small -> paper

    def test_live_lanes_exact_set(self):
        self.assertEqual(set(LT.LIVE_LANES), self.LIVE)

    def test_three_moved_lanes_are_paper_from_the_reset(self):
        self.assertEqual(set(LT.MOVED_TO_PAPER), {'cfb_tt_under_curve', 'cfb_road_dog_low_total', 'tennis_serve_dog'})
        for rule, cat in (('cfb_tt_under_curve', 'lean C'), ('cfb_road_dog_low_total', 'lean C'), ('tennis_serve_dog', 'tennis')):
            b = LT.apply(row(rule=rule, cat=cat))
            self.assertEqual((b['cat'], b['lane_tier']), ('paper P', 'paper'), rule)
            self.assertNotIn(rule, LT.LIVE_LANES)
            old = LT.apply(row(rule=rule, cat=cat, start=BEFORE), {'1': dict(source='espn', tour='atp', tournament='Some Main Tour Event')}, dict(kalshi={'1': 'ATP main'}))   # games before the reset keep their call (12/20: tennis needs a named tour event, whole history)
            self.assertEqual(old['cat'], cat, rule)

    def test_not_soccer_and_kept_lanes_stay_live(self):
        for lane in ('sharp A soccer', 'sharp B soccer', 'sharp B nba', 'nhl_saves_under_gap', 'nba_threes_under_gap',      # 12/19: SOG to paper
                     'xch_homedog_fade', 'bounce15_1h', 'vrest8_1h', 'cfb_homefav_7510_under', 'nhl_early_home_fav_qual', 'nhl_p1_spread_curve'):
            self.assertIn(lane, LT.LIVE_LANES, lane)
        b = LT.apply(row(src='sharp', cat='sharp B', sport='soccer', rule='acct'))
        self.assertEqual(b['cat'], 'sharp B')

    def test_props_stay_flat_quarter_unit(self):
        b = LT.apply(row(src='props', rule='nhl_prop_under_gap', id='pr:abc|player_total_saves|Y|27.5'))
        self.assertEqual(LT.size(b, 0.25), 0.25); self.assertEqual(LT.LIVE_SIZE, 0.25)


class TennisMainDraw1210(unittest.TestCase):
    """12/9 23:40 ET (Sean): tennis live at ATP/WTA main draw only; lower levels paper in every row; serve dog paper (ATP/WTA n 11 < 30)."""
    LV = dict(kalshi={'10': 'ATP main', '11': 'WTA main', '12': 'Challenger', '13': 'Qualifying'}, hist={'old-chal': 'Challenger', 'old-atp': 'ATP main'},
              hist_tn={'old-atp': '2026 ATP Paris Round Of 32'})     # 12/20: the research row's tournament name verifies a history row

    def test_fs_fav_and_serve_fav_live_at_atp_and_wta_main(self):
        for rule in ('tennis_fs_fav', 'tennis_serve_fav'):
            for ev in ('10', '11'):
                named = {ev: dict(source='espn', tour='atp', tournament='Some Main Tour Event')}   # 12/10: main draw needs a named tournament
                b = LT.apply(row(src='tennis', cat='paper P', rule=rule, event_id=ev), named, self.LV)
                self.assertEqual((b['cat'], b['lane_tier'], LT.size(b, 0.25)), ('tennis', 'live', 0.25), (rule, ev))
                u = LT.apply(row(src='tennis', cat='tennis', rule=rule, event_id=ev), {}, self.LV)   # Kalshi series alone, no tournament: paper (fail closed)
                self.assertEqual((u['cat'], u['lane_tier'], u['tour_level']), ('paper P', 'paper', 'Unknown'), (rule, ev))

    def test_lower_levels_paper_in_every_row(self):
        for ev in ('12', '13', '99'):
            b = LT.apply(row(src='tennis', cat='tennis', rule='tennis_fs_fav', event_id=ev), {}, self.LV)
            self.assertEqual(b['cat'], 'paper P', ev)
        old = LT.apply(row(id='old-chal', src='tennis', cat='tennis', rule='tennis_serve_dog', event_id='x', start=BEFORE), {}, self.LV)
        self.assertEqual(old['cat'], 'paper P')                                     # history: Challenger rows leave the live record
        keep = LT.apply(row(id='old-atp', src='tennis', cat='tennis', rule='tennis_serve_dog', event_id='x', start=BEFORE), {}, self.LV)
        self.assertEqual(keep['cat'], 'tennis')                                     # history: ATP main rows keep their call

    def test_serve_dog_paper_at_main_too_and_kalshi_beats_event_record(self):
        b = LT.apply(row(src='tennis', cat='tennis', rule='tennis_serve_dog', event_id='10'), {}, self.LV)
        self.assertEqual(b['cat'], 'paper P')
        ev = {'12': dict(source='espn', tour='atp', tournament='Some ATP 250', round='Round 1')}
        self.assertEqual(LT.row_level(row(event_id='12'), ev, self.LV)[0], 'Challenger')     # Kalshi first
        self.assertEqual(LT.row_level(row(event_id='12'), ev, {})[0], 'ATP main')            # event record fallback

    def test_next_gen_finals_is_paper(self):
        ev = {'10': dict(source='espn', tour='atp', tournament='Next Gen ATP Finals', round='Round Robin')}
        b = LT.apply(row(src='tennis', cat='tennis', rule='tennis_fs_fav', event_id='10'), ev, self.LV)
        self.assertEqual((b['cat'], b['tour_level']), ('paper P', 'Exhibition'))

    def test_serve_fav_waits_for_the_resume(self):
        b = LT.apply(row(src='tennis', cat='paper P', rule='tennis_serve_fav', event_id='10', start='2026-12-10T05:30:00Z'), {}, self.LV)
        self.assertEqual(b['cat'], 'paper P')


class PriorPending(unittest.TestCase):
    def test_in_progress_prior_game_blocks(self):
        from sharp import systems as SYS
        now = dt.datetime(2026, 12, 4, 0, 51, tzinfo=dt.timezone.utc)
        old = SYS.SEA.load
        try:
            SYS.SEA.load = lambda sport: {'games': {'9': dict(final=True)}}
            self.assertTrue(SYS.prior_pending('nhl', (dt.datetime(2026, 12, 4, 0, 0, tzinfo=dt.timezone.utc), '8'), now))     # started 51 min ago, not final
            self.assertFalse(SYS.prior_pending('nhl', (dt.datetime(2026, 12, 4, 0, 0, tzinfo=dt.timezone.utc), '9'), now))    # final
            self.assertFalse(SYS.prior_pending('nhl', (dt.datetime(2026, 12, 2, 0, 0, tzinfo=dt.timezone.utc), '8'), now))    # 2 days old: a log gap, not pending
            self.assertFalse(SYS.prior_pending('nhl', (dt.datetime(2026, 12, 5, 0, 0, tzinfo=dt.timezone.utc), '8'), now))    # not started: the caller's check
        finally:
            SYS.SEA.load = old


if __name__ == '__main__':
    unittest.main()
