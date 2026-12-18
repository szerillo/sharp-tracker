"""12/17 ~4:30 PM ET (Sean, "stick with the underdog B2B bets; size to 0.5u"; research/process/LANE_SLICE_2026-12-17.md):
- nba_threes_under_gap (0.5u live) bets only when the player's team is the UNDERDOG on Pinnacle's game moneyline (same definition and price
  guard as the dog-B2B pilot); favourite / unreadable rows are PAPER under nba_threes_under_gap_fav_paper.
- nba_threes_under_dog_b2b pilot 0.25u -> 0.5u, stop rule unchanged.
- Never two bets (and never 1.0u) on one player / stat / side across the two lanes or two lines of the threes lane."""
import os, sys, json, unittest, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT, props_paper_1217 as P

AFTER = '2026-12-18T00:40:00Z'


def ctx(fav, side):
    return dict(favorite=fav, team_of=lambda pl: side)


class Sizes(unittest.TestCase):
    def test_pilot_half_unit_and_stop_rule(self):
        self.assertEqual(LT.prop_size_u('nba_threes_under_dog_b2b'), 0.5)
        self.assertEqual(LT.prop_size_u('nba_threes_under_gap'), 0.5)
        self.assertEqual((LT.PILOT_MAX_ROWS, LT.pilot_stop_units('nba_threes_under_dog_b2b')), (100, -12.5))   # 12/17 21:30 ET: was -5u
        self.assertIn('nba_threes_under_dog_b2b', LT.LIVE_LANES)
        self.assertIn('nba_threes_under_gap', LT.LIVE_LANES)
        self.assertNotIn(LT.THREES_FAV_PAPER, LT.LIVE_LANES)
        # nothing in the props sizes above 0.5u
        self.assertLessEqual(max(LT.PROPS_LANE_SIZE.values()), 0.5); self.assertLessEqual(LT.PROPS_LIVE_SIZE, 0.5)


class FavDog(unittest.TestCase):
    def test_same_definition(self):
        self.assertEqual(P.team_favdog(ctx('home', 'home'), 'x'), 'fav')
        self.assertEqual(P.team_favdog(ctx('home', 'away'), 'x'), 'dog')
        self.assertIsNone(P.team_favdog(ctx(None, 'away'), 'x'))          # unreadable game price: no underdog
        self.assertIsNone(P.team_favdog(ctx('away', None), 'x'))          # player's team unknown
        self.assertIsNone(P.team_favdog({}, 'x'))
        # the pilot's tag uses the same function
        self.assertEqual(P.player_tags('nba', {}, 'x', ctx('home', 'away'))['favdog'], 'dog')
        self.assertNotIn('favdog', P.player_tags('nba', {}, 'x', ctx(None, 'away')))

    def _lines(self, h, a):
        ev = dict(id='E1', home_team='H', away_team='A', bookmakers=[dict(key='pinnacle', markets=[dict(key='h2h', outcomes=[dict(name='H', price=h), dict(name='A', price=a)])])])
        return P.game_lines(lambda u: [ev], 'api', 'k', 'basketball_nba')['E1']

    def test_price_guard(self):
        self.assertEqual(self._lines(1.5, 2.7).get('favorite'), 'home')
        for h, a in ((None, 2.7), ('1.5', 2.7), (float('nan'), 2.7), (1.9, 1.9), (0.5, 2.7), (True, 2.7)):
            self.assertIsNone(self._lines(h, a).get('favorite'), (h, a))

    def test_threes_favdog_fail_closed(self):
        def boom(u): raise RuntimeError('net down')
        fd, why = P.threes_favdog(boom, 'api', 'k', dict(id='E1', home_team='H', away_team='A'), dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc), 'x', {})
        self.assertIsNone(fd); self.assertTrue(why)
        fd, why = P.threes_favdog(lambda u: None, 'api', 'k', dict(id='E1', home_team='H', away_team='A'), dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc), 'x', {})
        self.assertIsNone(fd); self.assertIn('moneyline', why)


class Gate(unittest.TestCase):
    def test_threes_dog_ok(self):
        self.assertTrue(LT.threes_dog_ok(dict(flagged='2026-12-16T23:00:00Z')))         # earlier rows keep their call
        self.assertTrue(LT.threes_dog_ok(dict(flagged='2026-12-17T23:00:00Z', favdog='dog')))
        for fd in ('fav', None, '', 'DOG'):
            self.assertFalse(LT.threes_dog_ok(dict(flagged='2026-12-17T23:00:00Z', favdog=fd)), fd)
        self.assertFalse(LT.threes_dog_ok(dict(favdog='fav')))                          # no flag time: fail closed
        self.assertFalse(LT.threes_dog_ok(dict(flagged=None)))

    def test_fav_paper_record(self):
        b = LT.apply(dict(rule=LT.THREES_FAV_PAPER, src='props', cat='lean C', start=AFTER, flagged='2026-12-17T23:50:00Z'))
        self.assertEqual((b['cat'], b['lane_tier'], b['lane']), ('paper P', 'paper', LT.THREES_FAV_PAPER))

    def test_props_live_wiring(self):
        src = open(os.path.join(ROOT, 'sharp', 'props_live.py')).read()
        self.assertIn("lane_(r) == THREES_LANE and not threes_dog_ok(r)", src)
        self.assertIn("dict(r, lane=THREES_FAV_PAPER, tier='paper', live=False, paper_only=True) if _favpaper(r)", src)
        self.assertIn("_P17f.threes_favdog(get, API, KEY, e, st, player, _fd_state)", src)
        self.assertIn("open_ = [dict(r, live=False, tier='paper') if r.get('lane') == THREES_LANE else r for r in open_]", src)   # fail closed

    def test_bet_log_rows(self):
        bl = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn("fav_ = bool(live and th_ and not TDOK_(p))", bl)
        self.assertIn("(TFP_ if fav_ else 'nba_threes_under_gap')", bl)


class Board(unittest.TestCase):
    """The board loop from props_live, replayed on sample rows."""
    def board(self, rows):
        from sharp.lane_tiers import LIVE_LANES, prop_size_u, THREES_LANE, THREES_FAV_PAPER, threes_dog_ok
        lane_ = lambda r: THREES_LANE
        _favpaper = lambda r: lane_(r) == THREES_LANE and not threes_dog_ok(r)
        open_ = [dict(r, lane=THREES_FAV_PAPER, tier='paper', live=False, paper_only=True) if _favpaper(r)
                 else dict(r, lane=lane_(r), tier='live', live=True, size_u=prop_size_u(lane_(r))) for r in rows]
        one = P.Held()
        for i, r in enumerate(open_):
            if r.get('live') is True and r.get('lane') == THREES_LANE:
                if r in one: open_[i] = dict(r, live=False, tier='paper', dup_player=True)
                else: one.add(r)
        return open_

    def test_board(self):
        base = dict(sport='nba', market='player_threes', game='A @ H', start=AFTER, side='under', flagged='2026-12-17T23:50:00Z')
        B = self.board([dict(base, key='1', player='Dog One', favdog='dog', line=2.5), dict(base, key='2', player='Fav Two', favdog='fav', line=2.5),
                        dict(base, key='3', player='Unk Three', line=2.5), dict(base, key='4', player='Dog One', favdog='dog', line=3.5)])
        self.assertEqual([(r['key'], r['live'], r['lane']) for r in B],
                         [('1', True, 'nba_threes_under_gap'), ('2', False, 'nba_threes_under_gap_fav_paper'),
                          ('3', False, 'nba_threes_under_gap_fav_paper'), ('4', False, 'nba_threes_under_gap')])
        self.assertEqual(B[0]['size_u'], 0.5)


if __name__ == '__main__':
    unittest.main()
