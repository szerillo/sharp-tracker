"""12/8 review-round fixes (props lane fix, merged to main 12/8).
  1. props job: every repo module props_live / props_loop can import is inside props.yml's sparse checkout (the 12/5-12/8 outage:
     ModuleNotFoundError: loggers), and a run where every props_live pass failed exits 1
  2. stale-state alert: an unsent phone alert is recorded and printed, never silent
  (the bet-latch tests stay on research-fable-1208 with sharp/bet_latch.py, which is not merged)
Run: python3 -m unittest tests.test_fable_fixes_1208"""
import ast, io, json, os, re, sys, tempfile, unittest
from contextlib import redirect_stdout
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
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


if __name__ == '__main__':
    unittest.main()
