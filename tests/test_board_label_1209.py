"""12/9 board-label-1209: a bet we placed and still hold never shows as 'pass' (or loses its size) in bet_log.json.
Fixture: a live sharp flag, filled (data/state/placed.jsonl 'match'), whose ask later moves 5c+ over the sharps' price. Fails on main
(the row turns 'pass'), passes with the fix. Run: python3 -m unittest tests.test_board_label_1209"""
import os, sys, json, copy, tempfile, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_log as BL

COND = '0xabc'
ROW = dict(id='p:' + COND, src='sharp', cat='sharp A', rule='a top-50 account', sport='soccer', event_id='1', game='FEY @ VFK', market='ml', side='home',
           start='2026-12-08T17:45:00Z', flagged='2026-12-07T10:00:00Z', price=0.40, won=None, size=0.25, units=None, tags=[])


class HeldBets(unittest.TestCase):
    def run_board(self, rows, now, fills=(), prev=(), ask=0.45, paid=0.38):
        d = tempfile.mkdtemp()
        json.dump(dict(rows=[dict(cond=COND, status='live', ask=ask, paid=paid)]), open(os.path.join(d, 'sharp_accounts.json'), 'w'))
        with open(os.path.join(d, 'placed.jsonl'), 'w') as f:
            for x in fills: f.write(json.dumps(x) + '\n')
        json.dump(dict(rows=list(prev)), open(os.path.join(d, 'bet_log.json'), 'w'))
        old = (BL.SD, BL.OUT, BL.NOW)
        try:
            BL.SD, BL.OUT, BL.NOW = d, os.path.join(d, 'bet_log.json'), now
            rows = copy.deepcopy(list(rows)); BL.board_status(rows); return rows
        finally:
            BL.SD, BL.OUT, BL.NOW = old

    FILL = dict(id='f:20261208:01', placed='2026-12-07', match='p:' + COND, venue='Kalshi', price=0.41, size=0.25, market='ml', side='home')
    PRE = dt.datetime(2026, 12, 8, 12, 0, tzinfo=dt.timezone.utc)

    def test_filled_row_stays_bet_when_the_ask_moves_5c(self):
        r = self.run_board([ROW], self.PRE, fills=[self.FILL])[0]
        self.assertEqual(r['board_status'], 'bet'); self.assertEqual(r['size'], 0.25)
        self.assertIn('would pass today', r['board_why'])

    def test_unfilled_row_still_passes(self):
        r = self.run_board([ROW], self.PRE)[0]
        self.assertEqual(r['board_status'], 'pass')

    def test_started_row_frozen_as_pass_shows_bet_when_we_hold_it(self):
        after = dt.datetime(2026, 12, 8, 19, 0, tzinfo=dt.timezone.utc)
        prev = [dict(id=ROW['id'], board_status='pass', board_why="bought out: ask 45c vs the sharps' 38c")]
        r = self.run_board([ROW], after, fills=[self.FILL], prev=prev)[0]
        self.assertEqual((r['board_status'], r['size']), ('bet', 0.25))
        r2 = self.run_board([ROW], after, prev=prev)[0]
        self.assertEqual(r2['board_status'], 'pass')                 # no fill: the frozen call stands

    def test_paper_watch_excluded_and_unsized_rows_untouched(self):
        fill = dict(self.FILL)
        for extra, want in ((dict(cat='paper P'), 'paper'), (dict(size=0.0), 'paper'), (dict(excluded='bad price'), 'dropped')):
            r = self.run_board([dict(ROW, **extra)], self.PRE, fills=[fill])[0]
            self.assertEqual(r['board_status'], want, extra)


if __name__ == '__main__':
    unittest.main()
