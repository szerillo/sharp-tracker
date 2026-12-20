"""12/20 (Sean): prop queue + T-90 pre-check (sharp/props_precheck.py). Information only: it may write data/state/props_precheck.json and
nothing else, it never changes the live board, and the T-60 flag stays the only bet decision. No network, fake Odds API.
Run: python3 -m unittest tests.test_props_precheck_1220"""
import datetime as dt, json, os, sys, tempfile, unittest
os.environ['PROPS_PRECHECK_TEST'] = '1'
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import props_precheck as PC

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 20, 22, 30, tzinfo=UTC)
LIVE = {'nba_threes_under_dog_b2b', 'nba_reb_under_star_home_or_dog', 'nba_threes_under_gap'}


def team(i, name): return dict(id=str(i), displayName=name, abbr=name[:3].upper())


def sched():
    # Jazz (away) played last night -> second night of a back-to-back tonight at Cleveland, 00:00Z (7 PM ET); Heat game not B2B
    return {
        '1': dict(event_id='1', start='2026-12-21T00:00Z', home_team=team(5, 'Cleveland Cavaliers'), away_team=team(26, 'Utah Jazz')),
        '2': dict(event_id='2', start='2026-12-20T00:30Z', home_team=team(3, 'Denver Nuggets'), away_team=team(26, 'Utah Jazz'), completed=True),
        '3': dict(event_id='3', start='2026-12-21T02:00Z', home_team=team(14, 'Miami Heat'), away_team=team(23, 'Sacramento Kings')),
    }


def odds(home='Cleveland Cavaliers', away='Utah Jazz', pin_ts='2026-12-20T22:28:00Z'):
    def mk(key, rows, book):
        return dict(key=key, last_update=pin_ts, outcomes=[o for (pl, ln, ov, un) in rows for o in
                    (dict(name='Over', description=pl, point=ln, price=ov), dict(name='Under', description=pl, point=ln, price=un))])
    pin = [mk('player_threes', [('Lauri Markkanen', 2.5, 1.80, 2.02), ('Darius Garland', 2.5, 1.90, 1.90)], 'pinnacle'),
           mk('player_rebounds', [('Lauri Markkanen', 7.5, 1.95, 1.87)], 'pinnacle'),
           mk('player_points', [('Lauri Markkanen', 24.5, 1.9, 1.9), ('Darius Garland', 20.5, 1.9, 1.9)], 'pinnacle')]
    dk = [mk('player_threes', [('Lauri Markkanen', 2.5, 1.70, 2.15)], 'draftkings'), mk('player_rebounds', [('Lauri Markkanen', 7.5, 1.80, 2.00)], 'draftkings')]
    fd = [mk('player_threes', [('Lauri Markkanen', 2.5, 1.72, 2.10)], 'fanduel')]
    return dict(id='ev1', home_team=home, away_team=away, commence_time='2026-12-21T00:00:00Z',
                bookmakers=[dict(key='pinnacle', markets=pin), dict(key='draftkings', markets=dk), dict(key='fanduel', markets=fd)])


def ctx(fav='home'):
    from sharp.props_paper_1217 import _nm
    roster = {_nm('Lauri Markkanen'): 'away', _nm('Darius Garland'): 'home'}
    return dict(team_of=lambda p: roster.get(_nm(p)), favorite=fav, b2b=dict(home=False, away=True), total=228.5)


class Queue(unittest.TestCase):
    def test_b2b_underdog_gets_the_dog_b2b_lane(self):
        q = PC.build_queue(sched(), NOW, LIVE, {PC.gkey('Cleveland Cavaliers', 'Utah Jazz'): 'home'})
        g = next(x for x in q if x['event_id'] == '1')
        self.assertEqual(g['b2b'], dict(home=False, away=True)); self.assertEqual(g['dog'], 'away'); self.assertEqual(g['spot'], 'B2B underdog')
        self.assertIn('nba_threes_under_dog_b2b', g['lanes'])
        self.assertEqual(g['precheck_at'], '2026-12-20T22:30:00Z'); self.assertEqual(g['confirm_at'], '2026-12-20T23:00:00Z')

    def test_unknown_or_favourite_side_has_no_dog_b2b_lane(self):
        g = next(x for x in PC.build_queue(sched(), NOW, LIVE, None) if x['event_id'] == '1')
        self.assertEqual(g['spot'], 'B2B'); self.assertNotIn('nba_threes_under_dog_b2b', g['lanes'])
        g = next(x for x in PC.build_queue(sched(), NOW, LIVE, {PC.gkey('Cleveland Cavaliers', 'Utah Jazz'): 'away'}) if x['event_id'] == '1')
        self.assertNotIn('nba_threes_under_dog_b2b', g['lanes'])

    def test_completed_and_far_games_are_not_queued_and_paper_lanes_never_listed(self):
        q = PC.build_queue(sched(), NOW, {'nba_reb_under_star_home_or_dog'}, None)
        self.assertNotIn('2', [x['event_id'] for x in q])
        self.assertTrue(all(x['lanes'] == ['nba_reb_under_star_home_or_dog'] for x in q))

    def test_clippers_spelling_matches(self):
        self.assertEqual(PC.gkey('Los Angeles Clippers', 'Utah Jazz'), PC.gkey('LA Clippers', 'Utah Jazz'))


class Precheck(unittest.TestCase):
    def test_lane_filters_and_numbers(self):
        rows = PC.precheck_game(odds(), ctx('home'), NOW, LIVE)
        by = {(r['lane'], r['player']): r for r in rows}
        b2b = by[('nba_threes_under_dog_b2b', 'Lauri Markkanen')]        # Jazz = underdog on a B2B: every Pinnacle main line
        self.assertTrue(b2b['qualifies_now']); self.assertEqual(b2b['best_book'], 'DK'); self.assertEqual(b2b['best_price'], 2.15)
        self.assertEqual(b2b['books'], {'DK': 2.15, 'FD': 2.10}); self.assertEqual(b2b['line'], 2.5)
        fu = (1 / 2.02) / (1 / 1.80 + 1 / 2.02); self.assertAlmostEqual(b2b['fair'], round(fu, 4))
        self.assertAlmostEqual(b2b['ev'], round(100 * (fu * 2.15 - 1), 1))
        self.assertNotIn(('nba_threes_under_dog_b2b', 'Darius Garland'), by)   # favourite, rested
        self.assertNotIn(('nba_threes_under_gap', 'Darius Garland'), by)        # favourite: threes gap lane is underdog only
        reb = by[('nba_reb_under_star_home_or_dog', 'Lauri Markkanen')]       # underdog -> rebounds lane applies
        self.assertEqual(reb['best_book'], 'DK')

    def test_stale_pinnacle_means_not_qualifying_for_gap_lanes(self):
        rows = PC.precheck_game(odds(pin_ts='2026-12-20T22:00:00Z'), ctx('home'), NOW, LIVE)
        gap = [r for r in rows if r['lane'] == 'nba_threes_under_gap']
        self.assertTrue(gap and not any(r['qualifies_now'] for r in gap))
        self.assertTrue(all('10 min' in r['why'] or 'edge' in r['why'] for r in gap))

    def test_no_rows_when_lane_not_live(self):
        self.assertEqual(PC.precheck_game(odds(), ctx('home'), NOW, set()), [])


class Run(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for p in ('data/nba', 'data/state'): os.makedirs(os.path.join(self.d, p))
        json.dump(sched(), open(os.path.join(self.d, 'data/nba/schedule.json'), 'w'))
        self.calls = []

    def get(self, u):
        self.calls.append(u)
        if '/odds?' in u and '/events/' not in u:   # game lines
            return [dict(id='ev1', home_team='Cleveland Cavaliers', away_team='Utah Jazz', bookmakers=[dict(key='pinnacle', markets=[
                dict(key='h2h', outcomes=[dict(name='Cleveland Cavaliers', price=1.4), dict(name='Utah Jazz', price=3.1)])])])]
        if u.split('?')[0].endswith('/events'):
            return [dict(id='ev1', home_team='Cleveland Cavaliers', away_team='Utah Jazz', commence_time='2026-12-21T00:00:00Z')]
        if '/events/ev1/odds' in u: return odds()
        return None

    def test_writes_only_its_own_file_and_checks_once(self):
        from sharp import props_paper_1217 as P17
        orig = P17.context
        P17.context = lambda get, sp, e, st, l, c, root=None: ctx(l.get(e['id'], {}).get('favorite'))
        try:
            before = set(os.listdir(os.path.join(self.d, 'data/state')))
            obj = PC.run('k', self.get, 'https://api', NOW, root=self.d)      # 90 minutes out
            after = set(os.listdir(os.path.join(self.d, 'data/state')))
            self.assertEqual(after - before, {'props_precheck.json'})
            self.assertTrue(obj['info_only'])
            self.assertIn('1', obj['checks']); self.assertEqual(obj['checks']['1']['minutes_before'], 90.0)
            self.assertTrue(any(r['lane'] == 'nba_threes_under_dog_b2b' for r in obj['checks']['1']['rows']))
            g = next(x for x in obj['queue'] if x['event_id'] == '1'); self.assertEqual(g['spot'], 'B2B underdog')
            n_odds = sum('/events/ev1/odds' in u for u in self.calls)
            PC.run('k', self.get, 'https://api', NOW + dt.timedelta(minutes=4), root=self.d)   # next pass: no second pre-check
            self.assertEqual(sum('/events/ev1/odds' in u for u in self.calls), n_odds)
        finally:
            P17.context = orig

    def test_idle_pass_costs_no_odds_calls(self):
        PC.run('k', self.get, 'https://api', NOW - dt.timedelta(hours=6), root=self.d)   # games 6+ h away: queue only, no API
        self.assertEqual(self.calls, [])
        self.assertTrue(json.load(open(os.path.join(self.d, 'data/state/props_precheck.json')))['queue'])

    def test_failed_lookup_is_retried_next_pass(self):
        real = self.get
        self.get = lambda u: None if '/events/ev1/odds' in u else real(u)
        from sharp import props_paper_1217 as P17
        orig = P17.context; P17.context = lambda get, sp, e, st, l, c, root=None: ctx(l.get(e['id'], {}).get('favorite'))
        try:
            o = PC.run('k', self.get, 'https://api', NOW, root=self.d); self.assertNotIn('1', o['checks'])
            self.get = real
            o = PC.run('k', self.get, 'https://api', NOW + dt.timedelta(minutes=4), root=self.d); self.assertIn('1', o['checks'])
        finally:
            P17.context = orig

    def test_never_writes_the_live_roster_cache(self):
        from sharp import props_paper_1217 as P17
        live_cache = os.path.join(self.d, 'live_rosters.json'); json.dump({'nba:5': ['x']}, open(live_cache, 'w'))
        orig_cp = P17._cache_path; P17._cache_path = lambda: live_cache
        real = self.get
        self.get = lambda u: None if '/roster' in u else real(u)       # rosters time out
        try:
            o = PC.run('k', self.get, 'https://api', NOW, root=self.d)
            self.assertEqual(json.load(open(live_cache)), {'nba:5': ['x']})   # live lanes' cache untouched
            self.assertNotIn('1', o['checks'])                               # empty roster -> not recorded, retried
            self.assertEqual(P17._cache_path(), live_cache)                  # restored after the pass
        finally:
            P17._cache_path = orig_cp

    def test_budget_stops_calls(self):
        o = PC.run('k', self.get, 'https://api', NOW, root=self.d, budget_s=0)
        self.assertEqual(self.calls, []); self.assertEqual(o['checks'], {})

    def test_refuses_to_write_a_placer_file(self):
        for name in PC.FORBIDDEN:
            with self.assertRaises(AssertionError): PC._write({}, os.path.join(self.d, name))


class Wiring(unittest.TestCase):
    def test_props_live_calls_precheck_last_inside_try(self):
        src = open(os.path.join(ROOT, 'sharp', 'props_live.py')).read()
        i = src.index('props_precheck.run(KEY, get, API, NOW)')
        self.assertGreater(i, src.rindex('json.dump(dict(built='))        # after every board write
        self.assertIn('except Exception as ex:', src[i:i + 200])

    def test_loop_pushes_precheck_file(self):
        from sharp import props_loop as PL
        self.assertIn('data/state/props_precheck.json', PL.FILES)
        wf = open(os.path.join(ROOT, '.github', 'workflows', 'props.yml')).read()
        self.assertIn('\n            /data/state/props_precheck.json\n', wf)

    def test_no_placer_reads_precheck(self):
        for fn in ('record_outcomes.py', 'lane_tiers.py', 'bet_log.py', 'props_paper_1217.py', 'props_paper_lanes.py'):
            p = os.path.join(ROOT, 'sharp', fn)
            if os.path.exists(p): self.assertNotIn('props_precheck', open(p).read(), fn)

if __name__ == '__main__':
    unittest.main()
