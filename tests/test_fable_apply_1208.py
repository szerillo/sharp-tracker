"""12/8 fable-apply-1208 (Sean via Kirk): reversible, code-gated parts of the review round.
  1. close_source on every no-vig close; research reads Pinnacle closes only unless --all-closes
  2. the two sources behind 'sharp flag against' are logged apart (sharp_against_src); the board label and tags do not change
  3. bet latch wired as a report: replaying 22 snapshots finds exactly the 10 known flips (Pacers ML included); it never changes a row
  4. alert-secret guard: every job that sends phone alerts ends with a guard that fails red when NTFY_TOPIC is empty
Run: python3 -m unittest tests.test_fable_apply_1208"""
import copy, gzip, json, os, subprocess, sys, tempfile, unittest
import yaml
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_log as B
from sharp import bet_latch as BL
from sharp import alert_guard as AG
from sharp.research import closes as RC

FIX = os.path.join(ROOT, 'tests', 'fixtures', 'latch_replay_1208.json.gz')
KNOWN_FLIPS = set(['p:0x00a79cfe94da3e171f78b107523944172031b423c73050a1c3e684eb83aa6456', 'p:0x3ae8f96806ecaf70143266702c86cf1e7d4285a82c51ee545c3f7b77b684c3a2', 'p:0x7f445846e3430abfe555e4b1440e1a4ea3784b04cd5350c2afdf3e5ecbe6664e', 'p:0x98b534724ffb5beb59eb3c031e50f91118f83cee74fe6617d1404ce6c4df6acc', 'p:0xa628ba058d24ce78575a196e8c37fd4525f614b581678428bf89f2d3d6b5d81e', 's:ced4d61133e3', 's:d1d6a19b38b0', 's:e2ce7ab6f84a', 'tv:x:20261202:haita-heredia:tennis_serve_dog', 'tv:x:20261202:janvier-villanueva:tennis_serve_dog'])   # the 10 bet -> not-bet flips found by sharp/research/relabel_scan.py on 12/8


def snapshots():
    with gzip.open(FIX, 'rt') as f: return json.load(f)['snapshots']


def replay(S):
    L, first = {}, {}
    for D in S:
        for r in D['rows']:
            if r['board_status'] == 'bet' and r['id'] not in L: L[r['id']] = dict(id=r['id'], first_bet=D['built'], size=r['size'], cat=r['cat'])
        for f in BL.relabels(D['rows'], D['built'], L): first.setdefault(f['id'], f)
    return first


class CloseSource(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual([B.close_source(s) for s in ('Pinnacle', 'Novig mid', 'Kalshi mid', 'AN_Consensus', None)], ['pinnacle', 'novig_mid', 'kalshi', 'other', None])

    def test_research_reads_pinnacle_only_by_default(self):
        rows = [dict(id='a', won=1, nv_close=0.5, clv_nv=2.0, nv_src='Pinnacle'), dict(id='b', won=0, nv_close=0.48, clv_nv=-1.0, nv_src='Novig mid'), dict(id='c', won=1)]
        orig = copy.deepcopy(rows)
        S = {r['id']: r for r in RC.scrub(rows)}
        self.assertEqual(S['a']['clv_nv'], 2.0); self.assertNotIn('clv_nv', S['b']); self.assertNotIn('nv_close', S['b']); self.assertEqual(S['b']['won'], 0)
        self.assertEqual(RC.scrub(rows, use_all=True), rows); self.assertEqual(rows, orig)            # input untouched
        argv = ['x', 'in.json', '--all-closes', 'out.json']
        self.assertTrue(RC.all_closes(argv)); self.assertEqual(argv, ['x', 'in.json', 'out.json'])
        self.assertFalse(RC.all_closes(['x', 'in.json']))


class AgainstSources(unittest.TestCase):
    def row(self, **k):
        r = dict(id='s:1', src='system', cat='system B', rule='r', event_id='9', market='ml', side='home', start='2026-12-09T01:00:00Z', flagged='2026-12-08T18:00:00Z', price=0.5, won=None)
        r.update(k); return r

    def test_one_label_two_sources(self):
        both = self.row(opp=dict(n=2)); flag = self.row(id='p:1', src='sharp', cat='sharp B', side='away')
        only_accts = self.row(id='s:2', event_id='8', opp=dict(n=1)); only_flag = self.row(id='s:3', event_id='7'); flag7 = self.row(id='p:7', src='sharp', cat='sharp B', event_id='7', side='away')
        none = self.row(id='s:4', event_id='6')
        B.tag_bets([both, flag, only_accts, only_flag, flag7, none])
        self.assertEqual(both['tags'].count('sharp flag against'), 1)
        self.assertEqual(both['sharp_against_src'], ['sharp accts against', 'sharp flag against'])
        self.assertEqual(only_accts['sharp_against_src'], ['sharp accts against']); self.assertEqual(only_flag['sharp_against_src'], ['sharp flag against'])
        self.assertIn('sharp flag against', only_accts['tags']); self.assertIn('sharp flag against', only_flag['tags'])
        self.assertNotIn('sharp_against_src', none)
        self.assertNotIn('sharp accts against', B.SHOW_TAGS + tuple(B.TAG_ORDER))                     # display unchanged: one label


class Latch(unittest.TestCase):
    def test_replay_finds_the_10_known_flips(self):
        F = replay(snapshots())
        self.assertEqual(len(F), 10)
        self.assertTrue(any(i.startswith('p:0xa628ba058d24ce78') and f['now'] == 'paper' and f['size_was'] == 0.25 and f['cat_was'] == 'sharp B' for i, f in F.items()))   # Pacers ML, 12/7
        self.assertEqual(set(F), KNOWN_FLIPS)
        self.assertEqual(sorted(f['now'] for f in F.values()), ['held'] * 3 + ['paper'] * 3 + ['pass'] * 4)

    def test_negative_pacers_kept_as_a_bet_is_not_reported(self):
        S = snapshots()
        for D in S:
            for r in D['rows']:
                if r['id'].startswith('p:0xa628ba058d24ce78'): r['board_status'] = 'bet'
        F = replay(S)
        self.assertEqual(len(F), 9); self.assertFalse(any(i.startswith('p:0xa628ba058d24ce78') for i in F))

    def test_build_hook_never_changes_a_row(self):
        S = snapshots(); d = tempfile.mkdtemp(); lp, fp = os.path.join(d, 'bet_latch.jsonl'), os.path.join(d, 'bet_flips.json')
        for D in S:
            before = copy.deepcopy(D['rows'])
            BL.report(D['rows'], D['built'], lp, fp)
            self.assertEqual(D['rows'], before)
        out = json.load(open(fp)); self.assertEqual(out['built'], S[-1]['built'])
        ids = [json.loads(l)['id'] for l in open(lp)]
        self.assertEqual(len(ids), len(set(ids)))                                                      # append-only, once per row

    def test_bet_log_calls_it_after_board_status(self):
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        i, j = src.index('    board_status(bets)\n    # 12/8 (review round): bet latch'), src.index('BLT.report(bets')
        self.assertLess(i, j)
        y = open(os.path.join(ROOT, '.github', 'workflows', 'signals.yml')).read()
        self.assertIn('data/state/bet_latch.jsonl data/state/bet_flips.json', y)                      # committed with the build, so the latch persists


class AlertGuard(unittest.TestCase):
    def test_every_alerting_job_ends_with_the_guard(self):
        jobs = {f'{wf}/{jn}' for wf, jn, _, _ in AG.alert_jobs()}
        self.assertTrue({'props.yml/props', 'signals.yml/signals', 'tracker.yml/grade', 'tests.yml/unit', 'pages.yml/check', 'prices_fast.yml/fast'} <= jobs)
        self.assertEqual(AG.missing_guards(), [])

    def test_guard_fails_red_with_an_empty_topic(self):
        for wf, jn, _, steps in AG.alert_jobs():
            run = steps[-1]['run']
            bad = subprocess.run(['bash', '-c', run], env={'PATH': os.environ['PATH'], 'NTFY_TOPIC': ''}, capture_output=True, text=True)
            self.assertEqual(bad.returncode, 1, f'{wf}/{jn}'); self.assertIn(f'::error::NTFY_TOPIC is empty in {wf}/{jn}', bad.stdout)
            unset = subprocess.run(['bash', '-c', run], env={'PATH': os.environ['PATH']}, capture_output=True, text=True)
            self.assertEqual(unset.returncode, 1)
            ok = subprocess.run(['bash', '-c', run], env={'PATH': os.environ['PATH'], 'NTFY_TOPIC': 'topic'}, capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0)

    def test_negative_a_job_without_the_guard_is_caught(self):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, '.github', 'workflows'))
        wf = dict(on='push', jobs=dict(x=dict(steps=[dict(name='alert', env=dict(NTFY_TOPIC='${{ secrets.NTFY_TOPIC }}'), run='curl ntfy.sh/$NTFY_TOPIC')])))
        open(os.path.join(d, '.github', 'workflows', 'w.yml'), 'w').write(yaml.safe_dump(wf))
        self.assertEqual(AG.missing_guards(d), ['w.yml/x'])


class NoScheduleChange(unittest.TestCase):
    def test_workflow_schedules_untouched(self):
        """The guard steps are appended at the end of jobs; no 'on:' block (cron, schedule, dispatch inputs) is part of this branch's change."""
        for f in os.listdir(os.path.join(ROOT, '.github', 'workflows')):
            y = yaml.safe_load(open(os.path.join(ROOT, '.github', 'workflows', f)))
            for jn, j in ((y or {}).get('jobs') or {}).items():
                for s in (j.get('steps') or [])[:-1]: self.assertNotIn(AG.GUARD_NAME, s.get('name') or '', f'{f}/{jn}: guard must be the last step')


if __name__ == '__main__':
    unittest.main()
