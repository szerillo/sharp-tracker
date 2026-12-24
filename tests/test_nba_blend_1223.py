"""Dec 23 NBA props blend paper lane (sharp/nba_blend). The lane must run the study's exact frozen model: builder byte-identical,
fitted numbers unchanged, scorer reproducing the study's probabilities, bet rule B unchanged, pass bar ROI-based (no CLV)."""
import os, sys, json, gzip, hashlib, unittest, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp.nba_blend import score as S, paper as P

STUDY_BUILD_SHA = 'aab9fc3d07f88f42f5bbe1e8475ea7524ab21e3627c568ed7fd647cb5534a71c'   # workspace research/nba_model_2026/build.py
FROZEN_SHA = '17c1f38c59dc9a6414797d1634bfbfa6ebccdfbd525d1714caa88abef1a0ace1'
FIX = os.path.join(ROOT, 'tests', 'fixtures', 'nba_blend_1223_rows.json')


class Frozen(unittest.TestCase):
    def test_builder_is_the_study_builder(self):
        b = open(os.path.join(ROOT, 'sharp', 'nba_blend', 'build_study.py'), 'rb').read()
        self.assertEqual(hashlib.sha256(b).hexdigest(), STUDY_BUILD_SHA)

    def test_model_numbers_frozen(self):
        self.assertEqual(S.MODEL_HASH, FROZEN_SHA)
        self.assertEqual(S.THR, 0.02); self.assertEqual(S.GAP, 0.0116)
        self.assertEqual(len(S.WB), 22); self.assertEqual(len(S.MB), 9)

    def test_scorer_reproduces_study_probabilities(self):
        # rows rebuilt from the study's data (sharp-tracker 1ae2d7869e0) with the study builder; pB/pA from the study's formulas
        for f in json.load(open(FIX)):
            r = dict(f['row']); S.score(r)
            self.assertAlmostEqual(r['pB'], f['pB'], places=12); self.assertAlmostEqual(r['pA'], f['pA'], places=12)
            b = S.pick(r)
            self.assertEqual(b and b['side'], f['side'])


class Rule(unittest.TestCase):
    def row(self, pB, bo, bu):
        return dict(pB=pB, bo=bo, bu=bu)

    def test_threshold_and_price_band(self):
        # under at 2.0 decimal: cost 0.5 + 0.0116; blend under prob 0.53 -> edge 0.0184 < 0.02 -> no bet
        self.assertIsNone(S.pick(self.row(0.47, 1.9, 2.0)))
        b = S.pick(self.row(0.46, 1.9, 2.0)); self.assertEqual(b['side'], 'under'); self.assertAlmostEqual(b['edge'], 0.54 - 0.5116)
        self.assertIsNone(S.pick(self.row(0.05, 1.9, 4.2)))       # +320 is outside -300..+300
        self.assertIsNone(S.pick(self.row(0.95, 1.30, 3.0)))      # -333 over is outside the band, under has no edge

    def test_grading(self):
        self.assertAlmostEqual(S.ret(0.5116, True), (1 - 0.5116) / 0.5116)
        self.assertEqual(S.ret(0.5116, False), -1.0); self.assertEqual(S.ret(0.5116, None), 0.0)


class Inputs(unittest.TestCase):
    def test_core60_record_matches_archive_text_filter(self):
        d = dict(game_id='a' * 32, start='2026-12-24T00:10:00Z', home='H', away='A', snap='2026-12-23T23:05:36Z', asked='2026-12-23T23:10:00Z',
                 markets='player_points', status='ok', bookmakers=[])
        line = json.dumps(P.to_p3(d), separators=(',', ':'))
        self.assertIn('"snap":"t60"', line); self.assertIn('"game_id":"' + 'a' * 32 + '"', line)
        self.assertEqual(json.loads(line)['ts'], d['snap'])         # the builder's leakage check uses the real snapshot time

    def test_pinnacle_snapshot_to_game_line_rows(self):
        snap = dict(timestamp='2026-12-23T23:05:00Z', data=[dict(id='g1', commence_time='2026-12-24T00:10:00Z', home_team='Hawks', away_team='Pistons',
                    bookmakers=[dict(key='pinnacle', markets=[dict(key='spreads', outcomes=[dict(name='Hawks', price=1.95, point=3.5), dict(name='Pistons', price=1.93, point=-3.5)]),
                                                              dict(key='totals', outcomes=[dict(name='Over', price=1.9, point=231.5), dict(name='Under', price=1.98, point=231.5)])])]),
                                                            dict(id='other', commence_time='x', home_team='a', away_team='b', bookmakers=[])])
        rows = P.pin_rows_from_snapshot(snap, {'g1'})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['books']['pinnacle'], {'sp': [3.5, 1.95, 1.93], 'tot': [231.5, 1.9, 1.98]})   # home spread first, as p2_eu


class PassBar(unittest.TestCase):
    def test_verdicts(self):
        self.assertEqual(P.verdict(149, -0.30, -0.5, -0.1), 'COLLECTING')     # no kill before 150
        self.assertEqual(P.verdict(150, -0.06, -0.15, 0.03), 'KILL')
        self.assertEqual(P.verdict(200, -0.01, -0.08, -0.001), 'KILL')
        self.assertEqual(P.verdict(399, 0.08, 0.01, 0.15), 'COLLECTING')
        self.assertEqual(P.verdict(400, 0.04, 0.002, 0.08), 'PASS')
        self.assertEqual(P.verdict(400, 0.04, -0.01, 0.09), 'NOT PASSED')

    def test_summary_no_clv_and_paper(self):
        rows = [dict(day='2026-12-2%d' % (i % 5 + 3), ret=(0.9 if i % 2 else -1.0), stat='reb', side='under') for i in range(10)]
        s = P.summarize(rows)
        self.assertEqual(s['n'], 10); self.assertEqual(s['wl'], '5-5'); self.assertEqual(s['verdict'], 'COLLECTING')
        self.assertIn('No closing-line value', s['pass_bar'])
        self.assertNotIn('clv', json.dumps(s).lower().replace('no closing-line value', ''))


class FirstRun(unittest.TestCase):
    def test_zero_bets_on_fresh_sparse_checkout_writes_summary(self):
        """12/23 CI failure (run 51463855965): no new bets + no data/state/ dir -> FileNotFoundError on the summary write."""
        d = tempfile.mkdtemp(); keep = (P.ROWS, P.SUMMARY, P.CORE60, P.stage, P.build, sys.argv)
        try:
            P.ROWS = os.path.join(d, 'state', 'nba_blend_paper.jsonl'); P.SUMMARY = os.path.join(d, 'state', 'nba_blend_paper.json')
            P.CORE60 = os.path.join(d, 'none.jsonl.gz'); P.stage = lambda tmp: 0; P.build = lambda tmp: ([], 'stub')
            sys.argv = ['paper.py', '--no-fetch']
            P.main()
            s = json.load(open(P.SUMMARY))
            self.assertEqual(s['n'], 0); self.assertEqual(s['verdict'], 'COLLECTING'); self.assertFalse(os.path.exists(P.ROWS))
        finally:
            P.ROWS, P.SUMMARY, P.CORE60, P.stage, P.build, sys.argv = keep


class Board(unittest.TestCase):
    def test_board_lists_the_paper_signal(self):
        h = open(os.path.join(ROOT, 'index.html')).read()
        self.assertIn("id: 'nbablend'", h); self.assertIn('nba_blend_paper.json', h)
        self.assertIn('never placed', h)


if __name__ == '__main__':
    unittest.main()
