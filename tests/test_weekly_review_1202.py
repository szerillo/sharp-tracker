"""12/2 evening (Sean via Kirk): weekly-review items, judged on the full sample plus backtest (docs/WEEKLY_REVIEW_DECISIONS_2026-12-02.md).
One test per item. Run: python3 -m unittest tests.test_weekly_review_1202"""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_log as B, systems as S
LATER = '2026-12-10T00:00:00Z'
HTML = open(os.path.join(ROOT, 'index.html')).read()
CHK = open(os.path.join(ROOT, 'docs', 'checkpoint_rules_2026-11-02.md')).read()


class WeeklyReview1202(unittest.TestCase):
    def test_checkpoint_amendment_no_kill(self):
        self.assertIn('## Amended 2026-12-02 (Sean, via Kirk): no KILL; full sample plus backtest decides', CHK)
        self.assertIn('KEEP, DEMOTE TO PAPER or PROMOTE', CHK)
