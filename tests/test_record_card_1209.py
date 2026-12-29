"""12/9 bet-sprint: lane record card (sharp/record_card.py): z-score, drawdown, held-out span, calibration greying, baseline row."""
import math, os, sys, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import record_card as RC


def r(i, p, won, lane='wind1014', start=None, size=0.25, status='bet', sport='nfl', bt='total', side='under', src='system'):
    return dict(id=f'x{i}', src=src, cat='system A', rule=lane, price=p, won=won, start=start or f'2026-11-{10 + i % 18:02d}T00:00:00Z',
                size=size, board_status=status, sport=sport, bet_type=bt, market=bt, side=side, event_id=f'e{i}')


class Card(unittest.TestCase):
    def test_z_is_zero_mean_under_fair_price(self):
        # at p = 0.5, +1 / -1 per bet, variance 1 each: 3 wins 1 loss -> units 2, z = 2 / sqrt(4) = 1.0
        z, n = RC.zscore([r(0, .5, 1), r(1, .5, 1), r(2, .5, 1), r(3, .5, 0)])
        self.assertEqual((z, n), (1.0, 4))
        # a favourite at 0.8 bet to win 1u risks 4u: var = .8*1 + .2*16 = 4 -> a single win is z 0.5
        self.assertEqual(RC.zscore([r(0, .8, 1)])[0], 0.5)

    def test_drawdown_and_running(self):
        s = RC.stats([r(0, .5, 1), r(1, .5, 0), r(2, .5, 0), r(3, .5, 1)])
        self.assertEqual((s['units'], s['max_dd'], s['n'], s['roi']), (0.0, -2.0, 4, 0.0))
        self.assertEqual([x[1] for x in s['running']], [1.0, 0.0, -1.0, 0.0])

    def test_calibration_greys_small_buckets(self):
        rows = [r(i, .52, 1 if i % 2 else 0) for i in range(30)] + [r(99, .81, 1)]
        cal = {c['bucket']: c for c in RC.calibration(rows)}
        self.assertTrue(cal['50-55%']['called']); self.assertEqual(cal['50-55%']['n'], 30); self.assertEqual(cal['50-55%']['hit'], 50.0)
        self.assertFalse(cal['80-85%']['called'])

    def test_held_out_from_first_real_money_row_else_8_weeks(self):
        L = [r(0, .5, 1, size=0, status='paper', start='2026-10-01T00:00:00Z'), r(1, .5, 1, start='2026-11-02T00:00:00Z')]
        self.assertEqual(RC.oos_start(L, '2026-12-10T00:00:00Z'), ('2026-11-02T00:00:00Z', 'first real-money row'))
        self.assertEqual(RC.oos_start(L[:1], '2026-12-10T00:00:00Z')[0], '2026-10-15T00:00:00Z')

    def test_baseline_same_kind_same_span_without_the_lane(self):
        lane = [r(0, .5, 1, start='2026-11-20T00:00:00Z')]
        other = [r(1, .5, 0, lane='x', start='2026-11-21T00:00:00Z'), r(2, .5, 0, lane='x', start='2026-11-01T00:00:00Z'),
                 r(3, .5, 0, lane='x', start='2026-11-22T00:00:00Z', sport='nba'), dict(r(4, .5, 1, lane='Kalshi move', start='2026-11-23T00:00:00Z', src='watch'), cat='watch')]
        b = RC.baseline(lane + other, 'wind1014', lane, '2026-11-15T00:00:00Z')
        self.assertEqual(sorted(x['id'] for x in b), ['x1', 'x4'])          # in span, same sport + bet type, watch rows count, lane excluded

    def test_build_flags_no_edge_over_baseline_display_only(self):
        rows = [r(i, .5, 0, start=f'2026-11-{20 + i}T00:00:00Z') for i in range(3)] + [r(10 + i, .5, 1, lane='x', start=f'2026-11-{20 + i}T00:00:00Z') for i in range(3)]
        for i, x in enumerate(rows[3:]): x['event_id'] = f'o{i}'
        out = RC.build(dict(built='2026-12-10T00:00:00Z', rows=rows))
        c = {k['lane']: k for k in out['cards']}['wind1014']
        self.assertEqual(c['flag'], 'no edge over baseline'); self.assertTrue(c['live'])
        self.assertEqual(set(c), {'lane', 'live', 'all', 'held_out', 'baseline', 'flag', 'calibration'})   # no tier / size / cap field


if __name__ == '__main__':
    unittest.main()
