"""12/19 [prop kalshi line]: whole-game Kalshi moves never mark a player prop 'against'; props stay out of the game correlation families."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sharp import bet_log as BL


class T(unittest.TestCase):
    def test_corr_family(self):
        self.assertEqual(BL.corr_family('total'), 'total'); self.assertEqual(BL.corr_family('1h_total'), 'total')
        self.assertEqual(BL.corr_family('tt_home'), 'total'); self.assertEqual(BL.corr_family('spread'), 'side')
        self.assertEqual(BL.corr_family('1q_ml'), 'side'); self.assertIsNone(BL.corr_family('set1_ml'))
        for m in ('prop_total_saves', 'prop_threes', 'prop_shots_on_goal', 'player_total_saves'):
            self.assertIsNone(BL.corr_family(m), m)

    def test_prop_ctx(self):
        self.assertEqual(BL.prop_ctx({'kalshi_move': 'against', 'big_money': 'against'}), {'game_big_money': 'present', 'game_kmove': 'moved'})   # 12/23: game big money is a neutral note on a prop
        self.assertEqual(BL.prop_ctx({'kalshi_move': 'with'}), {'game_kmove': 'moved'})
        self.assertEqual(BL.prop_ctx({'big_money': 'with'}), {'game_big_money': 'present'})   # 12/23: no direction on a prop
        self.assertIsNone(BL.prop_ctx(None))

    def test_prop_not_held_after_clean(self):
        b = [dict(id='pr:k|player_threes|X|1.5', cat='lean C', src='props', size=0.25, start='2099-01-01T18:00:00Z', tags=[],
                  market='prop_threes', ctx=BL.prop_ctx({'kalshi_move': 'against'}), rule='nba_threes_under_gap')]
        BL.board_status(b)
        self.assertNotEqual(b[0].get('board_why'), 'Kalshi moved the other way')
        self.assertNotEqual(b[0]['board_status'], 'held')

    def test_side_still_held(self):
        b = [dict(id='s:t', cat='system B', src='system', size=0.25, start='2099-01-01T18:00:00Z', tags=[], ctx={'kalshi_move': 'against'},
                  rule='vrest8_1h', market='1h_total')]
        BL.board_status(b); self.assertEqual(b[0]['board_status'], 'held')


if __name__ == '__main__':
    unittest.main()
