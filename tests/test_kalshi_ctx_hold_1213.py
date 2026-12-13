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

    def test_held_lapsed_stays_bet(self):
        import tempfile, json
        f = tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False)
        f.write(json.dumps(dict(match='s:held1', venue='Novig', price=0.52, size=0.25, placed='2026-12-13', id='f:x')) + '\n'); f.close()
        old = BL.placed_positions
        BL.placed_positions = lambda path=None: old(f.name)
        try:
            b = [dict(id='s:held1', cat='system A', src='system', size=0, lapsed=True, excluded='lapsed: trigger', start='2099-01-01T18:00:00Z', tags=[], ctx={}, rule='wind1014', price=0.52)]
            BL.board_status(b)
            self.assertEqual(b[0]['board_status'], 'bet'); self.assertEqual(b[0]['size'], 0.25); self.assertIn('we hold this', b[0]['board_why'])
        finally:
            BL.placed_positions = old

if __name__ == '__main__': unittest.main()
