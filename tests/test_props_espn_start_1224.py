"""12/24: props_live board rows get ESPN's start when it differs from the Odds API commence_time by > 5 min (Sensabaugh bug:
Odds API 00:40Z, ESPN tip 00:30Z). start becomes the earlier time, start_odds keeps the Odds API time, start_espn the ESPN one."""
import os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from sharp import props_live as P


def row(start='2026-12-24T00:40:00Z', espn='401910178'):
    return dict(key='k|player_threes|Brice Sensabaugh|1.5', sport='nba', espn=espn, start=start)


class EspnStart(unittest.TestCase):
    def test_sensabaugh_stamped_earlier(self):
        r = row(); n = P.stamp_espn_start([r], lambda sp, eid: '2026-12-24T00:30Z')
        self.assertEqual(n, 1)
        self.assertEqual((r['start'], r['start_odds'], r['start_espn']), ('2026-12-24T00:30:00Z', '2026-12-24T00:40:00Z', '2026-12-24T00:30:00Z'))
        # idempotent on the next pass
        self.assertEqual(P.stamp_espn_start([r], lambda sp, eid: '2026-12-24T00:30Z'), 1)
        self.assertEqual((r['start'], r['start_odds']), ('2026-12-24T00:30:00Z', '2026-12-24T00:40:00Z'))

    def test_within_5_min_untouched(self):
        r = row(); self.assertEqual(P.stamp_espn_start([r], lambda sp, eid: '2026-12-24T00:37Z'), 0)
        self.assertEqual(r, row())

    def test_espn_later_keeps_odds_start(self):
        r = row(); P.stamp_espn_start([r], lambda sp, eid: '2026-12-24T01:00Z')
        self.assertEqual(r['start'], '2026-12-24T00:40:00Z'); self.assertEqual(r['start_espn'], '2026-12-24T01:00:00Z')

    def test_no_espn_or_error_untouched(self):
        a, b = row(espn=None), row()
        def boom(sp, eid): raise RuntimeError('x')
        self.assertEqual(P.stamp_espn_start([a], lambda sp, eid: '2026-12-24T00:30Z'), 0)
        self.assertEqual(P.stamp_espn_start([b], boom), 0)
        self.assertEqual((a, b), (row(espn=None), row()))


if __name__ == '__main__':
    unittest.main()
