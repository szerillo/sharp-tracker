"""Dec 23 NBA props calibration paper lane (sharp/nba_cal). Must run the study's exact frozen model: builder + features byte-identical
to the study (workspace research/process/nba_calibration_1223), coefficients unchanged, scorer reproducing the study's probabilities,
flag rule = blend lane's rule, bars ROI-based (no closing-line value), and the board line wired."""
import os, sys, json, math, hashlib, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'sharp', 'nba_cal'))
from sharp.nba_cal import score as S, injury as INJ
import common as C
HERE = os.path.join(ROOT, 'sharp', 'nba_cal')
SHA = {'common.py': 'efaf57c13cfeffd65b51d50fd1804ffcf4747946f1919d0601a974d5ebb3e2e9',      # = study common.py (commit 49f0ded)
       'build.py': 'c8eb649944e599e5139aa8df24a18696688608cc787efbdec7072952eeed2408',       # = study build.py
       'extract_rows.py': 'f9339d385fb972ddaa877dec314993cf298c1cadc80f2fbb1859206b01e09f74',  # prop_seg_1217/extract2.py, import-path line only
       'gzread.py': 'd422248d4206794d9074300e0aa613c07ea77f57f6cbb3266d48837dd0153d1d',
       'coef_frozen.json': '11f71f88c43cb2b6dacd4776e420797b28db544548e5abeb9a11ea3ca1fea131'}
FIX = os.path.join(ROOT, 'tests', 'fixtures', 'nba_cal_1223_rows.json')


class Frozen(unittest.TestCase):
    def test_files_pinned(self):
        for f, h in SHA.items():
            self.assertEqual(hashlib.sha256(open(os.path.join(HERE, f), 'rb').read()).hexdigest(), h, f)
        self.assertEqual(S.MODEL_HASH, SHA['coef_frozen.json'])

    def test_scorer_reproduces_study(self):
        for f in json.load(open(FIX)):
            self.assertAlmostEqual(S.p_cal(f['row']), f['p_cal'], places=10)

    def test_rule_matches_blend_lane(self):
        from sharp.nba_blend import score as B
        self.assertEqual((C.GAP, C.THR), (B.GAP, B.THR))
        for p, bo, bu in ((0.46, 1.9, 2.0), (0.47, 1.9, 2.0), (0.05, 1.9, 4.2), (0.95, 1.30, 3.0), (0.6, 1.9, 1.9)):
            a, b = C.pick(p, bo, bu), B.pick(dict(pB=p, bo=bo, bu=bu))
            self.assertEqual(a and a[0], b and b['side'])
            if a: self.assertAlmostEqual(a[3], b['edge'])

    def test_power_novig_fable_example(self):
        # Fable's worked example: over +105 / under -135 -> power fair over 0.4553
        self.assertAlmostEqual(C.power_fair(2.05, 1 + 100 / 135), 0.4553, places=3)


class Injury(unittest.TestCase):
    def test_slots_newest_first_before_t60(self):
        tip = dt.datetime(2026, 12, 24, 0, 10, tzinfo=dt.timezone.utc)          # 7:10 PM ET Dec 23
        t = INJ.et(tip) - dt.timedelta(minutes=60)
        s = INJ.slots('2026-12-23', t)
        self.assertEqual(s[0], '2026-12-23_06_00PM'); self.assertEqual(s[1], '2026-12-23_05_45PM'); self.assertEqual(len(s), 9)

    def test_resolve_ok_none_err(self):
        tip = dt.datetime(2026, 12, 24, 0, 10, tzinfo=dt.timezone.utc)
        rep = {}
        self.assertEqual(INJ.resolve(rep, '2026-12-23', tip, getter=lambda l: None if l.endswith('06_00PM') else dict(hdr='2026-12-23T17:45:00', rows=[], notsub=[])), 'ok')
        self.assertEqual(INJ.resolve({}, '2026-12-23', tip, getter=lambda l: None), 'none')
        self.assertEqual(INJ.resolve({}, '2026-12-23', tip, getter=lambda l: 'ERR'), 'err')
        # review fix: a newer slot erroring before an older good one -> wait ('err'), never a stale report
        self.assertEqual(INJ.resolve({}, '2026-12-23', tip, getter=lambda l: 'ERR' if l.endswith('06_00PM') else dict(hdr='2026-12-23T17:45:00', rows=[], notsub=[])), 'err')

    def test_report_asof_never_after_snapshot(self):
        R = {'2026-12-23': [(dt.datetime(2026, 12, 23, 22, 0, tzinfo=dt.timezone.utc), {}, set()),
                            (dt.datetime(2026, 12, 23, 23, 30, tzinfo=dt.timezone.utc), {}, set())]}
        snap = dt.datetime(2026, 12, 23, 23, 10, tzinfo=dt.timezone.utc)
        self.assertEqual(C.report_asof(R, '2026-12-23', snap)[0].hour, 22)


class Bars(unittest.TestCase):
    def rows(self, n, ret, p_cal=0.5):
        return [dict(key=str(i), day=f'2027-01-{1 + i % 28:02d}', p_ref=0.5, p_cal=p_cal, y=i % 2, stamp='cal_only' if ret is not None else '',
                     ret_cal=ret, ret_ref=None, edge_best=0.01, ret_best=ret) for i in range(n)]

    def test_collecting_then_kill_on_roi(self):
        from sharp.nba_cal import paper as P
        self.assertEqual(P.summarize(self.rows(100, None))['verdict'], 'COLLECTING')
        r = self.rows(2500, None)
        for x in r[:200]: x['ret_cal'] = -0.3; x['ret_best'] = -0.3
        s = P.summarize(r); self.assertEqual(s['verdict'], 'KILL'); self.assertIn('calibrated flags ROI', s['kill_reason'][0])

    def test_kill_on_drift(self):
        from sharp.nba_cal import paper as P
        s = P.summarize(self.rows(2500, None, p_cal=0.53)); self.assertEqual(s['verdict'], 'KILL')

    def test_verdict_sticky(self):
        from sharp.nba_cal import paper as P
        s = P.summarize(self.rows(100, None), prev=dict(verdict='KILL', kill_reason=['x']))
        self.assertEqual((s['verdict'], s['kill_reason']), ('KILL', ['x']))

    def test_no_clv(self):
        for f in ('paper.py', 'score.py', 'common.py', 'build.py'):
            t = open(os.path.join(HERE, f)).read().lower()
            self.assertNotIn('clv', t.replace('no closing-line value', '')); self.assertNotIn('closing line', t)


class Wiring(unittest.TestCase):
    def test_board_and_workflow(self):
        h = open(os.path.join(ROOT, 'index.html')).read()
        self.assertIn("id: 'nbacal'", h); self.assertIn('data/state/nba_cal_paper.json', h); self.assertIn('window._NBC] = side', h)
        w = open(os.path.join(ROOT, '.github', 'workflows', 'nba_cal_paper.yml')).read()
        self.assertIn('python3 sharp/nba_cal/paper.py', w); self.assertNotIn('ODDS_API_KEY', w)


if __name__ == '__main__':
    unittest.main()
