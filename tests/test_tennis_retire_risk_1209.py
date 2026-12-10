"""12/9 bet-sprint DG1: tennis retirement-risk research flag (sharp/research/tennis_retire_risk.py). Research only, no stake."""
import datetime as dt, os, sys, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp.research import tennis_retire_risk as T

U = dt.timezone.utc


class Retire(unittest.TestCase):
    def test_window_cuts_at_the_cut(self):
        t0 = dt.datetime(2026, 12, 1, 10, 0, tzinfo=U)
        L = [(t0, 0.80, 5), (t0 + dt.timedelta(hours=2), 0.70, 10), (t0 + dt.timedelta(hours=5), 0.01, 99)]   # last trade is in-play
        w = T.window(L, t0 + dt.timedelta(hours=4))
        self.assertEqual((w['first'], w['last'], w['vol']), (0.80, 0.70, 15))
        self.assertIsNone(T.window(L, t0))

    def test_levels(self):
        self.assertEqual(T.level_of('KXATPCHALLENGERMATCH'), 'Challenger')
        self.assertEqual(T.level_of('KXATPMATCH', 'Some Open', 'Qualifying 1st Round'), 'Qualifying')
        self.assertEqual(T.level_of('KXWTAMATCH', 'W75 ITF Event', 'R1'), 'ITF')
        self.assertEqual(T.level_of('KXATPMATCH', 'Paris Masters', 'Round of 32'), 'Main')

    def test_find_result_by_surnames_within_36h(self):

        import collections, json, tempfile
        with tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False) as f:
            f.write(json.dumps(dict(p1='Ana Lopez', p2='Kim Berg', start='2026-12-01T10:00Z', retired=True, winner='p2')) + '\n')
        R = T.load_results(f.name); os.unlink(f.name)
        self.assertTrue(T.find_result(R, 'A. Lopez', 'Kim Berg', dt.datetime(2026, 12, 1, 20, tzinfo=U))['retired'])
        self.assertIsNone(T.find_result(R, 'A. Lopez', 'Kim Berg', dt.datetime(2026, 12, 3, 20, tzinfo=U)))


if __name__ == '__main__':
    unittest.main()
