"""12/5: wallet grading walk-forward check and position netting (sharp/research/wallet_grades.py). No network.
Run: python3 -m unittest tests.test_wallet_grades
With WG_FOLDS=<OUT>_folds.json it also re-checks a real run's folds."""
import json, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp.research import wallet_grades as WG


def fill(w, side, usd, price, line=None, mk='spread', ev='1', start='2026-11-20T00:00Z'):
    return dict(w=w, event_id=ev, mtype=mk, side_std=side, usd=usd, price=price, side_line=line, sport='nba', game_start=start)


class WalletGrades(unittest.TestCase):
    def test_leak_check_catches_a_future_game_in_the_fit(self):
        ok = [dict(cut='2026-11-16', end='2026-11-23', fit_starts=['2026-11-15T23:00Z'], score_starts=['2026-11-16T00:00Z', '2026-11-22T23:00Z'])]
        self.assertTrue(WG.check_no_leak(ok))
        with self.assertRaises(AssertionError): WG.check_no_leak([dict(ok[0], fit_starts=['2026-11-16T00:00Z'])])
        with self.assertRaises(AssertionError): WG.check_no_leak([dict(ok[0], score_starts=['2026-11-15T22:00Z'])])
        with self.assertRaises(AssertionError): WG.check_no_leak([dict(ok[0], score_starts=['2026-11-23T01:00Z'])])

    def test_netting_two_sided_and_arb(self):
        P = {p['w']: p for p in WG.positions([fill('a', 'home', 300, 0.5, -3.5), fill('a', 'away', 100, 0.55, 3.5),       # netted, two-sided
                                                fill('b', 'home', 200, 0.48, -3.5), fill('b', 'away', 200, 0.49, 3.5),      # arb: 0.48 + 0.49 < 1
                                                fill('c', 'over', 50, 0.5, 220.5, mk='total'), fill('c', 'over', 150, 0.52, 221.5, mk='total')])}
        self.assertEqual((P['a']['side'], P['a']['net'], P['a']['two'], P['a']['arb']), ('home', 200, True, False))
        self.assertTrue(P['b']['arb'])
        self.assertEqual((P['c']['line'], P['c']['two'], round(P['c']['price'], 3)), (221.5, False, 0.515))

    def test_margin_caps_one_wallet_at_40_percent(self):
        L = [dict(w='a', side='home', net=900), dict(w='b', side='home', net=50), dict(w='c', side='away', net=50)]
        m, side = WG.margin(L)
        self.assertEqual(side, 'home'); self.assertAlmostEqual(m, 400 + 50 - 50)

    def test_grading_at_the_wallets_line(self):
        self.assertEqual(WG.won('spread', 'away', 3.5, (100, 97)), 1)
        self.assertEqual(WG.won('spread', 'home', -3.0, (100, 97)), None)        # push
        self.assertEqual(WG.won('total', 'under', 200.5, (100, 97)), 1)

    @unittest.skipUnless(os.environ.get('WG_FOLDS'), 'set WG_FOLDS to re-check a real run')
    def test_real_run_has_no_leak(self):
        self.assertTrue(WG.check_no_leak(json.load(open(os.environ['WG_FOLDS']))['folds']))


if __name__ == '__main__':
    unittest.main()
