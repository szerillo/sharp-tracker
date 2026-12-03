"""12/2 evening (Sean via Kirk): weekly-review items, judged on the full sample plus backtest (docs/WEEKLY_REVIEW_DECISIONS_2026-12-02.md).
One test per item. Run: python3 -m unittest tests.test_weekly_review_1202"""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_log as B, systems as S
LATER = '2026-12-10T00:00:00Z'
HTML = open(os.path.join(ROOT, 'index.html')).read()
CHK = open(os.path.join(ROOT, 'docs', 'checkpoint_rules_2026-11-02.md')).read()


class WeeklyReview1202(unittest.TestCase):
    def setUp(self):
        self._o, self._s = B.OUT, B.SD; B.OUT = '/nonexistent/bet_log.json'; B.SD = '/nonexistent'

    def tearDown(self):
        B.OUT, B.SD = self._o, self._s

    def status(self, **r):
        r = dict(dict(id='t', start=LATER, tags=[]), **r); B.board_status([r]); return r['board_status']
    def test_checkpoint_amendment_no_kill(self):
        self.assertIn('## Amended 2026-12-02 (Sean, via Kirk): no KILL; full sample plus backtest decides', CHK)
        self.assertIn('KEEP, DEMOTE TO PAPER or PROMOTE', CHK)

    def test_A_stale_book_paper_only(self):
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn("src='paper', cat='paper P', rule='stale_book_sb4' if p.get('kind') == 'sb4' else 'stale_book'", src)
        self.assertEqual(self.status(src='paper', cat='paper P', rule='stale_book', sport='cbb', size=0.25), 'paper')
        self.assertIn("'Paper: stale-book lean, no units until it has a forward record'", HTML)


    def test_B_nba_sharp_watch_paper(self):
        self.assertEqual(B.size_units('sharp watch', sport='nba', flagged=LATER, start=LATER), 0.0)
        self.assertEqual(self.status(src='sharp', cat='sharp watch', sport='nba', size=0.0), 'paper')


    def test_C_nba_big_money_watch_paper(self):
        self.assertEqual(B.size_units('watch', rule='big money', sport='nba', flagged=LATER, start=LATER), 0.0)
        self.assertEqual(self.status(src='watch', cat='watch', rule='big money', sport='nba', size=0.0), 'paper')


    def test_D_sharp_a_nhl_paper(self):
        self.assertEqual(B.size_units('sharp A', sport='nhl', flagged=LATER, start=LATER), 0.0)
        self.assertEqual(self.status(src='sharp', cat='sharp A', sport='nhl', rule="a top-200 account also in this sport's top 50", size=0.0), 'paper')
        self.assertNotIn("g.sport === 'nhl'", HTML.split('const SOCCER_SHARP_LIVE_FROM')[1].split('unitText(')[0] if 'const SOCCER_SHARP_LIVE_FROM' in HTML else '')


    def test_E_sharp_a_nfl_paper(self):
        self.assertEqual(B.size_units('sharp A', sport='nfl', flagged=LATER, start=LATER), 0.0)
        self.assertEqual(self.status(src='sharp', cat='sharp A', sport='nfl', rule="a top-200 account also in this sport's top 50", size=0.0), 'paper')


    def test_F_cfb_road_dog_low_total_unchanged(self):
        self.assertIn('cfb_road_dog_low_total', S.RULES)
        self.assertEqual(S.EVIDENCE['cfb_road_dog_low_total'].get('tier'), 'B')
        self.assertEqual(self.status(src='system', cat='system B', rule='cfb_road_dog_low_total', sport='cfb', size=0.25), 'bet')


if __name__ == '__main__':
    unittest.main()
