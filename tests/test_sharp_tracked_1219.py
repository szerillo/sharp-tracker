"""12/19 (Sean, [sharp tracked]; lane_tiers section 18): a TRACKED lane counts in the record (whole history, 1u flat) but is never real
money. Every non-NHL sharp lane that is not live is tracked; NHL sharp stays paper; soccer A/B and NBA B stay live."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sharp import lane_tiers as LT

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def s(**k):
    return dict(dict(src='sharp', cat='sharp A', sport='nfl', size=0.0, start='2026-11-05T00:00:00Z', id='p:x', board_status='paper'), **k)


class Tracked(unittest.TestCase):
    def test_which_lanes(self):
        for lane in ('sharp A nfl', 'sharp B nfl', 'sharp C nfl', 'sharp A cfb', 'sharp B cfb', 'sharp C cfb', 'sharp A nba', 'sharp C nba',
                     'sharp A cbb', 'sharp B cbb', 'sharp C cbb', 'sharp A wncaab', 'sharp C soccer', 'sharp A mlb'):
            self.assertEqual(LT.lane_status(lane), 'tracked', lane)
        for lane in ('sharp A nhl', 'sharp B nhl', 'sharp C nhl'):      # 12/20 (Sean): NHL sharp is tracked too
            self.assertEqual(LT.lane_status(lane), 'tracked', lane)
        for lane in ('sharp A soccer', 'sharp B soccer', 'sharp B nba'):
            self.assertEqual(LT.lane_status(lane), 'live', lane)
        for lane in ('sharp watch nba', 'kalshi_nhl_flow', 'nba_momentum', None, 'sharp A', 'sharp A None', 'sharp A NFL', 'sharp A none'):
            self.assertFalse(LT.is_tracked(lane), lane)

    def test_tracked_never_live(self):
        self.assertFalse(LT.TRACKED_LANES & LT.LIVE_LANES)
        for lane in LT.TRACKED_LANES: self.assertFalse(LT.live_at(lane, '2026-12-20T00:00:00Z'), lane)

    def test_in_record_whole_history(self):
        for k in (dict(), dict(sport='nba'), dict(sport='cbb', cat='sharp C'), dict(sport='nba', start='2026-12-20T00:00:00Z'),
                  dict(sport='cfb', cat='sharp B', board_status='bet', size=0.5)):
            self.assertTrue(LT.in_record(s(**k))[0], k)
        self.assertTrue(LT.in_record(s(sport='nhl'))[0])                # 12/20: NHL sharp tracked, whole history in
        self.assertFalse(LT.in_record(s(cat='sharp watch', sport='nba'))[0])

    def test_apply_stamps_tracked_and_keeps_call(self):
        b = LT.apply(s(sport='nba', start='2026-12-20T00:00:00Z', cat='sharp A', size=0.0))
        self.assertEqual((b['lane_tier'], b['lane'], b['cat'], b['size']), ('tracked', 'sharp A nba', 'sharp A', 0.0))
        self.assertEqual(LT.size(b, 0.0), 0.0)
        b = LT.apply(s(sport='nba', cat='sharp B', start='2026-12-20T00:00:00Z'))
        self.assertNotEqual(b.get('lane_tier'), 'tracked')
        b = LT.apply(s(sport='nhl', start='2026-12-20T00:00:00Z'))      # 12/20: NHL tracked (size 0, never bet), alerts still off for sharp A
        self.assertEqual((b.get('lane_tier'), b.get('cat'), b.get('alert_off')), ('tracked', 'sharp A', True))

    def test_bet_log_sizes_tracked_zero(self):
        from sharp import bet_log as B
        for cat, sp in (('sharp A', 'nba'), ('sharp A', 'nfl'), ('sharp B', 'cfb'), ('sharp C', 'cbb'), ('sharp A', 'cbb')):
            self.assertEqual(B.size_units(cat, sport=sp, flagged='2026-12-19T10:00:00Z', start='2026-12-20T00:00:00Z'), 0.0, (cat, sp))
        self.assertEqual(B.size_units('sharp A', sport='soccer', flagged='2026-12-19T10:00:00Z', start='2026-12-20T00:00:00Z'), 0.25)
        self.assertEqual(B.size_units('sharp B', sport='nba', flagged='2026-12-19T10:00:00Z', start='2026-12-20T00:00:00Z'), B.NBA_SHARP_B_SIZE)

    def test_switch_off_moves_back_to_paper(self):
        old = LT.TRACKED_ON
        try:
            LT.TRACKED_ON = False
            self.assertFalse(LT.in_record(s())[0]); self.assertEqual(LT.lane_status('sharp A nfl'), 'paper')
        finally:
            LT.TRACKED_ON = old

    def test_page_shows_tracked_flag(self):
        h = open(os.path.join(ROOT, 'index.html')).read()
        self.assertIn("RF('paper', 'TRACKED', SHARP_TRACKED_TITLE)", h)
        self.assertIn('record_lanes', h); self.assertIn('function sharpTracked', h)
        bl = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn('tracked=sorted(LT.TRACKED_LANES', bl)


if __name__ == '__main__':
    unittest.main()
