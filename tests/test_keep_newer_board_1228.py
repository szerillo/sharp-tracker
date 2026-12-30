'''12/28: an older board can't be laid over a newer one by another job's rebase. Real git, temp repository.'''
import json, os, subprocess, sys, tempfile, unittest
SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sharp', 'keep_newer_fires.py')
B, P, L, S, D = ('data/state/' + n for n in ('bet_log.json', 'against_panel.json', 'lapsed_fills.json', 'system_fires.json', 'system_fired.json'))


class Keep(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = self.t.name; self.addCleanup(self.t.cleanup); os.makedirs(self.d + '/data/state')
        self.g('init', '-q'); self.g('config', 'user.name', 'x'); self.g('config', 'user.email', 'x@x'); self.put('10:00', '10:00', 'start')

    def g(self, *a): return subprocess.run(['git', '-C', self.d, *a], capture_output=True, text=True, check=True).stdout.strip()

    def put(self, board, fires, msg):
        for p, v in ((B, dict(built=board, rows=[msg])), (P, dict(p=msg)), (L, dict(l=msg)), (S, dict(built=fires, g=msg)), (D, dict(f=msg))):
            with open(os.path.join(self.d, p), 'w') as f: json.dump(v, f)
        with open(os.path.join(self.d, 'own.txt'), 'w') as f: f.write(msg)
        self.g('add', '-A'); self.g('commit', '-q', '-m', msg)

    def run_(self, ref):
        r = subprocess.run([sys.executable, SCRIPT, ref], cwd=self.d, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
        return {p: json.load(open(os.path.join(self.d, p))) for p in (B, P, L, S, D)}

    def test_newer_board_on_main_wins(self):
        self.put('10:25', '10:00', 'board job'); self.g('branch', 'main_now'); self.put('10:05', '10:10', 'signals job')
        o = self.run_('main_now'); self.assertEqual((o[B]['rows'], o[P]['p'], o[L]['l']), (['board job'], 'board job', 'board job'))
        self.assertEqual((o[S]['g'], o[D]['f']), ('signals job', 'signals job')); self.assertEqual(open(os.path.join(self.d, 'own.txt')).read(), 'signals job')
        self.assertEqual((self.g('status', '--porcelain'), self.g('log', '--format=%s', '-1')), ('', 'signals job'))

    def test_own_newer_board_stays(self):
        self.put('10:05', '10:25', 'board job'); self.g('branch', 'main_now'); self.put('10:30', '10:10', 'signals job')
        o = self.run_('main_now'); self.assertEqual((o[B]['rows'], o[S]['g'], o[D]['f']), (['signals job'], 'board job', 'board job'))

    def test_nothing_newer_nothing_changes(self):
        self.g('branch', 'main_now'); self.put('10:30', '10:30', 'signals job'); h = self.g('rev-parse', 'HEAD'); self.run_('main_now'); self.assertEqual(self.g('rev-parse', 'HEAD'), h)


if __name__ == '__main__': unittest.main()
