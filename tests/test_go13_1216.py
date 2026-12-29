"""12/16 (Sean, "go 1-3" on research/process/TRACKER_BACKTEST_2026-12-16.md):
  (a) kalshi_nhl_flow -> PAPER for games from PAPER_1216_FROM; earlier games keep their live call; off LIVE_LANES.
  (b) sharp A nhl, nba_momentum, tennis_hot_fav: alerts off (rows still logged; alert_off true; never live).
Run: python3 -m unittest tests.test_go13_1216"""
import unittest
from sharp import lane_tiers as LT

AFTER = '2026-12-18T00:00:00Z'
BETWEEN = '2026-12-12T00:00:00Z'


def row(**kw):
    r = dict(id='x', src='paper', cat='paper P', rule='kalshi_nhl_flow', sport='nhl', start=AFTER)
    r.update(kw); return r


class Go13(unittest.TestCase):
    def test_flow_off_live_lanes(self):
        self.assertNotIn('kalshi_nhl_flow', LT.LIVE_LANES)
        for ln in LT.NO_ALERT_LANES: self.assertNotIn(ln, LT.LIVE_LANES)

    def test_flow_new_games_paper(self):
        b = LT.apply(row(), {}, {})
        self.assertEqual((b['cat'], b['lane_tier']), ('paper P', 'paper'))
        self.assertIn('12/16', b['lane_why'])

    def test_flow_earlier_games_keep_live_call(self):
        b = LT.apply(row(start=BETWEEN), {}, {})
        self.assertEqual((b['cat'], b['lane_tier']), ('lean C', 'live'))

    def test_no_alert_lanes_flagged_and_paper(self):
        s = LT.apply(row(src='sharp', cat='sharp A', rule=None, sport='nhl', id='p:1'), {}, {})
        self.assertTrue(s['alert_off']); self.assertEqual(s['lane_tier'], 'tracked'); self.assertEqual(s['cat'], 'sharp A')   # cat names the lane; 12/20: NHL sharp tracked, alerts stay off
        self.assertEqual(LT.lane_of(s), 'sharp A nhl')
        m = LT.apply(row(rule='nba_momentum', sport='nba'), {}, {})
        self.assertTrue(m['alert_off']); self.assertEqual(m['cat'], 'paper P')
        t = LT.apply(row(src='tennis', cat='system B', rule='tennis_hot_fav', sport='tennis', event_id='1'), {}, dict(kalshi={'1': 'ATP main'}))
        self.assertTrue(t['alert_off']); self.assertNotEqual(t.get('lane_tier'), 'live')

    def test_history_rows_flagged_not_rewritten(self):
        old = LT.apply(row(src='sharp', cat='sharp A', rule=None, sport='nhl', id='p:2', start='2026-11-20T00:00:00Z'), {}, {})
        self.assertTrue(old['alert_off']); self.assertEqual(old['cat'], 'sharp A'); self.assertEqual(old.get('lane_tier'), 'tracked')   # 12/20: label only, call kept

    def test_other_lanes_untouched(self):
        b = LT.apply(row(src='sharp', cat='sharp A', rule=None, sport='soccer', id='p:3'), {}, {})
        self.assertNotIn('alert_off', b); self.assertEqual(b['cat'], 'sharp A')
        self.assertIn('sharp A soccer', LT.LIVE_LANES)


if __name__ == '__main__':
    unittest.main()
