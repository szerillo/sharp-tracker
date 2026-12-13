"""12/13: a system row whose ctx.kalshi_move is against is 'held' on the board (matches block_check SCRATCH)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sharp import bet_log as BL

class T(unittest.TestCase):
    def row(self, ctx, tags):
        return dict(id='s:test1', cat='system B', src='system', size=0.25, start='2026-12-13T18:00:00Z', tags=tags, ctx=ctx, rule='vrest8_1h')
    def test_ctx_against_holds(self):
        b = [self.row({'kalshi_move': 'against'}, ['Kalshi move with'])]
        BL.board_status(b); self.assertEqual(b[0]['board_status'], 'held')
    def test_ctx_with_bets(self):
        b = [self.row({'kalshi_move': 'with'}, [])]
        BL.board_status(b); self.assertEqual(b[0]['board_status'], 'bet')

if __name__ == '__main__': unittest.main()
