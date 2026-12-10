"""Lane record card (12/9): flat 1u grading, z, drawdown, calibration greying, frozen tags read only pre-start data, pick files never rewritten."""
import os, sys, json, math, hashlib, tempfile, unittest, datetime as dt
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import lane_card as LC


def row(i, p, won, start, **k):
    b = dict(id=f'x{i}', src='system', cat='lean C', rule='cfb_wind14', sport='cfb', event_id=str(i), game='A @ B', start=start, market='total',
             side='under', line=45.5, flagged='2026-11-01T00:00:00Z', venue='Novig', price=p, won=won, bet_type='total')
    b.update(k); return b


class T(unittest.TestCase):
    def test_flat_units(self):
        self.assertAlmostEqual(LC.flat(0.6, 1)[0], 1.0)                 # favorite: to win 1u
        self.assertAlmostEqual(LC.flat(0.6, 0)[0], -1.5)                # risk p/(1-p)
        self.assertAlmostEqual(LC.flat(0.4, 1)[0], 1.5)                 # dog: risk 1u
        self.assertAlmostEqual(LC.flat(0.4, 0)[0], -1.0)
        self.assertEqual(LC.flat(0.4, 0.5)[2], 0.0)                      # pushes carry no variance

    def test_expected_units_zero_at_implied(self):
        for p in (0.2, 0.5, 0.7):
            e = p * LC.flat(p, 1)[0] + (1 - p) * LC.flat(p, 0)[0]
            self.assertAlmostEqual(e, 0.0)
            v = p * LC.flat(p, 1)[0] ** 2 + (1 - p) * LC.flat(p, 0)[0] ** 2
            self.assertAlmostEqual(v, LC.flat(p, 1)[2])

    def test_summ_z_and_drawdown(self):
        L = [row(1, 0.5, 1, '2026-11-02T00:00:00Z'), row(2, 0.5, 0, '2026-11-03T00:00:00Z'), row(3, 0.5, 0, '2026-11-04T00:00:00Z')]
        s = LC.summ(L)
        self.assertEqual((s['w'], s['l'], s['units']), (1, 2, -1.0))
        self.assertAlmostEqual(s['z'], -1 / math.sqrt(3), places=3)
        pts, dd = LC.running(L)
        self.assertEqual([p[1] for p in pts], [1.0, 0.0, -1.0]); self.assertEqual(dd, 2.0)

    def test_calibration_greys_small_buckets(self):
        L = [row(i, 0.52, i % 2, '2026-11-02T00:00:00Z') for i in range(30)] + [row(99, 0.31, 1, '2026-11-02T00:00:00Z')]
        c = {b['lo']: b for b in LC.calibration(L)}
        self.assertTrue(c[50]['called']); self.assertEqual(c[50]['n'], 30)
        self.assertFalse(c[30]['called'])

    def test_frozen_tags_ignore_post_start(self):
        b = row(1, 0.5, 1, '2026-11-02T00:00:00Z', also=[dict(src='system', flagged='2026-11-02T01:00:00Z')],
                **{'with': dict(first='2026-11-02T02:00:00Z', usd=500)}, opp=dict(first='2026-11-01T10:00:00Z', usd=100))
        t = LC.frozen_tags(b)
        self.assertEqual(t['sources'], '1 (the lane alone)')             # the joiner and the sharp came after the start
        self.assertEqual(t['share'], 'all against us')                   # only the pre-start opposing money counts

    def test_pick_files_never_rewritten(self):
        with tempfile.TemporaryDirectory() as d:
            R = [row(1, 0.5, 1, '2026-11-02T00:00:00Z'), row(2, 0.5, None, '2026-11-05T00:00:00Z')]
            now = dt.datetime(2026, 11, 3, tzinfo=dt.timezone.utc)
            self.assertEqual(LC.write_pick_files(d, R, now), ['2026-11-01'])      # 11/02 00:00Z is 11/01 ET; 11/05 has not started
            f = os.path.join(d, 'data', 'state', 'picks', '2026-11-01.json'); h = open(f, 'rb').read()
            line = json.loads(open(os.path.join(d, 'data', 'state', 'picks', 'hashes.jsonl')).read().splitlines()[0])
            self.assertEqual(line['sha256'], hashlib.sha256(h).hexdigest())
            R[0]['cat'] = 'system A'                                      # a later re-tag
            self.assertEqual(LC.write_pick_files(d, R, now), [])
            self.assertEqual(open(f, 'rb').read(), h)                      # the published file is untouched, so the re-tag shows on a re-hash
            self.assertNotEqual(hashlib.sha256(LC.pick_bytes([R[0]])).hexdigest(), line['sha256'])

    def test_baseline_result(self):
        self.assertEqual(LC.result('total', 'under', 45.5, 20, 21), 1)
        self.assertEqual(LC.result('spread', 'away', 3, 24, 21), 0.5)
        self.assertEqual(LC.result('ml', 'home', None, 3, 2), 1)
        self.assertTrue(LC.same_team('Los Angeles Clippers', 'LA Clippers'))
        self.assertFalse(LC.same_team('Ohio State Buckeyes', 'Oregon Ducks'))

    def test_tear_drawdown_rolling_monthly(self):
        L = [row(i, 0.5, w, f'2026-11-{2 + i:02d}T18:00:00Z') for i, w in enumerate([1, 0, 0, 1, 0])]
        d = LC.drawdown(L)
        self.assertEqual(d['series'], [0.0, 1.0, 2.0, 1.0, 2.0]); self.assertEqual((d['max'], d['open'], d['bets_since_peak']), (2.0, 2.0, 4))
        self.assertEqual(LC.rolling_roi(L, 3), [-33.33, -33.33, -33.33])
        m = LC.monthly(L); self.assertEqual(len(m), 1); self.assertEqual((m[0]['w'], m[0]['l'], m[0]['units']), (2, 3, -1.0))

    def test_spearman(self):
        self.assertAlmostEqual(LC.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(LC.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
        self.assertAlmostEqual(LC.spearman([1, 2, 3], [5, 5, 9]), 0.8660254, places=6)     # ties get average ranks

    def test_factor_check_finds_a_real_edge(self):
        # bigger edge -> more wins: deciles should climb and the CI should sit above 0
        L = []
        for i in range(400):
            e = (i % 40) / 4                                    # edge 0 to 9.75 points
            L.append(row(i, 0.5, 1 if (i * 7919) % 100 < 30 + 5 * e else 0, f'2026-11-{1 + i % 28:02d}T18:00:00Z', fair_at_flag=0.5 + e / 100, event_id=str(i)))
        f = LC.factor_check(L)
        self.assertTrue(f['computed']); self.assertEqual(sum(d['n'] for d in f['deciles']), 400)
        self.assertGreater(f['spearman'], 0.8); self.assertGreater(f['ci'][0], 0)
        self.assertFalse(LC.factor_check(L[:99])['computed'])


if __name__ == '__main__':
    unittest.main()
