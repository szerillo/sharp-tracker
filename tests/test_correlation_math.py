"""11/29: pin the math behind docs/validation/correlation_ml_totals.md (Parts 1 to 3), with values worked out by hand.
Run: python3 -m unittest tests.test_correlation_math"""
import datetime as dt, math, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp.research import corr_ml_totals as C1, corr_tt_side as C2, corr_same_night as C3

UTC = dt.timezone.utc


def table(a11, a10, a01, a00):
    return [(1, 1)] * a11 + [(1, 0)] * a10 + [(0, 1)] * a01 + [(0, 0)] * a00


class Phi(unittest.TestCase):
    def test_known_table(self):
        # 2x2 of 40/10/10/40: phi = (40*40 - 10*10) / sqrt(50*50*50*50) = 0.6
        s = C1.phi_stats(table(40, 10, 10, 40))
        self.assertAlmostEqual(s['phi'], 0.6, places=4)
        self.assertEqual(s['n'], 100)
        self.assertLess(s['lo'], 0.6); self.assertGreater(s['hi'], 0.6)

    def test_independent_and_complement(self):
        self.assertAlmostEqual(C1.phi_stats(table(25, 25, 25, 25))['phi'], 0.0, places=6)
        a = C1.phi_stats(table(30, 20, 10, 40)); b = C1.phi_stats([(1 - x, 1 - y) for x, y in table(30, 20, 10, 40)])
        self.assertAlmostEqual(a['phi'], b['phi'], places=6)          # phi(fav, Over) == phi(dog, Under): Part 1's point

    def test_lifts(self):
        # P(A)=0.5, P(B)=0.4, P(A&B)=0.3: lift B|A = 0.6-0.4 = 0.2; lift notB|notA = P(notA&notB)/P(notA) - P(notB) = 0.4/0.5 - 0.6 = 0.2
        s = C1.phi_stats(table(30, 20, 10, 40))
        self.assertAlmostEqual(s['lift_B_given_A'], 0.2, places=4); self.assertAlmostEqual(s['lift_notB_given_notA'], 0.2, places=4)
        # unequal win rates: P(A)=0.7, P(B)=0.5, P(A&B)=0.4 -> cov 0.05; lift B|A = 0.05/0.7, lift notB|notA = 0.05/0.3
        s = C1.phi_stats(table(40, 30, 10, 20))
        self.assertAlmostEqual(s['lift_B_given_A'], round(0.05 / 0.7, 4), places=4)
        self.assertAlmostEqual(s['lift_notB_given_notA'], round(0.05 / 0.3, 4), places=4)

    def test_small_sample_is_not_scored(self):
        self.assertEqual(C1.phi_stats(table(5, 5, 5, 5)), dict(n=20))


class VarRatio(unittest.TestCase):
    def test_independent_identical_opposite(self):
        ind = [(x, y) for x in (1.0, -1.0) for y in (1.0, -1.0)] * 10
        self.assertAlmostEqual(C1.var_ratio(ind), 1.0, places=4)
        same = [(1.0, 1.0), (-1.0, -1.0)] * 20
        self.assertAlmostEqual(C1.var_ratio(same), 2.0, places=4)                # one bet doubled
        opp = [(1.0, -1.0), (-1.0, 1.0)] * 20
        self.assertAlmostEqual(C1.var_ratio(opp), 0.0, places=4)                 # a perfect hedge


class SameNight(unittest.TestCase):
    def test_pair_counts_and_phi(self):
        # a night of 4 games, 2 Overs: OO = 1 pair, OU = 4, UU = 1
        G = [(dt.datetime(2026, 1, 1, 19, i, tzinfo=UTC), o) for i, o in enumerate((1, 1, 0, 0))]
        self.assertEqual(C3.night_counts(G), (1.0, 4, 1.0))
        self.assertEqual(C3.window_counts(G), (1, 4, 1))
        self.assertAlmostEqual(C3.phi_from(1, 4, 1), (1 / 6 - 0.25) / 0.25, places=6)   # = -1/3 within one night (sampling without replacement)

    def test_window_respects_60_minutes(self):
        t = lambda h: dt.datetime(2026, 1, 1, h, 0, tzinfo=UTC)
        G = [(t(19), 1), (t(19), 1), (t(22), 1)]
        self.assertEqual(C3.window_counts(G), (1, 0, 0))                         # only the two 19:00 games pair

    def test_bootstrap_is_seeded(self):
        per = {i: (i % 3, 2, 1) for i in range(40)}
        self.assertEqual(C3.boot(per, reps=200), C3.boot(per, reps=200))


class TeamTotalSide(unittest.TestCase):
    def test_implied_team_totals_and_cover(self):
        # home favorite -7 (p 0.75), total 45: fav implied (45+7)/2 = 26, dog 19. Final 28-17: fav over, dog under, fav covers by 4, fav wins.
        g = dict(start=dt.datetime(2025, 10, 1, 17, tzinfo=UTC), regular=True, p_close=0.75, sp_close=-7.0, tot_close=45.0, hs=28, as_=17)
        saved = C2.RR.load
        try:
            C2.RR.load = lambda sport: [g]
            r = C2.games('nfl')[0]
        finally:
            C2.RR.load = saved
        self.assertEqual((r['fav_tt'], r['dog_tt'], r['fav_cover'], r['fav_won']), (1, 0, 1, 1))


if __name__ == '__main__':
    unittest.main()
