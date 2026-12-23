"""12/23 (Sean, [bets tab soccer grade]): a fill with no side takes its tracker row's result (19 sharp A soccer fills sat ungraded)."""
import unittest

from sharp.bet_log import fill_inherit

ROW = dict(id='p:0xabc', market='ml', side='home', line=None, won=0, cat='sharp A')


class FillInherit(unittest.TestCase):
    def test_null_side_fill_inherits_row_result(self):
        f = dict(id='f:1', market='ml', side=None, line=None, price=0.47)
        f2, won = fill_inherit(f, ROW)
        self.assertEqual(won, 0)
        self.assertEqual((f2['side'], f2['side_from']), ('home', 'tracker row'))
        self.assertIsNone(f['side'])            # the input fill is not mutated

    def test_null_side_spread_needs_same_line(self):
        row = dict(ROW, market='spread', line=-1.5, won=1)
        self.assertEqual(fill_inherit(dict(market='spread', side=None, line=-1.5), row)[1], 1)
        self.assertIsNone(fill_inherit(dict(market='spread', side=None, line=-2.5), row)[1])

    def test_soccer_not_to_win_side(self):
        row = dict(ROW, side='not_home', won=1)
        self.assertEqual(fill_inherit(dict(market='ml', side=None, line=None), row)[1], 1)

    def test_explicit_wrong_side_still_not_inherited(self):
        self.assertIsNone(fill_inherit(dict(market='ml', side='away', line=None), ROW)[1])

    def test_explicit_same_side_inherits(self):
        self.assertEqual(fill_inherit(dict(market='ml', side='home', line=None), ROW)[1], 0)

    def test_no_row(self):
        self.assertEqual(fill_inherit(dict(market='ml', side=None), {}), (dict(market='ml', side=None), None))


if __name__ == '__main__':
    unittest.main()
