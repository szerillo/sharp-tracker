"""Flashscore tennis results (12/10): listing merge/targets, match-page parse, winner lookup. Fixtures are real page reads
(tests/fixtures/flashscore_list_1210.json = the /tennis/ listing 12/10 ~06:30Z). Run: python3 -m unittest tests.test_flashscore_tennis_1210"""
import os, sys, json, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, os.path.join(ROOT, 'loggers'))
import flashscore_tennis as F

PARTS = lambda h, a, cur=('2', '1'): ([['smh__part smh__score smh__home smh__part--current', cur[0]]] + [[f'smh__part  smh__home smh__part--{i + 1}', str(x)] for i, x in enumerate(h)] +
                                       [[f'smh__part  smh__home smh__part--{i + 1}-ex', ''] for i in range(len(h))],
                                       [['smh__part smh__score smh__away smh__part--current', cur[1]]] + [[f'smh__part  smh__away smh__part--{i + 1}', str(x)] for i, x in enumerate(a)])
CRUMB = 'TennisCHALLENGER MEN - SINGLESNonthaburi 3, hard - 1/8-finals'          # real breadcrumb text (12/10)
TITLE = 'DEM 2-1 PUR | Yaroslav Demin v Max Purcell 10/12/2026 | Tennis - Flashscore | Match'


def page(status, h, a, **k):
    ph, pa = PARTS(h, a); d = dict(mid='bimXKzyi', url='https://www.flashscore.com/match/tennis/x/?mid=bimXKzyi', title=TITLE, status=[status, status],
                                  home=ph, away=pa, crumbs=[CRUMB]); d.update(k); return d


class Parse(unittest.TestCase):
    def test_finished_three_sets(self):
        r = F.parse_detail(page('Finished', [3, 6, 6], [6, 2, 1]))
        self.assertEqual((r['winner'], r['sets'], r['first_set_winner'], r['first_set_complete']), ('p1', [[3, 6], [6, 2], [6, 1]], 'p2', True))
        self.assertEqual((r['p1'], r['p2'], r['start'], r['level'], r['category']), ('Yaroslav Demin', 'Max Purcell', '2026-12-10', 'Challenger', 'CHALLENGER MEN - SINGLES'))
        self.assertEqual((r['tournament'], r['round']), ('Nonthaburi 3', '1/8-finals'))

    def test_live_or_unloaded_is_not_a_result(self):
        self.assertIsNone(F.parse_detail(page('Set 3', [3, 6, 2], [6, 2, 1])))
        self.assertIsNone(F.parse_detail(dict(mid='x', error='timeout')))

    def test_retired_and_walkover(self):
        r = F.parse_detail(page('Finished (retired)', [6, 2], [4, 1]))
        self.assertEqual((r['winner'], r['retired']), ('p1', True))
        r = F.parse_detail(page('Walkover', [], []))
        self.assertEqual((r['winner'], r['walkover']), ('void', True))

    def test_tiebreak_first_set_counts_complete(self):
        r = F.parse_detail(page('Finished', [7, 6], [6, 4]))
        self.assertTrue(r['first_set_complete']); self.assertEqual(r['first_set_winner'], 'p1')

    def test_tiebreak_superscript_is_not_games(self):
        r = F.parse_detail(page('Finished', [6, 77], [4, 63]))                 # real read 12/10: Purcell-Trotter 6-4 7-6(3)
        self.assertEqual((r['sets'], r['winner']), ([[6, 4], [7, 6]], 'p1'))

    def test_levels(self):
        self.assertEqual(F.level_of('ATP - SINGLES', 'Next Gen Final - Reggio Calabria'), 'Exhibition')
        self.assertEqual(F.level_of('ATP - SINGLES', 'Brisbane'), 'ATP main')
        self.assertEqual(F.level_of('ITF MEN - SINGLES', 'M15 Antalya'), 'ITF')
        self.assertEqual(F.level_of('WTA - SINGLES', 'Adelaide - Qualification'), 'Qualifying')


class Merge(unittest.TestCase):
    def test_real_listing_and_targets(self):
        L = json.load(open(os.path.join(ROOT, 'tests', 'fixtures', 'flashscore_list_1210.json'))); M = {}
        t0 = dt.datetime.fromisoformat(L['at'].replace('Z', '+00:00'))
        self.assertEqual(F.merge(L, M, t0), [])                                  # nothing is 2.5 h old yet
        self.assertGreater(len(M), 150); self.assertFalse(any('doubles' in (m.get('category') or '').lower() for m in M.values()))
        cats = {m['category'] for m in M.values()}; self.assertIn('ITF MEN - SINGLES', cats); self.assertIn('CHALLENGER MEN - SINGLES', cats)
        T = F.merge(L, M, t0 + dt.timedelta(hours=30))
        self.assertTrue(0 < len(T) <= F.MAX_TARGETS)                             # polite cap
        for m in M.values(): m['tries'] = F.MAX_TRIES
        self.assertEqual(F.merge(L, M, t0 + dt.timedelta(hours=30)), [])        # retry budget


class Lookup(unittest.TestCase):
    def test_winner_side_by_surname_either_order(self):
        R = {'x': dict(mid='x', p1='Yaroslav Demin', p2='Max Purcell', winner='p2', start='2026-12-10')}
        self.assertEqual(F.winner_side('Max Purcell', 'Yaroslav Demin', '2026-12-10T02:00:00Z', R), 'home')
        self.assertEqual(F.winner_side('Yaroslav Demin', 'Max Purcell', '2026-12-11T02:00:00Z', R), 'away')
        self.assertIsNone(F.winner_side('Yaroslav Demin', 'Max Purcell', '2026-12-20T02:00:00Z', R))

    def test_first_set_side_and_grader_order(self):
        R = {'x': dict(mid='x', p1='Yaroslav Demin', p2='Max Purcell', winner='p1', start='2026-12-10', first_set_complete=True, first_set_winner='p2')}
        self.assertEqual(F.first_set_side('Max Purcell', 'Yaroslav Demin', '2026-12-10T02:00:00Z', R), 'home')
        src = open(os.path.join(ROOT, 'sharp', 'tennis_watch.py')).read()
        k, f = src.index("w = KR.winner_side(hn, an, p['start'], KRES)"), src.index('w = FSR.winner_side(hn, an, p[\'start\'], FSRES)')
        self.assertLess(k, f)                                                   # Kalshi first, Flashscore only when Kalshi has nothing
        self.assertIn("fs_ = FSR.first_set_side(hn, an, p['start'], FSRES)", src)


if __name__ == '__main__':
    unittest.main()
