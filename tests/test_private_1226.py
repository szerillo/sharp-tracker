"""12/26: no bet of Sean's and no expert's pick may reach a public file. Made-up values only: the real ones are checked on his Mac."""
import json, os, re, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from sharp import bet_log as BL, private_guard as PV, record_outcomes as RO
FILL = dict(id='f:20991231:zzfill', order='zz-order-0001', match='s:1', pick='s:1', venue='Novig', price=0.4321, size=0.77, contracts=321, start='2099-01-01T00:00:00Z', market='ml', side='home', bet='x', placed='2098-12-31')


class Guard(unittest.TestCase):
    def test_every_private_field_stops_the_build(self):
        PV.check_board(dict(rows=[dict(id='s:1', board_status='bet', board_why='', size=0.25, price=0.5)]))
        for bad in (dict(placed=dict(rows=[]), rows=[]), *(dict(rows=[{'id': 's:1', k: 1}]) for k in PV.ROW_KEYS), dict(rows=[dict(board_why='x; we hold this (N @ 1)')])):
            with self.assertRaises(PV.Leak) as e: PV.check_board(bad)
            self.assertNotIn('N @ 1', str(e.exception))

    def test_command_finds_files_and_fields_and_says_no_value(self):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data/state')); run = lambda: subprocess.run([sys.executable, os.path.join(ROOT, 'sharp/private_guard.py'), d], capture_output=True, text=True)
        self.assertEqual(run().returncode, 0)
        json.dump(dict(rows=[dict(id='s:1', holding=FILL)]), open(os.path.join(d, 'data/state/bet_log.json'), 'w')); open(os.path.join(d, 'data/state/placed.jsonl'), 'w').write(json.dumps(FILL))
        p = run(); self.assertEqual(p.returncode, 1); self.assertIn('placed.jsonl', p.stdout); self.assertIn("'holding'", p.stdout)
        for v in ('zz-order-0001', 'zzfill', '0.4321', '321'): self.assertNotIn(v, p.stdout + p.stderr)

    def test_a_real_fill_in_the_paper_ledger_is_found(self):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data/state')); f = os.path.join(d, 'data/state/fills.jsonl')
        open(f, 'w').write(json.dumps(dict(rule_tag='paper:x')) + '\n'); self.assertEqual(PV.problems(d), []); open(f, 'a').write(json.dumps(dict(rule_tag='real:novig')) + '\n'); self.assertEqual(len(PV.problems(d)), 1)

    def test_scrub(self):
        out = PV.scrub_board(dict(built='t', placed=dict(rows=[FILL]), rows=[dict(id='s:1', board_status='bet', holding=FILL, board_why='we hold this (Novig @ 0.4321, 0.77u); would pass today: x', size=0.77), dict(id='s:2', board_why='keep')]))
        s = json.dumps(out); self.assertEqual(out['rows'][1]['board_why'], 'keep')
        r = PV.scrub_board(dict(rows=[dict(id='s:3', board_status='bet', holding=FILL, excluded='lapsed: x', board_why='we hold this', size=0.77)]))['rows'][0]; self.assertEqual((r['board_status'], r['size'], r['board_why']), ('dropped', 0, 'lapsed: x'))
        for v in ('zz-order', 'zzfill', '0.4321', 'would pass today'): self.assertNotIn(v, s)
        self.assertEqual((out['rows'][0]['board_status'], out['rows'][0]['board_why']), ('pass', 'x'))
        g = lambda w: PV.scrub_board(dict(rows=[dict(id='s:1', board_status='bet', holding=FILL, board_why='we hold this (N @ 1, 1u)' + w)]))['rows'][0]
        self.assertEqual([(r['board_status'], r['board_why'], r.get('held')) for r in map(g, ('', '; shown, x', '; would held today: y (z)'))], [('bet', '', None), ('bet', 'shown, x', None), ('held', 'y (z)', True)])


class Build(unittest.TestCase):
    def test_a_fills_file_in_the_checkout_changes_nothing(self):
        d = tempfile.mkdtemp(); old = BL.SD, BL.OUT; open(os.path.join(d, 'placed.jsonl'), 'w').write(json.dumps(FILL) + '\n')
        json.dump(dict(rows=[dict(id='s:2', board_status='bet', board_why='we hold this (Novig @ 0.4321, 0.77u)')]), open(os.path.join(d, 'bet_log.json'), 'w'))
        R = [dict(id='s:1', src='system', cat='system A', size=0.25, rule='x', start='2099-01-01T00:00:00Z', tags=[]), dict(id='s:2', src='system', cat='system A', size=0.25, rule='x', start='2020-01-01T00:00:00Z', tags=[])]
        try: BL.SD, BL.OUT = d, os.path.join(d, 'bet_log.json'); BL.board_status(R)
        finally: BL.SD, BL.OUT = old
        PV.check_board(dict(rows=R)); self.assertEqual([(r['board_status'], r['size']) for r in R], [('bet', 0.25), ('bet', 0.25)]); self.assertFalse(R[1]['board_why'])

    def test_the_real_build_ends_in_the_guard(self):
        s = open(os.path.join(ROOT, 'sharp/bet_log.py')).read(); w = "json.dump(out, open(OUT, 'w')"
        self.assertEqual(s.count(w), 1); self.assertIn('PV.check_board(out)', s[s.index(w) - 200:s.index(w)])

    def test_no_code_reads_or_names_a_private_file(self):
        bad = []
        for top in ('sharp', 'loggers', 'tools', 'portal', '.github', 'index.html', 'record_card.html'):
            p = os.path.join(ROOT, top); L = [p] if os.path.isfile(p) else [os.path.join(a, f) for a, _, F in os.walk(p) for f in F]
            for f in L:
                if f.endswith(('.pyc', '.png', '.woff2')) or f.endswith('private_guard.py'): continue
                s = open(f, errors='ignore').read()
                bad += [f'{os.path.relpath(f, ROOT)}: {w}' for w in ('placed.jsonl', 'placer_outcomes', 'exchange_fills', 'portfolio/fills', 'KALSHI_PRIVATE_KEY', '$500 unit', 'our fills matched', 'data/experts', 'data/state/expert_agree') if w in s and not (f.endswith('props_precheck.py') and w == 'placed.jsonl')     # its do-not-write list
                        and not (f.endswith('index.html') and w == 'data/state/expert_agree')]     # never fetched on the public page (next test)
        self.assertEqual(bad, [])
        s = open(os.path.join(ROOT, 'index.html')).read(); self.assertIn("p === 'data/state/expert_agree.json' ? Promise.resolve(null)", s); self.assertIn('if (!window.TRACKER_PRIVATE) window._EX = [];', s)

    def test_the_page_guard_runs_before_the_upload(self):
        s = open(os.path.join(ROOT, '.github/workflows/pages.yml')).read(); self.assertLess(s.index('private_guard.py . _site'), s.index('upload-pages-artifact'))


if __name__ == '__main__': unittest.main()
