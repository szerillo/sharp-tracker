"""12/26: board.yml commits a build only when something besides 'built' changed, or the 10-minute heartbeat is due."""
import json, os, re, subprocess, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'board'))
import worth_commit as W
F = ['bet_log.json', 'against_panel.json', 'lapsed_fills.json']


class T(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.a, self.b = (os.path.join(self.t.name, x) for x in ('mine', 'main'))
        for d, built in ((self.a, '2026-12-26T09:05:00Z'), (self.b, '2026-12-26T09:00:00Z')):
            os.makedirs(d)
            self.put(d, F[0], dict(built=built, rows=[dict(id='x', price=0.51, board_status='bet')]))
            self.put(d, F[1], dict(built=built, rows=[])); self.put(d, F[2], dict(k=1))
    def tearDown(self): self.t.cleanup()
    def put(self, d, n, o):
        with open(os.path.join(d, n), 'w') as f: json.dump(o, f)
    def v(self, hb=10): return W.decide(self.a, self.b, F, hb)[0]
    def test_only_time_changed(self): self.assertEqual(self.v(), 'skip')
    def test_price_change(self):
        self.put(self.a, F[0], dict(built='2026-12-26T09:05:00Z', rows=[dict(id='x', price=0.52, board_status='bet')])); self.assertEqual(self.v(), 'commit')
    def test_status_change(self):
        self.put(self.a, F[0], dict(built='2026-12-26T09:05:00Z', rows=[dict(id='x', price=0.51, board_status='held')])); self.assertEqual(self.v(), 'commit')
    def test_other_files(self):
        self.put(self.a, F[2], dict(k=2)); self.assertEqual(self.v(), 'commit')
    def test_heartbeat(self):
        self.put(self.a, F[0], dict(built='2026-12-26T09:10:00Z', rows=[dict(id='x', price=0.51, board_status='bet')])); self.assertEqual(self.v(), 'commit')
    def test_off_switch(self): self.assertEqual(self.v(0), 'commit')
    def test_missing_or_broken_commits(self):
        os.remove(os.path.join(self.b, F[1])); self.assertEqual(self.v(), 'commit')
        self.setUp(); open(os.path.join(self.b, F[0]), 'w').write('{'); self.assertEqual(self.v(), 'commit')
        self.put(self.b, F[0], dict(rows=[dict(id='x', price=0.51, board_status='bet')])); self.assertEqual(self.v(), 'commit')
    def test_commit_step_end_to_end(self):
        """Runs the real commit step from board.yml against a local bare repo: skip, then change, then the off switch."""
        y = open(os.path.join(ROOT, '.github', 'workflows', 'board.yml')).read()
        step = re.search(r"- name: commit \(only if main's bet log is older than this build\)\n        run: \|\n(.*?)\n      - name:", y, re.S).group(1)
        step = re.sub(r'(?m)^ {10}', '', step).replace('/tmp/out', os.path.join(self.t.name, 'out'))
        g = lambda d, *a: subprocess.run(['git', '-C', d, '-c', 'user.name=t', '-c', 'user.email=t@t', *a], check=True, capture_output=True, text=True).stdout
        bare, wd = os.path.join(self.t.name, 'o.git'), os.path.join(self.t.name, 'w')
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', bare], check=True); subprocess.run(['git', 'init', '-q', '-b', 'main', wd], check=True)
        os.makedirs(os.path.join(wd, 'data/state')); os.makedirs(os.path.join(wd, 'tools/board'))
        open(os.path.join(wd, 'tools/board/worth_commit.py'), 'w').write(open(os.path.join(ROOT, 'tools/board/worth_commit.py')).read())
        def files(built, price):
            for n, o in ((F[0], dict(built=built, rows=[dict(id='x', price=price)])), (F[1], dict(built=built, rows=[])), (F[2], dict(k=1))): self.put(os.path.join(wd, 'data/state'), n, o)
        files('2026-12-26T09:00:00Z', 0.5); g(wd, 'add', '.'); g(wd, 'commit', '-qm', 'base'); g(wd, 'remote', 'add', 'origin', bare); g(wd, 'push', '-q', 'origin', 'main')
        n = lambda: int(g(bare, 'rev-list', '--count', 'main'))
        def run(**env):
            p = subprocess.run(['bash', '-e', '-c', step], cwd=wd, capture_output=True, text=True, env={**os.environ, **env}); self.assertEqual(p.returncode, 0, p.stderr); return p.stdout
        files('2026-12-26T09:03:00Z', 0.5); self.assertIn('nothing changed', run()); self.assertEqual(n(), 1)
        files('2026-12-26T09:04:00Z', 0.6); self.assertIn('pushed board', run()); self.assertEqual(n(), 2)
        files('2026-12-26T09:05:00Z', 0.6); run(BOARD_HEARTBEAT_MIN='0'); self.assertEqual(n(), 3)
        files('2026-12-26T09:16:00Z', 0.6); run(); self.assertEqual(n(), 4)


if __name__ == '__main__': unittest.main()
