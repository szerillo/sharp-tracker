"""12/2: Novig taker fee (0.03 x p(1-p) per contract from 2026-12-01T05:00Z) in every place that ranks or caps bettable prices.
Run: python3 -m unittest tests.test_novig_fee"""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import constants as C, bet_log as B, stale_live as SL


class NovigFee(unittest.TestCase):
    def test_fee_values(self):
        self.assertAlmostEqual(C.exch_fee('Novig', 0.5, '2026-12-02T00:00:00Z'), 0.0075)
        self.assertEqual(C.exch_fee('Novig', 0.5, '2026-11-30T00:00:00Z'), 0.0)       # before the fee
        self.assertAlmostEqual(C.exch_fee('Novig', 0.5), 0.0075)                       # live quote, no timestamp
        self.assertAlmostEqual(C.exch_fee('Kalshi', 0.5), 0.0175)                      # 12/8: Kalshi unrounded from FEE_FIX_FROM
        self.assertEqual(C.exch_fee('Kalshi', 0.5, '2026-12-02T00:00:00Z'), 0.02)        # older board rows keep ceil(1.75c)
        self.assertEqual(C.exch_fee('DK', 0.5), 0.0)

    def test_bet_log_cost(self):
        self.assertAlmostEqual(B.cost(dict(venue='Novig', ask=0.6, ts='2026-12-02T01:00:00Z')), 0.6 + 0.03 * 0.24)
        self.assertEqual(B.cost(dict(venue='Novig', ask=0.6, ts='2026-11-20T01:00:00Z')), 0.6)
        self.assertEqual(B.cost(dict(venue='Kalshi', ask=0.6, ts='2026-12-02T01:00:00Z')), 0.6 + 0.02)

    def test_stale_live_cost(self):
        self.assertAlmostEqual(SL.cost(dict(venue='Novig', ask=0.45, ts='2026-12-02T01:00:00Z')), 0.45 + 0.03 * 0.45 * 0.55)

    def test_fee_flips_the_ranking(self):
        # Novig 50.0c vs Kalshi 49.0c + 2c fee = 51c (a 12/2 quote, old Kalshi rounding): Novig still best after its 0.75c fee; at Novig
        # 50.5c (+0.75c = 51.25c) Kalshi wins
        nv = lambda a: B.cost(dict(venue='Novig', ask=a, ts='2026-12-02T01:00:00Z')); kl = B.cost(dict(venue='Kalshi', ask=0.49, ts='2026-12-02T01:00:00Z'))
        self.assertLess(nv(0.50), kl); self.assertGreater(nv(0.505), kl)

    def test_every_live_ranker_uses_it(self):
        for f in ('fair.py', 'bet_log.py', 'stale_live.py', 'tennis_watch.py', 'mma_steam.py'):
            self.assertIn("exch_fee(", open(os.path.join(ROOT, 'sharp', f)).read(), f)   # 12/8: one fee function for every venue


if __name__ == '__main__':
    unittest.main()
