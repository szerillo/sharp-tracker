"""12/17 (sprint F12): a missing / text DK or FD price in the live threes pilot lane (nba_threes_under_dog_b2b) must skip only that quote,
keep every other valid quote and bet in the game, log one warning line per bad quote, and never turn into a bettable number."""
import contextlib, io, math, os, sys, unittest
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import props_paper_1217 as P
from test_props_paper_1217 import NOW, ev, ctx

LANE = 'nba_threes_under_dog_b2b'
PIN = {('over', 1.5): 1.80, ('under', 1.5): 2.05}       # Pinnacle fair under ~0.468


def game(dk, fd):
    """{player: (dk_under, fd_under)} -> one event, every player on the 1.5 line, Pinnacle two-way for all."""
    m = {}
    for pl in dk:
        m[('player_threes', pl)] = {'pinnacle': dict(PIN), 'draftkings': {('over', 1.5): 1.7, ('under', 1.5): dk[pl]},
                                    'fanduel': {('over', 1.5): 1.7, ('under', 1.5): fd[pl]}}
    return ev(m)


DOG_B2B = dict(side='away', fav='home', b2b=dict(home=False, away=True))


def pilot(rows):
    return {r['player']: r for r in rows if r['lane'] == LANE}


class PriceGuard(unittest.TestCase):
    def run_flag(self, dk, fd):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): rows = P.flag('nba', game(dk, fd), NOW, set(), ctx(**DOG_B2B))
        return rows, [l for l in buf.getvalue().splitlines() if 'bad price' in l]

    def test_missing_and_text_price_skip_only_that_quote(self):
        rows, warn = self.run_flag(dk={'Ann Miss': None, 'Bo Text': 'abc', 'Cy Fine': 2.10},
                                   fd={'Ann Miss': 1.95, 'Bo Text': 1.90, 'Cy Fine': 1.85})
        R = pilot(rows)
        self.assertEqual(set(R), {'Ann Miss', 'Bo Text', 'Cy Fine'})           # no bet in the game is lost
        self.assertEqual((R['Ann Miss']['book'], R['Ann Miss']['price']), ('FD', 1.95))
        self.assertEqual((R['Bo Text']['book'], R['Bo Text']['price']), ('FD', 1.90))
        self.assertEqual((R['Cy Fine']['book'], R['Cy Fine']['price']), ('DK', 2.10))
        self.assertEqual(R['Ann Miss']['book_prices'], {'FD': 1.95})          # bad quote not carried on the row
        self.assertEqual(R['Bo Text']['book_prices'], {'FD': 1.90})
        self.assertEqual(len(warn), 2)                                          # one line per bad quote
        self.assertTrue(any('Ann Miss' in l and 'draftkings' in l for l in warn))
        self.assertTrue(any('Bo Text' in l and 'draftkings' in l for l in warn))

    def test_bad_price_never_becomes_a_number(self):
        # numeric text, bool, NaN, inf, 0, negative: none may be bet; a player whose only priced books are bad gets no row
        for bad in ('1.95', '+150', True, float('nan'), float('inf'), 0, -1.5, 1.0, [], {}):
            rows, warn = self.run_flag(dk={'Dee Bad': bad, 'Ed Ok': 1.90}, fd={'Dee Bad': bad, 'Ed Ok': 1.88})
            R = pilot(rows)
            self.assertNotIn('Dee Bad', R, f'bad price {bad!r} produced a row')
            self.assertEqual((R['Ed Ok']['book'], R['Ed Ok']['price']), ('DK', 1.90))
            self.assertEqual(len(warn), 2, bad)

    def test_floor_and_stamp_still_apply(self):
        rows, _ = self.run_flag(dk={'Fay Low': None}, fd={'Fay Low': 1.15})      # remaining valid quote is under the -500 floor
        r = pilot(rows)['Fay Low']
        P.pilot_decide([], [r])
        self.assertIs(r['pilot_live'], False)
        self.assertIn('floor', r['pilot_why'])
        rows, _ = self.run_flag(dk={'Gus Ok': 'n/a'}, fd={'Gus Ok': 1.91})
        r = pilot(rows)['Gus Ok']; P.pilot_decide([], [r])
        self.assertIs(r['pilot_live'], True)
        self.assertTrue(isinstance(r['price'], float) and math.isfinite(r['price']))

    def test_look_and_tags_survive_bad_price(self):
        d = game({'Hal Bad': 'x'}, {'Hal Bad': 1.9})
        with contextlib.redirect_stdout(io.StringIO()):
            rows = P.flag('nba', d, NOW, set(), ctx(**DOG_B2B))
            r = pilot(rows)['Hal Bad']
            r['looks'] = []
            P.look([r], game({'Hal Bad': None}, {'Hal Bad': 1.93}), NOW)
        self.assertEqual(r['looks'][-1].get('price'), 1.93)

    def test_bad_pinnacle_quote_skips_player_not_line_shift(self):
        # review r1: Pinnacle 1.5 under bad, 2.5 two-way -> must NOT bet the 2.5 alt line, and must not log a no-Pinnacle paper row
        d = ev({('player_threes', 'Ida Alt'): {'pinnacle': {('over', 1.5): 1.9, ('under', 1.5): None, ('over', 2.5): 3.0, ('under', 2.5): 1.4},
                                               'draftkings': {('over', 2.5): 2.8, ('under', 2.5): 1.42}},
                ('player_threes', 'Jo Ok'): {'pinnacle': dict(PIN), 'draftkings': {('over', 1.5): 1.7, ('under', 1.5): 1.9}}})
        with contextlib.redirect_stdout(io.StringIO()): rows = P.flag('nba', d, NOW, set(), ctx(**DOG_B2B))
        self.assertNotIn('Ida Alt', {r['player'] for r in rows if r['lane'] in (LANE, LANE + '_nopin')})
        self.assertIn('Jo Ok', pilot(rows))

    def test_pilot_decide_floor_fails_safe(self):
        from test_prop_promote_1217 import prow
        for bad in (float('inf'), float('nan'), '1.9', None, True):
            r = prow(lane=LANE, price=bad); P.pilot_decide([], [r]); self.assertIs(r['pilot_live'], False, bad)

    def test_price_cap_rejects_absurd_prices(self):
        # r2 (Sean): American |odds| > 2000 or an unsigned American-looking number (150) is not a valid decimal prop price
        for bad in (150, 1000000, 21.5, 1.04, 100, -150):
            rows, warn = self.run_flag(dk={'Kim Cap': bad, 'Lou Ok': 1.90}, fd={'Kim Cap': bad, 'Lou Ok': 1.88})
            R = pilot(rows)
            self.assertNotIn('Kim Cap', R, f'absurd price {bad!r} produced a row')
            self.assertEqual((R['Lou Ok']['book'], R['Lou Ok']['price']), ('DK', 1.90))
            self.assertEqual(len(warn), 2, bad)
        for edge in (1.05, 21.0):
            self.assertTrue(P.good_price(edge), edge)
        from test_prop_promote_1217 import prow
        for bad in (150, 21.5):
            r = prow(lane=LANE, price=bad); P.pilot_decide([], [r]); self.assertIs(r['pilot_live'], False, bad)

    def test_unreadable_game_price_sets_no_underdog(self):
        # r2 (Sean): a garbled / missing Pinnacle moneyline must never pick the favourite; no favourite -> no fav/dog tag -> no pilot bet
        def lines(h, a):
            e = dict(id='g1', home_team='H', away_team='A', bookmakers=[dict(key='pinnacle', markets=[
                dict(key='h2h', outcomes=[dict(name='H', price=h), dict(name='A', price=a)])])])
            return P.game_lines(lambda url: [e], 'api', 'k', 'basketball_nba')['g1']
        for h, a in (('+150', '-170'), (1.5, float('nan')), (float('inf'), 1.5), (True, 1.5), (None, 1.5), ('1.5', 2.6), (1.0, 2.0), ([], 1.5)):
            self.assertNotIn('favorite', lines(h, a), (h, a))
        self.assertEqual(lines(1.5, 2.6)['favorite'], 'home')
        self.assertEqual(lines(2.6, 1.5)['favorite'], 'away')
        self.assertEqual(lines(1.02, 26.0)['favorite'], 'home')          # a real huge moneyline still reads (cap is for props only)
        with contextlib.redirect_stdout(io.StringIO()):
            rows = P.flag('nba', game({'Max Dog': 1.95}, {'Max Dog': 1.9}), NOW, set(), ctx(side='away', fav=None, b2b=dict(home=False, away=True)))
        self.assertNotIn('Max Dog', pilot(rows))


if __name__ == '__main__':
    unittest.main()
