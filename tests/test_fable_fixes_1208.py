"""12/8 review-round fixes (research branch).
  1. props job: every repo module props_live / props_loop can import is inside props.yml's sparse checkout (the 12/5-12/8 outage:
     ModuleNotFoundError: loggers), and a run where every props_live pass failed exits 1
  2. stale-state alert: an unsent phone alert is recorded and printed, never silent
  3. bet latch: a row once shown as a bet and later relabeled is reported; a row that stays a bet is not
Run: python3 -m unittest tests.test_fable_fixes_1208"""
import ast, io, json, os, re, sys, tempfile, unittest
from contextlib import redirect_stdout
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_latch as BL
from sharp import props_loop as PL

LOCAL = ('sharp', 'loggers', 'tools')


def local_imports(path, seen=None):
    """Every repo-local module a file imports, at any depth (function-level imports included), followed recursively."""
    seen = seen if seen is not None else set()
    with open(os.path.join(ROOT, path)) as f: tree = ast.parse(f.read())
    for n in ast.walk(tree):
        mods = [n.module] if isinstance(n, ast.ImportFrom) and n.module else [a.name for a in n.names] if isinstance(n, ast.Import) else []
        for m in mods:
            if m.split('.')[0] not in LOCAL: continue
            p = m.replace('.', '/') + '.py'
            if not os.path.exists(os.path.join(ROOT, p)) or p in seen: continue
            seen.add(p); local_imports(p, seen)
    return seen


def sparse_patterns():
    with open(os.path.join(ROOT, '.github', 'workflows', 'props.yml')) as f: y = f.read()
    blk = re.search(r'sparse-checkout: \|\n((?:\s+/\S+\n)+)', y).group(1)
    return [l.strip() for l in blk.splitlines() if l.strip()]


def covered(path, pats): return any(('/' + path) == p or (p.endswith('/') and ('/' + path).startswith(p)) for p in pats)


class PropsJob(unittest.TestCase):
    def test_sparse_checkout_holds_every_module_the_props_job_imports(self):
        pats = sparse_patterns(); need = {'sharp/props_loop.py', 'sharp/props_live.py'}
        for f in list(need): need |= local_imports(f)
        missing = sorted(p for p in need if not covered(p, pats))
        self.assertEqual(missing, [], f'props.yml sparse checkout is missing {missing}')
        self.assertIn('loggers/box_scores.py', need)                     # the import that broke the lane on 12/5

    def test_negative_the_check_catches_the_12_5_outage(self):
        pats = [p for p in sparse_patterns() if 'loggers' not in p]      # the workflow as it was deployed 12/4
        need = local_imports('sharp/props_live.py')
        self.assertIn('loggers/box_scores.py', [p for p in need if not covered(p, pats)])

    def test_all_passes_failed_is_a_failed_run(self):
        self.assertEqual(PL.exit_code([dict(ok=False), dict(ok=False)]), 1)
        self.assertEqual(PL.exit_code([dict(idle=True, ok=False)]), 1)
        self.assertEqual(PL.exit_code([dict(ok=False), dict(ok=True)]), 0)       # one bad pass in a good loop is not an outage
        self.assertEqual(PL.exit_code([]), 0)


class StaleAlert(unittest.TestCase):
    def test_unsent_alert_is_recorded_and_printed(self):
        from sharp import pages_watch as PW
        d = tempfile.mkdtemp(); out = os.path.join(d, 'pages_watch.json')
        real_open = open
        def fake_open(p, *a, **k):
            p = str(p)
            if p.endswith('bet_log.json'): return io.StringIO(json.dumps(dict(built='2026-12-08T06:41:53Z')))
            if p.endswith('props_live.json'): return io.StringIO(json.dumps(dict(built='2026-12-05T04:35:40Z')))
            if p.endswith('tennis_watch.json'): return io.StringIO(json.dumps(dict(built='2026-12-08T06:40:00Z')))
            return real_open(p, *a, **k)
        buf = io.StringIO()
        with mock.patch.object(PW, 'OUT', out), mock.patch('builtins.open', fake_open), mock.patch.dict(os.environ, {}, clear=False), \
             mock.patch('urllib.request.urlopen', side_effect=OSError('offline')), redirect_stdout(buf):
            os.environ.pop('NTFY_TOPIC', None); PW.main()
        st = json.load(real_open(out)); rec = st['files']['data/state/props_live.json']
        self.assertTrue(rec['stale']); self.assertIn('NOT sent', rec['alert_unsent']); self.assertIn('::error::NTFY_TOPIC is not set', buf.getvalue())
        self.assertNotIn('alert_unsent', st['files']['data/state/tennis_watch.json'])


class Latch(unittest.TestCase):
    def test_relabel_after_being_shown_as_a_bet_is_reported(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, 'bet_latch.jsonl')
        pacers = dict(id='p:pacers', board_status='bet', size=0.25, cat='sharp B', price=0.55, start='2026-12-08T00:00:00Z')
        keep = dict(id='s:keep', board_status='bet', size=0.25, cat='system A', price=0.5, start='2026-12-08T01:00:00Z')
        never = dict(id='s:paper', board_status='paper', size=0.0, cat='paper P')
        L = BL.update([pacers, keep, never], '2026-12-06T20:50:00Z', p)
        self.assertEqual(set(L), {'p:pacers', 's:keep'})
        later = [dict(pacers, board_status='paper', size=0.0, board_why='paper or watch only: not a bet', won=1), keep, never]
        L = BL.update(later, '2026-12-07T04:43:46Z', p)
        self.assertEqual(L['p:pacers']['first_bet'], '2026-12-06T20:50:00Z')        # the first sighting is never overwritten
        R = BL.relabels(later, '2026-12-07T04:43:46Z', L)
        self.assertEqual([r['id'] for r in R], ['p:pacers'])
        self.assertEqual((R[0]['size_was'], R[0]['size_now'], R[0]['now'], R[0]['shown_as_bet_min'], R[0]['after_start']), (0.25, 0.0, 'paper', 474, False))
        self.assertEqual(BL.relabels(later, '2026-12-07T04:43:46Z', L, min_minutes=3000), [])
        self.assertEqual(len(open(p).read().splitlines()), 2)                       # append-only, one line per latched row

    def test_no_relabel_no_report(self):
        rows = [dict(id='a', board_status='bet', size=0.25)]
        L = BL.update(rows, '2026-12-07T00:00:00Z', os.path.join(tempfile.mkdtemp(), 'l.jsonl'))
        self.assertEqual(BL.relabels(rows, '2026-12-07T01:00:00Z', L), [])


if __name__ == '__main__':
    unittest.main()
