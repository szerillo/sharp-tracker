"""12/9 23:25 ET (Sean): nhl_assists_gap / nba_points_under_gap / nfl_pass_td_gap are LIVE prop lanes at 0.25u.
Run: python3 -m unittest tests.test_props_live_lanes_1209"""
import os, sys, json, tempfile, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT, props_paper_lanes as PPL

ROW = dict(key='pl:ev1|player_assists|Kyle Connor|0.5|over', lane='nhl_assists_gap', tier='paper', live=False, sport='nhl', odds_id='ev1',
           game='PHI @ WPG', start='2026-12-11T00:35:00Z', market='player_assists', player='Kyle Connor', line=0.5, side='over', book='FD',
           price=2.45, fair=0.4364, ev=6.9, flagged='2026-12-11T00:00:00Z', fresh=True, ev_strict=5.1)


class LiveLanes(unittest.TestCase):
    def test_three_lanes_live(self):
        self.assertTrue(set(LT.PROPS_LIVE_1209) - set(LT.PROPS_TO_PAPER_1210) - set(LT.MOVED_TO_PAPER_1217) <= LT.LIVE_LANES)   # 12/10: nba_points_under_gap paper; 12/17: the other two
        self.assertEqual(LT.PAPER_CANDIDATES, ())

    def test_is_live_needs_reset_fresh_and_edge(self):
        self.assertTrue(PPL.is_live(ROW))
        for bad in (dict(flagged='2026-12-09T00:00:00Z'), dict(fresh=False), dict(ev_strict=0), dict(ev_strict=None), dict(lane='other_lane')):
            self.assertFalse(PPL.is_live(dict(ROW, **bad)), bad)

    def test_bet_log_ingests_live_rows_as_lean_c_quarter_unit(self):
        from sharp import bet_log as BL
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn("pl_ = os.path.join(SD, 'props_paper_lanes.jsonl')", src)
        self.assertIn("cat='lean C' if live else 'paper P', rule=p['lane']", src)
        self.assertEqual(BL.size_units('lean C', 'nhl_assists_gap', 'nhl', ROW['flagged'], ROW['start'], None, None), 0.25)


if __name__ == '__main__':
    unittest.main()
