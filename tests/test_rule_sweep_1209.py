"""12/9 full rule sweep: the committed table agrees with its committed plateau grids, and the gate logic. Run: python3 -m unittest tests.test_rule_sweep_1209"""
import os, sys, csv, unittest, importlib.util
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
_s = importlib.util.spec_from_file_location('plateau_check', os.path.join(ROOT, 'scripts', 'plateau_check.py')); PC = importlib.util.module_from_spec(_s); _s.loader.exec_module(PC)
from sharp.research import rule_sweep as RS
TABLE = os.path.join(ROOT, 'data', 'research', 'rule_sweep_1209.csv')


class Sweep(unittest.TestCase):
    def test_rows_equal_trials_and_every_grid_reruns_to_the_recorded_verdict(self):
        R = list(csv.DictReader(open(TABLE)))
        self.assertEqual(len(R), 106)
        self.assertEqual(len({(r['source'], r['rule'], r['sport']) for r in R}), len(R))
        n = 0
        for r in R:
            if not r['plateau_grid']: continue
            path = os.path.join(ROOT, 'data', 'research', r['plateau_grid']); params = open(path).readline().strip().split(',')[:2]
            res = PC.check(PC.load(path, params), params)
            self.assertEqual(res['pass'], r['plateau'] == 'PASS', r['plateau_grid']); n += 1
        self.assertEqual(n, 19)

    def test_scoring_clusters_by_game_and_needs_ten_bets(self):
        few = [dict(id=str(i), p=0.5, won=1, event_id=str(i)) for i in range(9)]
        self.assertIsNone(RS.score(few)['t'])
        same_game = [dict(id=str(i), p=0.5, won=i % 2, event_id='g' + str(i // 3)) for i in range(30)]
        self.assertIsNotNone(RS.score(same_game)['se'])

    def test_fill_price_adds_the_kalshi_fee_and_never_uses_a_no_vig_fair(self):
        p, why = RS.fill_price(dict(src='watch', rule='Kalshi move', venue='Kalshi', price=0.5, flagged='2026-12-05T00:00:00Z'), {})
        self.assertAlmostEqual(p, 0.5 + 0.07 * 0.25); self.assertIn('fee', why)
        p, why = RS.fill_price(dict(src='watch', rule='big money', venue='no-vig (Pinnacle)', price=0.48, best=0.47, best_after_min=30, best_venue='Novig'), {})
        self.assertIsNone(p)
        p, why = RS.fill_price(dict(src='watch', rule='big money', venue='no-vig (Pinnacle)', price=0.48, best=0.47, best_after_min=0, best_venue='Novig'), {})
        self.assertEqual(p, 0.47)


if __name__ == '__main__':
    unittest.main()
