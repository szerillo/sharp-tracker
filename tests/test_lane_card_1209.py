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


if __name__ == '__main__':
    unittest.main()
