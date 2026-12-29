"""12/18 (Sean, tracker info audit, research/process/TRACKER_INFO_AUDIT_2026-12-18.md):
1. A Polymarket sharp TOTAL flag that our schedule could not match to a game still gets its side (over / under) from its own answer, so
   the board's Over / Under filters stop skipping it (177 of 285 sharp total rows had no side; NSH @ NYR Under 6.5 looked like the 2nd
   grade A NHL under when it is the 9th).
2. A rule card's record (systems tag_record) no longer counts VOID fills (trigger stopped holding, duplicate, systems conflict) as open bets
   (nba_under_good_home_over_small showed 23 fires for 4 real bets).
3. The page's side fallback (blSideOf) reads the bet text when the side field is empty, totals only.
Run: python3 -m unittest tests.test_tracker_info_1218"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import bet_log as BL


class TotalSide(unittest.TestCase):
    def test_total_side_from_answer(self):
        self.assertEqual(BL.total_side(dict(mtype='total', side='Under', bet='Under 6.5')), 'under')
        self.assertEqual(BL.total_side(dict(mtype='total', side='Over', bet='Over 221.5')), 'over')

    def test_total_side_from_bet_text_when_answer_odd(self):
        self.assertEqual(BL.total_side(dict(mtype='total', side='', bet='Under 149.5')), 'under')
        self.assertIsNone(BL.total_side(dict(mtype='total', side='Yes', bet='Will it go over?')))

    def test_not_totals(self):
        self.assertIsNone(BL.total_side(dict(mtype='ml', side='Magic', bet='Magic ML')))
        self.assertIsNone(BL.total_side(dict(mtype='spread', side='Bengals', bet='Bengals -3.5')))

    def test_built_log_has_side_on_every_sharp_total(self):
        p = os.path.join(ROOT, 'data', 'state', 'sharp_paper.jsonl')
        if not os.path.exists(p): self.skipTest('no sharp_paper ledger checked out')
        n = miss = 0
        for l in open(p):
            try: x = json.loads(l)
            except Exception: continue
            if x.get('mtype') != 'total': continue
            n += 1; miss += BL.total_side(x) is None
        self.assertGreater(n, 0); self.assertEqual(miss, 0)


class VoidFillsOutOfCard(unittest.TestCase):
    def test_void_not_counted(self):
        try:
            from sharp import systems as SYS
        except Exception as e:
            self.skipTest(f'sharp.systems not importable here: {e}')
        L = [dict(rule_tag='paper:xrule', fill_id='a', result='W', pnl_units=0.25), dict(rule_tag='paper:xrule', fill_id='b', result='void', pnl_units=0.0),
             dict(rule_tag='paper:xrule', fill_id='c', result=None), dict(rule_tag='paper:xrule', fill_id='d', result='void')]
        old = SYS.FI.load
        try:
            SYS.FI.load = lambda: L
            rec = SYS.tag_record([], lapsed=set())
        finally:
            SYS.FI.load = old
        self.assertEqual((rec['xrule']['n'], rec['xrule']['graded'], rec['xrule']['w']), (2, 1, 1))


class PageSideFallback(unittest.TestCase):
    def test_blSideOf(self):
        node = shutil.which('node')
        if not node: self.skipTest('node not installed')
        src = open(os.path.join(ROOT, 'index.html')).read()
        m = re.search(r'^const blSideOf = .*$', src, re.M)
        self.assertIsNotNone(m)
        js = m.group(0) + """
const t = [[{market: 'total', side: null, bet: 'Under 6.5'}, 'under'], [{market: 'total', side: null, bet: 'Over 5.5'}, 'over'],
  [{market: 'total', side: 'over', bet: 'Under 1'}, 'over'], [{market: 'ml', side: null, bet: 'Over the moon ML'}, null], [{market: '1h_total', bet: 'under 110'}, 'under']];
for (const [b, want] of t) if (blSideOf(b) !== want) { console.log('FAIL', JSON.stringify(b), blSideOf(b)); process.exit(1); }
console.log('ok');"""
        r = subprocess.run([node, '-e', js], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_page_script_parses(self):
        node = shutil.which('node')
        if not node: self.skipTest('node not installed')
        src = open(os.path.join(ROOT, 'index.html')).read()
        blocks = [b for b in re.findall(r'<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>', src) if b.strip()]
        self.assertTrue(blocks)
        for b in blocks:
            r = subprocess.run([node, '--check', '-'], input=b, capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr[:2000])


if __name__ == '__main__':
    unittest.main()
