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
        self.assertEqual(sorted(LT.LIVE_LANES), D['live_set'])

    def test_live_set_is_pre_reset_live_plus_two_promotions_minus_the_two_curves(self):
        """Check (b), 12/9 correction: LIVE_LANES = the lanes live before the reset (read off main's board, recorded in the decision table)
        + kalshi_nhl_flow + tennis_fs_fav - cfb_q1_under_curve - nhl_p3_under_curve, with nhl_prop_under_gap split into saves / SOG unders."""
        D = json.load(open(os.path.join(ROOT, 'data', 'research', 'lane_reset_1209.json')))
        pre = (set(D['pre_reset_live']) - {'nhl_saves_under_gap', 'nhl_sog_under_gap'}) | {'nhl_prop_under_gap'}   # the table lists the split lanes
        self.assertEqual(set(LT.PRE_RESET_LIVE), pre)
        want = (pre | {'kalshi_nhl_flow', 'tennis_fs_fav'}) - {'cfb_q1_under_curve', 'nhl_p3_under_curve', 'nhl_prop_under_gap'} | {'nhl_saves_under_gap', 'nhl_sog_under_gap'}
        self.assertEqual(set(LT.LIVE_LANES), want)
        self.assertNotIn('nhl_p3_under_curve', LT.LIVE_LANES); self.assertNotIn('stale_book', LT.LIVE_LANES)
        for lane in LT.LIVE_LANES:                                  # tennis: ATP main only
            if lane.startswith('tennis_'): self.assertEqual(LT.PROMOTED[lane]['levels'], ('ATP main',))
        self.assertNotIn('tennis_serve_dog', LT.LIVE_LANES)


class Tiers(unittest.TestCase):
    def test_promoted_lane_is_live_at_quarter_unit_from_the_reset(self):
        b = LT.apply(row(src='paper', cat='paper P', rule='kalshi_nhl_flow'))
        self.assertEqual((b['lane_tier'], b['cat']), ('live', 'lean C')); self.assertEqual(LT.size(b, 0.25), 0.25)

    def test_earlier_games_keep_their_call(self):
        b = LT.apply(row(src='paper', cat='paper P', rule='kalshi_nhl_flow', start=BEFORE))
        self.assertEqual(b['cat'], 'paper P'); self.assertNotIn('lane_tier', b)

    def test_pre_reset_live_lanes_keep_their_call(self):
        for rule, cat in (('xch_homedog_fade', 'lean C'), ('wind1014', 'system A'), ('nba_threes_under_gap', 'lean C'), ('nba_1h_under_hot_over', 'system B'),
                          ('cfb_tt_under_curve', 'lean C')):
            b = LT.apply(row(rule=rule, cat=cat))
            self.assertEqual(b['cat'], cat, rule); self.assertNotIn('lane_tier', b); self.assertEqual(LT.size(b, 0.25), 0.25)
        b = LT.apply(row(src='sharp', cat='sharp A', sport='soccer', rule='a top-50 account'))
        self.assertEqual(b['cat'], 'sharp A'); self.assertEqual(LT.size(b, 0.25), 0.25)

    def test_paper_rules_stay_paper(self):
        for rule in ('nhl_bounce_home_ml', 'nba_badteams_under', 'cfb_day_over', 'tennis_serve_fav'):
            b = LT.apply(row(rule=rule, cat='paper P'))
            self.assertEqual(b['cat'], 'paper P', rule); self.assertNotIn('lane_tier', b)

    def test_nhl_props_split_into_two_live_lanes(self):
        sog = LT.apply(row(src='props', rule='nhl_prop_under_gap', id='pr:abc|player_shots_on_goal|X|2.5'))
        sv = LT.apply(row(src='props', rule='nhl_prop_under_gap', id='pr:abc|player_total_saves|Y|27.5'))
        self.assertEqual((sog['lane'], sv['lane']), ('nhl_sog_under_gap', 'nhl_saves_under_gap'))
        self.assertEqual((sog['cat'], sv['cat']), ('lean C', 'lean C'))
        self.assertTrue({'nhl_sog_under_gap', 'nhl_saves_under_gap'} <= LT.LIVE_LANES)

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
