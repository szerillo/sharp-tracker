"""12/17 (Sean via Kirk): Bet Labs is the source for the wind rules.
1. Records: a played wind game counts when Bet Labs counts it and is out when it does not (sharp/wind_verdict.py, verdicts in
   data/state/betlabs_wind_verdicts.json), the pre-11/24 fills included (APPLY_PRE_SWITCH on, Sean 12/17).
2. Firing: the latest Bet Labs pull that covers the game decides, however old (labs_cover); the MySportsWeather fallback fires only when no
   pull covers the game (PIT @ JAX 12/14 fired on the fallback while a 16.2 h old pull had left it out).
Run: python3 -m unittest tests.test_wind_betlabs_1217"""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import wind_verdict as WV


def _sys():
    try:
        from sharp import systems as SYS
        return SYS
    except Exception as e:
        raise unittest.SkipTest(f'sharp.systems not importable here: {e}')


Z = lambda t: t.strftime('%Y-%m-%dT%H:%M:%SZ')


class Adjust(unittest.TestCase):
    V = {'cin': dict(counted=True, ts='2026-11-22T19:52:49Z'),          # lapsed on MySportsWeather, Bet Labs counts it
         'chi': dict(counted=False, ts='2026-12-12T15:00:24Z'),         # after the switch, not counted
         'jsu': dict(counted=False, ts='2026-11-27T12:00:00Z'),         # after the switch, never lapsed, not counted
         'pre': dict(counted=False, ts='2026-11-14T12:00:00Z'),         # before the switch, never lapsed
         'pit': dict(counted=False, ts='2026-11-21T14:58:03Z')}         # before the switch, lapsed

    def test_both_directions(self):
        old = WV.APPLY_PRE_SWITCH; WV.APPLY_PRE_SWITCH = False
        try: L = WV.adjust({'cin', 'chi', 'pit', 'other'}, self.V)
        finally: WV.APPLY_PRE_SWITCH = old
        self.assertNotIn('cin', L)            # counted -> back in the record
        self.assertIn('chi', L); self.assertIn('jsu', L); self.assertIn('pit', L)
        self.assertNotIn('pre', L)            # pre-switch, never lapsed: untouched while APPLY_PRE_SWITCH is off
        self.assertIn('other', L)             # non-wind / no verdict: unchanged

    def test_switch_on_12_17(self):
        self.assertTrue(WV.APPLY_PRE_SWITCH)      # Sean 12/17: the Bet Labs rule covers the pre-11/24 fills too

    def test_pre_switch_flag(self):
        old = WV.APPLY_PRE_SWITCH
        try:
            WV.APPLY_PRE_SWITCH = True
            self.assertIn('pre', WV.adjust(set(), self.V))
        finally:
            WV.APPLY_PRE_SWITCH = old

    def test_missing_or_bad_file(self):
        self.assertEqual(WV.load(os.path.join(tempfile.gettempdir(), 'no_such_verdicts_1217.json')), {})
        with tempfile.TemporaryDirectory() as d:
            for bad in ([], {'fills': []}, {'fills': None}, {'fills': {'a': 1, 'b': dict(counted=True)}}):
                p = os.path.join(d, 'v.json'); json.dump(bad, open(p, 'w'))
                self.assertIn(WV.load(p), ({}, {'b': dict(counted=True)}))
        self.assertEqual(WV.adjust({'x'}, {'x': None, 'y': 'bad'}), {'x'})


class Cover(unittest.TestCase):
    def setUp(self):
        self.S = _sys(); self.d = tempfile.TemporaryDirectory(); self.old = (self.S.BLP, list(self.S._BLP))
        self.start = self.S.NOW + dt.timedelta(hours=6)

    def tearDown(self):
        self.S.BLP = self.old[0]; self.S._BLP[:] = self.old[1]; self.d.cleanup()

    def pull(self, age_h, picks, screens=(1772775, 769171)):
        p = os.path.join(self.d.name, 'blp.json')
        json.dump(dict(pulled=Z(self.S.NOW - dt.timedelta(hours=age_h)), screens=[dict(id=i) for i in screens], picks=picks), open(p, 'w'))
        self.S.BLP = p; self.S._BLP[:] = []

    PIT = dict(sid=1772775, date='x', away='Pittsburgh Steelers', home='Jacksonville Jaguars', info='Avg Wind Speed 11')

    def test_stale_pull_still_decides(self):
        self.pull(20, [])                                                     # 20 h old, does not list the game
        on, _ = self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start)
        self.assertIs(on, False)
        self.assertEqual(self.S.labs_pick(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars'), (None, None))   # old freshness check: none
        self.pull(20, [self.PIT])
        on, p = self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start)
        self.assertIs(on, True); self.assertIn('Bet Labs wind 11 mph', self.S.labs_label(p)); self.assertIn('h old', self.S.labs_age_note(p))

    def test_coverage(self):
        self.pull(5 * 24, [])                                                 # 5 days old, still the latest: it decides (no fallback)
        self.assertIs(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start)[0], False)
        self.pull(1, [self.PIT], screens=(769171,))                           # screen missing from the pull: no bet and no fallback
        self.assertIs(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start)[0], False)
        self.S.BLP = os.path.join(self.d.name, 'missing.json'); self.S._BLP[:] = []      # no pull at all: fallback allowed
        self.assertEqual(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start), (None, None))
        p = os.path.join(self.d.name, 'half.json'); open(p, 'w').write('{"pulled": "2026-12-1')      # half-written file: no bet, no fallback
        self.S.BLP = p; self.S._BLP[:] = []
        self.assertIs(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start)[0], False)
        json.dump(dict(picks=[]), open(p, 'w')); self.S._BLP[:] = []                       # no 'pulled'
        self.assertIs(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start)[0], False)
        self.pull(1, [self.PIT])                                              # pulled after the start
        self.assertEqual(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.S.NOW - dt.timedelta(hours=2)), (None, None))


    def test_errored_screen_not_covered(self):                                  # review r3: a failed fetch is not "Bet Labs left it out"
        self.pull(2, [])
        d = json.load(open(self.S.BLP)); d['errors'] = ['1772775:Failed to fetch']; json.dump(d, open(self.S.BLP, 'w')); self.S._BLP[:] = []
        self.assertEqual(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start), (None, None))
        self.assertIs(self.S.labs_cover(769171, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start)[0], False)   # other screen still decides

    def test_game_past_pull_dates(self):                                       # review r3: a pull only covers the dates it can list
        self.pull(20 * 24, [])                                                 # 20 days old: today's game is past its list
        self.assertEqual(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start), (None, None))
        self.pull(2, [])
        self.assertEqual(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.S.NOW + dt.timedelta(days=16)), (None, None))
        self.pull(10 * 24, [])                                                 # r4/r5: 10 days old, game today: past what it could list
        self.assertEqual(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start), (None, None))
        self.pull(2, [])
        self.assertIs(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.S.NOW + dt.timedelta(days=4))[0], False)

    def test_no_picks_key(self):                                                # r3 nit: no crash, no bet, no fallback
        p = os.path.join(self.d.name, 'blp.json'); json.dump(dict(pulled=Z(self.S.NOW), screens=[dict(id=1772775)]), open(p, 'w'))
        self.S.BLP = p; self.S._BLP[:] = []
        self.assertIs(self.S.labs_cover(1772775, 'Pittsburgh Steelers', 'Jacksonville Jaguars', self.start)[0], False)


class Firing(unittest.TestCase):
    def setUp(self):
        self.S = _sys()
        self.lp = dict(sid=1772775, info='Avg Wind Speed 12', pulled=Z(self.S.NOW - dt.timedelta(hours=3)))
        self.wx = dict(gust_mph=20, temp_f=50)

    def trig(self, lf, lh, wr=12):
        return self.S.nfl_wind_triggers(lf, self.lp, lh, self.lp, wr, f'MySportsWeather {wr} mph', 'cross-check x', self.wx, False)

    def test_left_out_never_falls_back(self):
        t = self.trig(False, False)                       # a covering pull (any age) leaves it out, forecast 12 mph
        self.assertNotIn('wind1014', t); self.assertNotIn('wind1014_1h', t); self.assertIn('wind_msw_only', t)

    def test_no_pull_falls_back(self):
        t = self.trig(None, None)
        self.assertIn('FALLBACK: no Bet Labs pull covers this game', t['wind1014']); self.assertIn('wind1014_1h', t)
        self.assertNotIn('wind1014_1h', self.trig(None, None, wr=14))      # first-half screen is 10-13

    def test_listed_fires(self):
        t = self.trig(True, False, wr=None)
        self.assertIn('Bet Labs wind 12 mph', t['wind1014']); self.assertNotIn('wind1014_1h', t)
        self.assertIn('wind1014_1h', self.trig(True, True))


class Backfill(unittest.TestCase):
    """The committed verdicts (data/state/betlabs_wind_verdicts.json) carry the 12/17 calls."""
    def test_known_games(self):
        V = WV.load()
        if not V: self.skipTest('no verdicts file checked out')
        want = {'1368084e5f5d': True,                                   # CIN @ WSH 11/23: Bet Labs past picks, W at 11 mph
                '3e60ae92547f': False, '8c65de147b5c': False, '88075b642aa5': False,   # CHI @ MIA, ATL @ CLE (+1H) 12/13
                '00d1a6909745': False,                                  # PIT @ JAX 12/14
                'e37c40cee371': False,                                  # JSU @ DEL 11/28 (CFB): dropped by the 19:59Z pull
                'e3622d1ec09a': False, 'de8eb7065f21': False,           # PIT @ PHI 11/22 (+1H)
                '54aab40ef739': False, '595ec8cafccc': True,            # HOU @ PIT 12/6: Bet Labs wind 14 -> full game only (1H screen is 10-13)
                'f64537cdd120': True, '7c16444b6173': True}             # WSH @ TEN, JAX @ CHI 1H 12/6: counted
        self.assertEqual({k: V.get(k, {}).get('counted') for k in want}, want)
        L = WV.adjust(set(), V)
        self.assertEqual({k for k, v in V.items() if not v.get('counted')} - L, set())      # every not-counted played fill is out
        self.assertNotIn('1368084e5f5d', L); self.assertIn('e37c40cee371', L); self.assertIn('00d1a6909745', L)


    def test_one_count_per_screen(self):                                        # review r3 must-fix: wind1014 + wind1014_cold share a screen
        from sharp.research import wind_verdicts_backfill as B
        mk = lambda rule, ts, lap: dict(rule=rule, event_id='9', paper=True, ts=ts, was_lapsed=lap, counted=True, src='x')
        V = {'a': mk('wind1014', '2026-12-01T00:00:00Z', True), 'b': mk('wind1014_cold', '2026-12-02T00:00:00Z', False),
             'c': mk('wind1014_1h', '2026-12-01T00:00:00Z', False)}
        B.one_per_screen(V)
        self.assertEqual({k: v['counted'] for k, v in V.items()}, {'a': False, 'b': True, 'c': True})   # live-at-kickoff fill kept; 1H screen separate

    def test_roof_beats_bet_labs_sofi(self):                                     # Sean 12/17: SoFi is roofed, wind doesn't apply
        V = WV.load()
        if not V: self.skipTest('no verdicts file checked out')
        self.assertTrue(V['d8602db666ee']['counted'])                          # Bet Labs counts LAC @ LAR (14 mph)
        from sharp import roofs as RF
        sched = {'venue': {'fullName': 'SoFi Stadium'}, 'home_team': {'displayName': 'Los Angeles Rams'}, 'home': 'LAR'}
        self.assertTrue(RF.record_roofed('nfl', sched, '2026-10-31T15:16:23Z')[0])   # ...but the record rule takes it out anyway


class RecordsCheck(unittest.TestCase):
    """The past-picks file the verdicts come from matches Bet Labs' saved season records (review 12/17)."""
    def test_checked_in_files_agree(self):
        try: from sharp.research import wind_verdicts_backfill as B
        except Exception as e: self.skipTest(f'backfill not importable here: {e}')
        if not (os.path.exists(B.PAST_PICKS) and os.path.exists(B.RECORDS)): self.skipTest('no Bet Labs files checked out')
        past = json.load(open(B.PAST_PICKS))['picks']
        if json.load(open(B.RECORDS)).get('pulled_at', '') > '2026-12-17T16:00:00Z': self.skipTest('Bet Labs records moved on since the 12/17 pull')
        self.assertEqual(B.records_check(past), [])
        bad = json.loads(json.dumps(past)); bad['769171'].append(['2026-12-06', 'Houston Texans', 'Pittsburgh Steelers', 14, 'W', 91, 20, 0, 0])
        self.assertTrue(B.records_check(bad))      # one extra pick -> mismatch -> the backfill stops


if __name__ == '__main__':
    unittest.main()
