"""12/19 (Sean, [records paper fix], corrected): the record follows each lane's CURRENT status over its WHOLE history (lane_tiers section 17)."""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sharp import lane_tiers as LT

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def row(**k):
    b = dict(src='system', cat='lean C', sport='nhl', start='2026-12-12T00:00:00Z', id='x')
    b.update(k); return b


class RecordLiveOnly(unittest.TestCase):
    def test_live_lane_counts_whole_history(self):
        self.assertTrue(LT.in_record(row(rule='nhl_early_home_fav_qual'))[0])
        self.assertTrue(LT.in_record(row(rule='nhl_early_home_fav_qual', cat='paper P'))[0])            # a paper stretch counts
        self.assertTrue(LT.in_record(row(src='props', rule='nba_threes_under_gap', sport='nba'))[0])

    def test_repromoted_assists_counts_everything(self):
        r = lambda s, c='lean C': row(src='props', rule='nhl_assists_gap', start=s, cat=c)
        for s_, c in (('2026-12-12T00:00:00Z', 'lean C'), ('2026-12-17T12:00:00Z', 'paper P'), ('2026-12-18T00:00:00Z', 'lean C')):
            self.assertTrue(LT.in_record(r(s_, c))[0], s_)

    def test_demoted_lane_drops_whole_history(self):
        for lane in ('kalshi_nhl_flow', 'nhl_pl_dog_bigml', 'nfl_pass_td_gap', 'cfb_tt_under_curve', 'nba_under_good_home_over_small', 'tennis_serve_dog', 'nhl_skid_fade_road'):
            ok, why = LT.in_record(row(rule=lane, start='2026-11-20T00:00:00Z'))
            self.assertFalse(ok, lane); self.assertIn('paper or retired now', why)
        self.assertFalse(LT.in_record(row(src='paper', rule='stale_book'))[0])

    def test_never_rows(self):
        self.assertFalse(LT.in_record(dict(src='watch', cat='watch'))[0])
        self.assertFalse(LT.in_record(row(src='sharp', cat='sharp watch', sport='soccer', rule=None))[0])
        self.assertFalse(LT.in_record(row(src='props', rule='nba_threes_under_gap', sport='nba', cat='paper P', dup_player=True))[0])
        self.assertFalse(LT.in_record(row(src='props', rule='nba_threes_under_gap', sport='nba', cat='paper P', yielded_to_pilot=True))[0])
        t = LT.apply(row(src='tennis', rule='tennis_fs_fav', sport='tennis', event_id='1', start='2026-12-12T00:00:00Z'), {}, {})
        self.assertFalse(LT.in_record(t)[0])                                                             # level Unknown -> not the live lane

    def test_sharp_lanes_whole_history(self):
        s = lambda **k: dict(dict(src='sharp', cat='sharp A', sport='soccer', size=0.0, start='2026-11-05T00:00:00Z', id='p:x'), **k)
        self.assertTrue(LT.in_record(s())[0])                                                           # paper soccer A flag still counts
        self.assertTrue(LT.in_record(s(sport='nfl', size=0.5))[0])                                      # 12/19 [sharp tracked]: NFL sharp A is TRACKED: whole history in
        self.assertTrue(LT.in_record(s(sport='nhl'))[0])                                               # 12/20 (Sean): NHL sharp tracked, whole history in

    def test_promote_or_demote_moves_whole_history(self):
        a, b = row(rule='wind1014', sport='nfl', cat='paper P'), row(rule='kalshi_nhl_flow')
        self.assertTrue(LT.in_record(a)[0]); self.assertFalse(LT.in_record(b)[0])
        old = LT.LIVE_LANES
        try:
            LT.LIVE_LANES = frozenset((old - {'wind1014'}) | {'kalshi_nhl_flow'})
            self.assertFalse(LT.in_record(a)[0]); self.assertTrue(LT.in_record(b)[0])
        finally:
            LT.LIVE_LANES = old

    def test_stamp_writes_fields(self):
        b = LT.stamp_record(row(rule='kalshi_nhl_flow'))
        self.assertIs(b['in_record'], False); self.assertEqual(b['rec_lane'], 'kalshi_nhl_flow'); self.assertIn('record_why', b)
        b = LT.stamp_record(row(rule='wind1014', sport='nfl'))
        self.assertIs(b['in_record'], True); self.assertNotIn('record_why', b)

    def test_live_sharp_lanes_match_bet_log_sizing(self):
        """The record's live sharp lanes are exactly the ones bet_log sizes (soccer A/B, NBA B, any SHARP_A_TIER 'live' sport)."""
        from sharp import bet_log as B
        want = {'sharp A soccer', 'sharp B soccer', 'sharp B nba'} | {f'sharp A {sp}' for sp, t in B.SHARP_A_TIER.items() if t == 'live'}
        self.assertEqual({l for l in LT.LIVE_LANES if l.startswith('sharp ')}, want)

    def test_page_reads_in_record(self):
        h = open(os.path.join(ROOT, 'index.html')).read()
        self.assertIn('b.in_record', h); self.assertIn('Paper / retired (not counted)', h)
        self.assertIn("in_record !== false", open(os.path.join(ROOT, 'portal', 'skin.js')).read())


if __name__ == '__main__':
    unittest.main()
