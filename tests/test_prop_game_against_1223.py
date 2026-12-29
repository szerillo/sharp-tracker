"""12/23 (Sean): game-level sharp accounts / big money are not signals against a player prop.
Run: python3 -m unittest tests.test_prop_game_against_1223"""
import os, sys, json, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_log as BL


def fills_env(td):
    os.makedirs(os.path.join(td, 'data', 'polymarket')); os.makedirs(os.path.join(td, 'data', 'nba'))
    json.dump({'401': dict(away_team=dict(shortDisplayName='Cavaliers'), home_team=dict(shortDisplayName='Knicks'))},
              open(os.path.join(td, 'data', 'nba', 'schedule.json'), 'w'))
    with open(os.path.join(td, 'data', 'polymarket', 'sharp_fills.jsonl'), 'w') as f:
        for i, bet in enumerate(('Knicks', 'Knicks', 'Cavaliers')):
            f.write(json.dumps(dict(rank=10 + i, w=f'w{i}', start='2026-12-23T00:30:00Z', title='Cavaliers vs. Knicks', mtype='ml', bet=bet,
                                    ts=1766440000 + i, usd=1000)) + '\n')


def row(**k):
    b = dict(id='s:1', src='system', cat='lean C', sport='nba', event_id='401', start='2026-12-23T00:30:00Z', flagged='2026-12-22T20:00:00Z',
             market='ml', side='away')
    b.update(k); return b


class SharpsAgainst(unittest.TestCase):
    def run_rows(self, rows):
        with tempfile.TemporaryDirectory() as td:
            fills_env(td); old = BL.ROOT; BL.ROOT = td
            try: BL.sharps_against(rows, {})
            finally: BL.ROOT = old
        return rows

    def test_side_row_still_gets_opp_and_with(self):          # sides unchanged
        r = self.run_rows([row()])[0]
        self.assertEqual(r['opp']['n'], 2); self.assertEqual(r['with']['n'], 1)

    def test_prop_row_gets_no_game_sharps(self):
        p = self.run_rows([row(id='pr:x|player_threes|Darius Garland|2.5', src='props', market='prop_threes', side='under')])[0]
        self.assertNotIn('opp', p); self.assertNotIn('with', p)

    def test_player_market_and_src_props_both_skip(self):
        a, b = self.run_rows([row(id='pr:a', src='props', market='player_points', side='over'), row(id='pr:b', src='system', market='prop_reb', side='under')])
        self.assertNotIn('opp', a); self.assertNotIn('opp', b)


class PropCtx(unittest.TestCase):
    def test_game_signals_become_neutral_notes(self):
        c = BL.prop_ctx({'big_money': 'against', 'game_kmove': 'moved', 'sharps_against': 3, 'sharps_with': 1})
        self.assertEqual(c, {'game_kmove': 'moved', 'game_big_money': 'present', 'game_sharps_against': 3, 'game_sharps_with': 1})

    def test_kalshi_move_still_neutral(self):
        self.assertEqual(BL.prop_ctx({'kalshi_move': 'against'}), {'game_kmove': 'moved'})

    def test_idempotent_and_passthrough(self):
        c = BL.prop_ctx({'big_money': 'against'})
        self.assertEqual(BL.prop_ctx(c), c)
        self.assertEqual(BL.prop_ctx({}), {}); self.assertIsNone(BL.prop_ctx(None))


if __name__ == '__main__':
    unittest.main()
