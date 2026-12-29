"""12/10 (Sean): Grade C back as a PAPER lane (logged, not drawn), no silent exit, 7-day no-row alert. Run: python3 -m unittest tests.test_grade_c_paper_1210"""
import os, sys, json, tempfile, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import sharp_c_log as SC


class GradeC(unittest.TestCase):
    def test_page_computes_paper_c_without_touching_grades(self):
        h = open(os.path.join(ROOT, 'index.html')).read()
        self.assertIn('window._gradeC = wrows.filter(r => !r.mixed && !r.flagged', h)
        self.assertIn("size: ''", h)                                               # paper: never sized
        self.assertIn("r.grade = !r.strong ? '' : (r.flagged ?", h)               # the A/B grading line is unchanged

    def test_board_check_reads_it(self):
        self.assertIn('window._gradeC', open(os.path.join(ROOT, 'sharp', 'board_check.js')).read())

    def test_no_silent_exit_and_stale_alert(self):
        y = open(os.path.join(ROOT, '.github', 'workflows', 'pages.yml')).read()
        self.assertNotIn('sharp_c_paper.jsonl || exit 0', y); self.assertIn('--stale-check data/state/sharp_c_paper.jsonl 7', y)

    def test_logger_writes_paper_rows_and_stale_check(self):
        d = tempfile.mkdtemp(); src = os.path.join(d, 'bc.json'); dst = os.path.join(d, 'c.jsonl')
        t = int((dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5)).timestamp() * 1000)
        json.dump(dict(sharp_c=[dict(ev='401', mk='total', side='under', t=t, f=0, bet='Under 221.5', price='-110', size='', lbl='Under 221.5 · paper grade C')]), open(src, 'w'))
        self.assertEqual(SC.main(src, dst), 1)
        r = json.loads(open(dst).read().splitlines()[0]); self.assertEqual((r['key'], r['line'], r['size']), ('401|total|under', 221.5, ''))
        self.assertEqual(SC.stale(dst, 7), 0)
        old = dict(r, logged='2026-11-01T00:00:00Z'); open(dst, 'w').write(json.dumps(old) + '\n')
        self.assertEqual(SC.stale(dst, 7), 1); self.assertEqual(SC.stale(os.path.join(d, 'none.jsonl'), 7), 1)


if __name__ == '__main__':
    unittest.main()
