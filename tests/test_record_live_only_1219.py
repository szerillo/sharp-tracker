"""12/19 (Sean, [records paper fix]): the record counts only lanes LIVE NOW, from the start of their current live period (lane_tiers section 17)."""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sharp import lane_tiers as LT

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def row(**k):
    b = dict(src='system', cat='lean C', sport='nhl', start='2026-12-12T00:00:00Z', id='x')
    b.update(k); return b


class RecordLiveOnly(unittest.TestCase):
    def test_live_lane_counts(self):
        self.assertTrue(LT.in_record(row(rule='nhl_early_home_fav_qual'))[0])
        self.assertTrue(LT.in_record(row(src='props', rule='nba_threes_under_gap', sport='nba'))[0])

    def test_paper_row_never_counts(self):
        self.assertFalse(LT.in_record(row(rule='nhl_early_home_fav_qual', cat='paper P'))[0])
        self.assertFalse(LT.in_record(dict(src='watch', cat='watch'))[0])

    def test_moved_to_paper_drops_even_when_it_was_live(self):
        for lane in ('kalshi_nhl_flow', 'nhl_pl_dog_bigml', 'nfl_pass_td_gap', 'cfb_tt_under_curve', 'nba_under_good_home_over_small', 'tennis_serve_dog'):
            ok, why = LT.in_record(row(rule=lane, start='2026-12-01T00:00:00Z'))
            self.assertFalse(ok, lane); self.assertIn('paper or retired now', why)

    def test_retired_and_old_demoted_lanes_drop(self):
        self.assertFalse(LT.in_record(row(src='paper', rule='stale_book'))[0])
        self.assertFalse(LT.in_record(row(rule='nhl_skid_fade_road', start='2026-11-20T00:00:00Z'))[0])

    def test_repromoted_assists_counts_current_stretch_only(self):
        r = lambda s: row(src='props', rule='nhl_assists_gap', start=s)
        self.assertFalse(LT.in_record(r('2026-12-15T00:00:00Z'))[0])     # live before the 12/17 move to paper: out
        self.assertFalse(LT.in_record(r('2026-12-17T12:00:00Z'))[0])     # paper window
        self.assertTrue(LT.in_record(r('2026-12-18T00:00:00Z'))[0])      # re-live from 12/17 4 PM ET

    def test_tier_c_lane_demoted_then_relive(self):
        self.assertFalse(LT.in_record(row(rule='cbb_under_good_over_drop', sport='cbb', start='2026-11-22T00:00:00Z'))[0])
        self.assertTrue(LT.in_record(row(rule='cbb_under_good_over_drop', sport='cbb', start='2026-11-27T00:00:00Z'))[0])

    def test_sharp_lanes(self):
        s = lambda **k: dict(dict(src='sharp', cat='sharp A', sport='soccer', size=0.25, start='2026-12-01T00:00:00Z', id='p:x'), **k)
        self.assertTrue(LT.in_record(s())[0])
        self.assertFalse(LT.in_record(s(size=0.0))[0])                              # a sized flag only
        self.assertFalse(LT.in_record(s(start='2026-11-05T00:00:00Z'))[0])          # before soccer's current live stretch
        self.assertFalse(LT.in_record(s(sport='nfl'))[0])                           # NFL sharp A is paper
        self.assertTrue(LT.in_record(s(cat='sharp B', sport='nba', start='2026-11-30T00:00:00Z'))[0])
        self.assertFalse(LT.in_record(s(cat='sharp A', sport='nhl'))[0])            # alerts off 12/16

    def test_automatic_when_a_lane_leaves_live_lanes(self):
        b = row(rule='wind1014', sport='nfl')
        self.assertTrue(LT.in_record(b)[0])
        old = LT.LIVE_LANES
        try:
            LT.LIVE_LANES = frozenset(old - {'wind1014'})
            self.assertFalse(LT.in_record(b)[0])
        finally:
            LT.LIVE_LANES = old

    def test_stamp_writes_fields(self):
        b = LT.stamp_record(row(rule='kalshi_nhl_flow'))
        self.assertIs(b['in_record'], False); self.assertEqual(b['rec_lane'], 'kalshi_nhl_flow'); self.assertIn('record_why', b)
        b = LT.stamp_record(row(rule='wind1014', sport='nfl'))
        self.assertIs(b['in_record'], True); self.assertNotIn('record_why', b)

    def test_every_repromoted_live_lane_has_a_relive_date(self):
        """A live lane that was ever moved to paper must say when its current live stretch began (else old live rows would count)."""
        ever_paper = (set(LT.MOVED_TO_PAPER) | set(LT.MOVED_TO_PAPER_1216) | set(LT.MOVED_TO_PAPER_1217) | set(LT.MOVED_TO_PAPER_1218)
                      | set(LT.PROPS_TO_PAPER_1210) | set(LT.PAPER_LANES_1217) | set(LT.NO_ALERT_LANES))
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        m = re.search(r"DEMOTED_FROM\.update\(\{k: '[^']+' for k in \[([^\]]+)\]", src)
        ever_paper |= set(re.findall(r"'([a-z0-9_]+)'", m.group(1))) if m else set()
        missing = sorted(l for l in LT.LIVE_LANES & ever_paper if not LT.record_from(l))
        self.assertEqual(missing, [], 'add the re-live time to lane_tiers.RECORD_FROM')

    def test_sharp_and_tennis_lanes_have_relive_dates(self):
        """Every sharp flag went paper 11/10 and tennis 11/17: a live sharp / tennis lane must start its record after that."""
        for l in LT.LIVE_LANES:
            if l.startswith('sharp '): self.assertGreaterEqual(LT.record_from(l), '2026-11-10T10:00:00Z', l)
            if l.startswith('tennis'): self.assertGreaterEqual(LT.record_from(l), '2026-11-17T04:00:00Z', l)

    def test_live_sharp_lanes_match_bet_log_sizing(self):
        """The record's live sharp lanes are exactly the ones bet_log sizes (soccer A/B, NBA B, any SHARP_A_TIER 'live' sport)."""
        from sharp import bet_log as B
        want = {'sharp A soccer', 'sharp B soccer', 'sharp B nba'} | {f'sharp A {sp}' for sp, t in B.SHARP_A_TIER.items() if t == 'live'}
        self.assertEqual({l for l in LT.LIVE_LANES if l.startswith('sharp ')}, want)

    def test_sharp_dates_match_bet_log(self):
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        g = lambda n: re.search(n + r" = '([^']+)'", src).group(1)
        self.assertEqual(LT.RECORD_FROM['sharp A soccer'], g('SOCCER_SHARP_LIVE_FROM'))
        self.assertEqual(LT.RECORD_FROM['sharp B nba'], g('NBA_SHARP_B_LIVE_FROM'))
        self.assertEqual(LT.RECORD_FROM['bounce15_1h'], g('TIER_1125_FROM'))

    def test_page_reads_in_record(self):
        h = open(os.path.join(ROOT, 'index.html')).read()
        self.assertIn('b.in_record', h); self.assertIn('Paper / retired (not counted)', h)
        self.assertIn("in_record !== false", open(os.path.join(ROOT, 'portal', 'skin.js')).read())


if __name__ == '__main__':
    unittest.main()
