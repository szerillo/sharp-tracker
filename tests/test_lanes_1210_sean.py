"""12/10 ~11:00 ET (Sean): nba_points_under_gap -> PAPER; nhl_assists_gap stays LIVE; nfl_pass_td_gap stays LIVE at 0.25u (override of the
0.5u props default for this lane only). Run: python3 -m unittest tests.test_lanes_1210_sean"""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT, props_paper_lanes as PPL

ROW = dict(key='pl:ev1|player_points|X|25.5|under', lane='nba_points_under_gap', tier='paper', live=False, sport='nba', odds_id='ev1',
           game='A @ B', start='2026-12-11T00:35:00Z', market='player_points', player='X', line=25.5, side='under', book='FD',
           price=1.95, fair=0.53, ev=3.0, flagged='2026-12-11T00:00:00Z', fresh=True, ev_strict=2.1)


def prop(**k):
    b = dict(id='pl:e|player_pass_tds|Q|1.5|over', src='props', rule='nfl_pass_td_gap', cat='lean C', sport='nfl', flagged='2026-12-11T00:00:00Z',
             start='2026-12-11T01:00:00Z'); b.update(k); return b


class Lanes1210(unittest.TestCase):
    def test_nba_points_under_is_paper(self):
        self.assertNotIn('nba_points_under_gap', LT.LIVE_LANES)
        self.assertFalse(PPL.is_live(ROW))                      # never reaches the board / auto-bettor as live

    def test_assists_and_pass_tds_stay_live(self):
        # 12/17 (Sean): both lanes -> paper for games from PAPER_1217_FROM; earlier games keep their live call (test_paper_1217)
        self.assertTrue(LT.live_at('nhl_assists_gap', '2026-12-16T00:00:00Z')); self.assertTrue(LT.live_at('nfl_pass_td_gap', '2026-12-16T00:00:00Z'))
        self.assertTrue(PPL.is_live(dict(ROW, lane='nhl_assists_gap', market='player_assists', sport='nhl', start='2026-12-16T00:00:00Z')))

    def test_pass_td_quarter_unit_others_half(self):
        self.assertEqual(LT.prop_size_u('nfl_pass_td_gap'), 0.25)
        self.assertEqual(LT.prop_size_u('nhl_assists_gap'), 0.25); self.assertEqual(LT.prop_size_u('nba_threes_under_gap'), 0.5)
        self.assertEqual(LT.size(LT.apply(prop()), 0.25), 0.25)
        self.assertEqual(LT.size(LT.apply(prop(id='pl:e|player_assists|Y|0.5|over', rule='nhl_assists_gap', sport='nhl')), 0.25), 0.25)

    def test_board_rows_carry_size_u(self):
        src = open(os.path.join(ROOT, 'sharp', 'props_live.py')).read()
        self.assertEqual(src.count('size_u=prop_size_u('), 2)


if __name__ == '__main__':
    unittest.main()
