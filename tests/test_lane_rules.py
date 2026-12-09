"""12/9: the ROI-first promotion / demotion read for tails and systems (sharp/lane_rules.py) and the cap rule (sharp/research/tail_slippage.py).
Run: python3 -m unittest tests.test_lane_rules"""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import lane_rules as LR
from sharp.research import tail_slippage as TS


class Verdict(unittest.TestCase):
    def test_promote_needs_n_interval_and_plateau(self):
        win = [1.0 if i % 3 else -1.0 for i in range(60)]                       # 40-20 at even money, steady
        v = LR.verdict(win); self.assertEqual(v['flag'], 'PROMOTE?'); self.assertGreater(v['ci90'][0], 0); self.assertTrue(v['plateau'])
        self.assertEqual(LR.verdict(win[:29])['flag'], 'HOLD')                  # under 30
        fading = [1.0] * 40 + [-1.0] * 20                                       # same record, all the losses in the latest third
        v = LR.verdict(fading); self.assertGreater(v['roi'], 0); self.assertFalse(v['plateau']); self.assertEqual(v['flag'], 'HOLD')

    def test_clv_never_decides(self):
        win = [1.0 if i % 3 else -1.0 for i in range(60)]; lose = [-x for x in win]
        self.assertEqual(LR.verdict(win, clv=[-3.0] * 60)['flag'], 'PROMOTE?')    # winning at our prices with bad CLV: still flagged
        v = LR.verdict(lose, clv=[+3.0] * 60); self.assertEqual(v['flag'], 'DEMOTE?')   # losing at our prices with great CLV: still flagged down
        flat = [1.0, -1.0] * 30
        v = LR.verdict(flat, clv=[1.5] * 60); self.assertEqual(v['flag'], 'HOLD'); self.assertIn('lean only', v['why'])

    def test_demote_on_100_bets_at_or_below_zero(self):
        self.assertEqual(LR.verdict([1.0, -1.0] * 50)['flag'], 'DEMOTE?')
        self.assertEqual(LR.verdict([1.0, -1.0] * 49)['flag'], 'HOLD')

    def test_same_game_bets_resample_together_and_seed_is_fixed(self):
        r = [1.0, 1.0, -1.0, -1.0] * 15; g = [i // 2 for i in range(60)]
        a, b = LR.boot_ci(r, g), LR.boot_ci(r, g); self.assertEqual(a, b)
        wide = LR.boot_ci(r, g); narrow = LR.boot_ci(r, list(range(60))); self.assertGreater(wide[1] - wide[0], narrow[1] - narrow[0])


class Caps(unittest.TestCase):
    def rows(self, n, wins, paid=0.5): return [dict(event=str(i), won=1 if i < wins else 0, paid=paid) for i in range(n)]

    def test_breakeven_is_the_slippage_where_roi_is_zero(self):
        be = TS.breakeven(self.rows(200, 110))                                  # 55% winners bought at 50c break even at 55c: +5c
        self.assertAlmostEqual(be['breakeven_c'], 5.0, places=1); self.assertLess(be['ci90'][0], 5.0); self.assertGreater(be['ci90'][1], 5.0)
        self.assertLess(TS.breakeven(self.rows(200, 90))['breakeven_c'], 0)     # 45% winners: negative, no price near theirs pays

    def test_cap_rule(self):
        self.assertTrue(TS.cap_rule(dict(n=20, breakeven_c=9, ci90=[2, 15])).startswith('keep 3c'))
        self.assertTrue(TS.cap_rule(dict(n=80, breakeven_c=-6, ci90=[-12, -1])).startswith('do not tail (paper): loses'))
        self.assertTrue(TS.cap_rule(dict(n=80, breakeven_c=-1, ci90=[-6, 4])).startswith('do not tail (paper): not proven'))
        self.assertEqual(TS.cap_rule(dict(n=80, breakeven_c=2.7, ci90=[0.4, 5])), '2c (proven)')
        self.assertTrue(TS.cap_rule(dict(n=80, breakeven_c=8.0, ci90=[1, 14]), dict(n=12, roi=40.0)).startswith('3c (proven; break-even allows 6c'))   # too few beyond 3c
        self.assertEqual(TS.cap_rule(dict(n=80, breakeven_c=8.0, ci90=[1, 14]), dict(n=40, roi=5.0)), '6c (proven)')

    def test_bins(self):
        self.assertEqual([TS.slip_bin(x) for x in (-2, 0.4, 0.6, 3.4, 3.6, 5.6, 12)], ['0', '0', '1', '3', '4', '6+', '6+'])
        self.assertEqual([TS.delay_bin(x) for x in (1, 5, 14.9, 15, 59, 60)], ['0-5', '5-15', '5-15', '15-60', '15-60', '60+'])


if __name__ == '__main__':
    unittest.main()
