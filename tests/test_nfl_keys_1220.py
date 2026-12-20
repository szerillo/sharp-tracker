"""12/20 [key numbers] (Sean GO): sharp/nfl_keys.py (copy of the workspace tools/betting/nfl_keys.py) + systems.key_pick, the board's
'Better number' line for NFL spread / total / 1H fills. Run: python3 -m unittest tests.test_nfl_keys_1220"""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import nfl_keys as K, norm as N


def lad(*rows):
    return [dict(line=L, cost=round(K.prob(a), 4), venue=v, price=a) for L, a, v in rows]


class KeyPick(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from sharp import systems as S
        cls.S = S

    def test_bal_pit_1h_under(self):
        f = dict(market='1h_total', side='under', line=19.5, price=115)
        kb = self.S.key_pick(f, lad((19.5, 115, 'Polymarket'), (20.5, -117, 'Novig')), 'nfl', 39.5)
        self.assertEqual(kb['line'], 20.5); self.assertTrue(kb['moved']); self.assertEqual(kb['worth_cents'], 40)

    def test_ne_kc_keeps_20_5(self):
        f = dict(market='1h_total', side='under', line=20.5, price=-110)
        kb = self.S.key_pick(f, lad((20.5, -110, 'Novig'), (19.5, 105, 'Kalshi'), (21.5, -130, 'Novig')), 'nfl')
        self.assertEqual(kb['line'], 20.5); self.assertFalse(kb['moved'])

    def test_wrong_side_only(self):
        f = dict(market='1h_total', side='under', line=19.5, price=-110)
        kb = self.S.key_pick(f, lad((19.5, -110, 'Novig')), 'nfl', 40)
        self.assertIsNone(kb['line']); self.assertIn('wrong side of 20', kb['note'])

    def test_dal_lar_fine(self):
        f = dict(market='1h_total', side='under', line=26.5, price=-110)
        kb = self.S.key_pick(f, lad((26.5, -110, 'Novig'), (25.5, -105, 'Novig')), 'nfl', 51.5)
        self.assertEqual(kb['line'], 26.5)

    def test_side_three(self):
        f = dict(market='spread', side='home', line=-3.0, price=-110)
        kb = self.S.key_pick(f, lad((-3.0, -110, 'Novig'), (-2.5, -128, 'FanDuel')), 'nfl')
        self.assertEqual(kb['line'], -2.5)
        kb = self.S.key_pick(f, lad((-3.0, -110, 'Novig'), (-2.5, -140, 'FanDuel')), 'nfl')
        self.assertEqual(kb['line'], -3.0)

    def test_other_sports_and_ml(self):
        f = dict(market='spread', side='home', line=-3.0, price=-110)
        self.assertIsNone(self.S.key_pick(f, lad((-3.0, -110, 'Novig')), 'nba'))
        self.assertIsNone(self.S.key_pick(dict(market='ml', side='home', line=None), [], 'nfl'))
        self.assertIsNone(self.S.key_pick(f, [], 'nfl'))

    def test_far_lines_ignored(self):
        f = dict(market='spread', side='home', line=-3.5, price=-110)
        kb = self.S.key_pick(f, lad((-3.5, -110, 'Novig'), (-1.5, -115, 'FanDuel')), 'nfl')   # 2 points away: not shopped
        self.assertEqual(kb['line'], -3.5)


class MainTotal(unittest.TestCase):
    def test_main_total(self):
        from sharp import systems as S
        class EQ:
            idx = {('Novig', 'total', 44.5, 'over', None): 1, ('Novig', 'total', 49.5, 'over', None): 1,
                   ('DK', 'total', 49.5, 'over', None): 1, ('DK', 'total', 49.5, 'under', None): 1}
            P = {44.5: 0.72, 49.5: 0.51}
            def latest(self, v, m, l, s, ts, age, p=None): return [None] * 5 + [self.P[l]]
        self.assertEqual(S.main_total(EQ(), '2026-12-20T00:00:00Z'), 49.5)
        class E0: idx = {}
        self.assertIsNone(S.main_total(E0(), '2026-12-20T00:00:00Z'))

    def test_high_game_not_wrong_side(self):
        from sharp import systems as S
        f = dict(market='1h_total', side='under', line=19.5, price=-110)
        self.assertEqual(S.key_pick(f, lad((19.5, -110, 'Novig')), 'nfl', 50.5)['line'], 19.5)   # 50-total game: 20 rule off


class Copy(unittest.TestCase):
    def test_workspace_copy_equal(self):
        p = os.path.expanduser('~/.openclaw/workspace/tools/betting/nfl_keys.py')
        if not os.path.exists(p): self.skipTest('workspace copy not on this machine (CI)')
        with open(p) as a, open(os.path.join(ROOT, 'sharp', 'nfl_keys.py')) as b: self.assertEqual(a.read(), b.read())


if __name__ == '__main__':
    unittest.main()
