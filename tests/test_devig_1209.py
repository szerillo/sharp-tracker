"""12/9 de-vig methods (sharp/research/devig_draw.py). Run: python3 -m unittest tests.test_devig_1209"""
import os, sys, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp.research.devig_draw import devig, METHODS


class Devig(unittest.TestCase):
    def test_every_method_sums_to_one(self):
        for odds in ([1.95, 3.97, 3.78], [1.62, 2.22], [1.30, 8.5, 5.2]):
            for m in METHODS:
                self.assertAlmostEqual(sum(devig(odds, m)), 1.0, places=9, msg=(m, odds))

    def test_shin_equals_additive_on_two_way_markets(self):
        for odds in ([1.62, 2.22], [1.45, 2.85], [1.91, 1.91]):
            for a, b in zip(devig(odds, 'shin'), devig(odds, 'additive')): self.assertAlmostEqual(a, b, places=9)

    def test_power_and_shin_shade_the_longshot_more_than_multiplicative(self):
        odds = [1.30, 8.5, 5.2]
        m, p, s = devig(odds, 'multiplicative'), devig(odds, 'power'), devig(odds, 'shin')
        self.assertLess(p[1], m[1]); self.assertLess(s[1], m[1]); self.assertGreater(p[0], m[0])


if __name__ == '__main__':
    unittest.main()
