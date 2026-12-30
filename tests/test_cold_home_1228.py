"""12/28 (Sean: "would like to implement this immediately"): NFL cold home lane (sharp/cold_home.py, systems.py hook, lane_tiers LIVE_1228).
tests/fixtures/nfl_cold_study_1228.json = every outdoor NFL game since 2022 in the study (workspace research/climate_1227):
[ET date, home, away, season type, kickoff temperature, 1 if the study bet it]. The Engine tests run systems.main() on a throwaway folder."""
import datetime as dt, importlib.util, io, contextlib, json, os, shutil, sqlite3, subprocess, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, ROOT)
from sharp import cold_home as CH, fills as FI, lane_tiers as LT, price_path as PP, roofs as RF, season as SEA, systems as S

NODE = shutil.which('node') or next((p for p in [os.path.expanduser('~/.openclaw/tools/node/bin/node')] if os.path.exists(p)), None)
KO = dt.datetime(2027, 1, 3, 18, 0, tzinfo=dt.timezone.utc)      # Sunday 1 PM ET
D = dt.date.fromisoformat
iso = lambda t: t.strftime('%Y-%m-%dT%H:%M:%SZ')
H = lambda h: KO - dt.timedelta(hours=h)


class Rule(unittest.TestCase):
    def test_same_call_as_the_study_on_every_outdoor_game_since_2022(self):
        G = json.load(open(os.path.join(ROOT, 'tests', 'fixtures', 'nfl_cold_study_1228.json')))
        self.assertEqual((len(G), sum(g[5] for g in G), sum(g[3] == 3 for g in G)), (877, 26, 40))
        bad = [g for g in G if CH.game_call(g[4], g[1], g[2], D(g[0]), False, g[3]) != bool(g[5])]
        self.assertEqual(bad, [])

    def test_edges(self):
        self.assertTrue(CH.rule(35.0, 40, 70)); self.assertFalse(CH.rule(35.01, 40, 70))              # 1: exactly 35.0
        self.assertTrue(CH.rule(33.1, 40, 53.1)); self.assertFalse(CH.rule(33.1, 40, 53.09))          # 2: exactly 20.0 below the visitor's normal
        self.assertTrue(CH.rule(20.3, 35.3, 60)); self.assertFalse(CH.rule(20.3, 35.31, 60))          # 3: exactly 15.0 from the home normal
        self.assertTrue(CH.rule(35.0, 20.0, 70)); self.assertFalse(CH.rule(35.0, 19.9, 70))           #    ... in the other direction too
        for x in (None, float('nan'), '30', True):                                                    # 4: missing data
            self.assertFalse(CH.rule(x, 35, 70)); self.assertFalse(CH.rule(30, x, 70)); self.assertFalse(CH.rule(30, 35, x))
        self.assertFalse(CH.game_call(30, 'DET', 'MIA', D('2027-01-03')))                                     # 5: dome home
        self.assertFalse(CH.game_call(30, 'IND', 'MIA', D('2027-01-03')))                                     # 6: retractable home
        self.assertTrue(CH.game_call(30, 'BUF', 'MIA', D('2027-01-03'))); self.assertFalse(CH.game_call(30, 'BUF', 'MIA', D('2027-01-03'), neutral=True))      # 7
        self.assertFalse(CH.game_call(30, 'BUF', 'MIA', D('2027-01-03'), neutral=None))                       #    unknown = no bet
        self.assertTrue(CH.game_call(25, 'BUF', 'MIA', D('2027-01-17'), season_type=3))                       # 8: playoffs
        self.assertFalse(CH.game_call(30, 'BUF', 'MIA', D('2027-01-03'), season_type=1)); self.assertFalse(CH.game_call(30, 'BUF', 'MIA', D('2027-01-03'), season_type=None))
        self.assertTrue(CH.game_call(33, 'WSH', 'LAR', D('2027-01-03'))); self.assertTrue(CH.game_call(33, 'WAS', 'LA', D('2027-01-03')))                      # 9: both spellings
        self.assertFalse(CH.game_call(30, 'BUF', 'GB', D('2027-01-03')))                                      # 10: a visitor used to it

    def test_normals_go_by_iso_week_like_the_study(self):                                             # review r1: nearest calendar date was the wrong week
        self.assertAlmostEqual(CH.normal('CLE', D('2027-01-03')), 37.55, 2)                           # Sunday of ISO week 53 = the study's week 52
        self.assertAlmostEqual(CH.normal('CLE', D('2027-01-04')), 30.28, 2)
        self.assertFalse(CH.game_call(20, 'CLE', 'IND', D('2027-01-03'))); self.assertTrue(CH.game_call(23, 'CLE', 'IND', D('2027-01-03')))

    def test_skipping_every_roofed_home_loses_nothing(self):
        self.assertEqual(CH.ROOF, set(RF.NFL_HOME_ROOF)); self.assertEqual(CH.ROOF, S.ROOF_NFL)
        for t in CH.ROOF:
            self.assertEqual(CH.normal(t, D('2027-01-03')), 70.0)
            for T in range(-20, 36): self.assertFalse(CH.rule(T, 70.0, 85.0))

    def test_every_team_has_a_normal_for_every_week_of_the_season(self):
        day = dt.date(2026, 9, 3)
        while day <= dt.date(2027, 2, 10):
            for t in RF.NFL_HOME_ROOF | {k: 0 for k in ('BAL', 'BUF', 'CAR', 'CHI', 'CIN', 'CLE', 'DEN', 'GB', 'JAX', 'KC', 'MIA', 'NE', 'NYG', 'NYJ', 'PHI', 'PIT', 'SEA', 'SF', 'TB', 'TEN', 'WSH')}:
                self.assertTrue(-5 < CH.normal(t, day) < 90)
            day += dt.timedelta(days=1)


def wx(h, temp, ev='g1', home='BUF', away='MIA', ko=KO, lat=42.7738, lon=-78.787, **k):
    return dict(ts=iso(ko - dt.timedelta(hours=h)), espn_id=ev, kickoff_utc=iso(ko), hours_to_kickoff=round(h, 2), away=away, home=home, indoor=False, lat=lat, lon=lon,
                wind_mph=5.0, gust_mph=9.0, temp_f=temp, temp_kick_f=temp, **k)


class Reading(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d); self.p = os.path.join(self.d, 'w.jsonl')

    def write(self, rows):
        with open(self.p, 'w') as f: f.write(''.join((r if isinstance(r, str) else json.dumps(r)) + '\n' for r in rows))

    def call(self, h, rows=None, home='BUF', away='MIA', neutral=False, st=2, ko=KO, day=D('2027-01-03')):
        if rows is not None: self.write(rows)
        return CH.decide(self.p, 'g1', ko, ko - dt.timedelta(hours=h), home, away, neutral, st, day)

    def test_first_reading_from_four_hours_decides_and_later_ones_never_flip_it(self):
        rows = [wx(30, 25), wx(4.1, 25), wx(3.9, 36), wx(3.5, 30), wx(2.6, 25)]
        self.assertEqual(self.call(4.05, rows)['status'], 'early')
        for h in (3.8, 3.0, 2.0, 1.1): self.assertEqual((self.call(h)['status'], self.call(h)['temp']), ('no', 36.0))
        rows[2]['temp_kick_f'] = 34
        for h in (3.8, 3.0, 2.0, 1.1): self.assertEqual((self.call(h, rows)['status'], self.call(h)['lead_h']), ('fire', 3.9))
        self.assertEqual(self.call(1.1, rows[::-1])['temp'], 34.0)                                  # file order does not matter

    def test_missing_or_stale_never_fires(self):
        self.assertEqual(self.call(3.5, [wx(5, 25), wx(4.2, 25)])['status'], 'wait')                 # only older readings: wait
        self.assertEqual(self.call(2.4)['status'], 'missing')                                       # ... and then no bet
        self.assertEqual(self.call(2.0, [wx(2.3, 25)])['status'], 'missing')                         # too late a reading does not count
        os.remove(self.p); self.assertEqual(self.call(3.0)['status'], 'wait')                        # no file
        for r in (wx(3.9, None), dict(wx(3.9, 25), temp_kick_f=None), {k: v for k, v in wx(3.9, 25).items() if k != 'temp_kick_f'}, dict(wx(3.9, 25), indoor=True),
                  dict(wx(3.9, 25), kickoff_utc=iso(KO + dt.timedelta(hours=3))), dict(wx(3.9, 25), lat=51.5, lon=-0.1), dict(wx(3.9, 25), lat=None), dict(wx(3.9, 25), espn_id='g11'), '{"espn_id": "g1", bro'):
            self.assertEqual(self.call(3.5, [r])['status'], 'wait', r)
        self.assertEqual(self.call(3.5, [wx(3.9, None), wx(3.6, 25)])['temp'], 25.0)                 # a failed reading: the next one counts

    def test_not_this_rules_game(self):
        for k in (dict(home='DET'), dict(home='IND'), dict(neutral=True), dict(neutral=None), dict(st=1), dict(st=None)): self.assertEqual(self.call(3.5, [wx(3.9, 25)], **k)['status'], 'out')

    def test_sunday_night_uses_the_new_york_date(self):
        ko = dt.datetime(2027, 1, 4, 1, 20, tzinfo=dt.timezone.utc)                                  # Sunday 8:20 PM ET = Monday in UTC
        d = self.call(3.5, [wx(3.9, 30, home='NE', away='DEN', ko=ko, lat=42.0909, lon=-71.2643)], home='NE', away='DEN', ko=ko, day=S.N.et_date(ko))
        self.assertEqual((d['status'], d['home_normal'], d['away_normal']), ('no', CH.normal('NE', D('2027-01-03')), CH.normal('DEN', D('2027-01-03'))))


class Stop(unittest.TestCase):
    def test_paper_after_25_live_bets(self):
        L = [dict(rule_tag=f'paper:{CH.LIVE_TAG}', result=None if i % 2 else 'W') for i in range(24)] + [dict(rule_tag='paper:wind1014'), dict(rule_tag=f'paper:{CH.PAPER_TAG}')]
        self.assertEqual(CH.tag_for({}, 'new', L), CH.LIVE_TAG)
        L.append(dict(rule_tag=f'paper:{CH.LIVE_TAG}', result=None)); self.assertEqual(CH.tag_for({}, 'new', L), CH.PAPER_TAG)
        self.assertEqual(CH.tag_for({f'5:{CH.LIVE_TAG}': {}}, '5', L), CH.LIVE_TAG); self.assertEqual(CH.tag_for({f'5:{CH.PAPER_TAG}': {}}, '5', []), CH.PAPER_TAG)      # a game keeps its tag
        L[0]['result'] = 'void'; self.assertEqual((CH.live_count(L), CH.tag_for({}, 'new', L)), (24, CH.LIVE_TAG))      # a cancelled bet is not a bet


class Lane(unittest.TestCase):
    def test_tiers_sizes_and_record(self):
        self.assertIn(CH.LIVE_TAG, LT.LIVE_LANES); self.assertNotIn(CH.PAPER_TAG, LT.LIVE_LANES)
        self.assertEqual((S.EVIDENCE[CH.LIVE_TAG]['tier'], S.EVIDENCE[CH.PAPER_TAG]['tier']), ('C', 'P'))
        self.assertEqual(S.RULES[CH.LIVE_TAG], dict(market='spread', side='home', stake=0.25))
        from sharp import bet_log as BL
        self.assertEqual(BL.size_units('lean C', CH.LIVE_TAG, 'nfl', '2027-01-03T14:00:00Z', '2027-01-03T18:00:00Z'), 0.25)
        row = lambda rule, cat: LT.stamp_record(LT.apply(dict(src='system', cat=cat, rule=rule, sport='nfl', start=iso(KO), flagged=iso(H(3.5)))))
        self.assertTrue(row(CH.LIVE_TAG, 'lean C')['in_record']); self.assertFalse(row(CH.PAPER_TAG, 'paper P')['in_record'])

    def test_evidence_is_honest(self):
        t = S.EVIDENCE[CH.LIVE_TAG]['train'] + S.EVIDENCE[CH.LIVE_TAG]['hold'] + S.DESC[CH.LIVE_TAG]
        for x in ('82-45-4', '+24.6% on 131', '+15.6% on 137', 'NOT a passed test', '150', '10-23', '2 to 5%', 'may be zero', 'untested', '40-22-2', 'Sean decides'): self.assertIn(x, t)
        self.assertNotIn(CH.LIVE_TAG, S.WC)                                                          # the backtest is text, never a record

    def test_page_names_and_bet_list(self):
        page = open(os.path.join(ROOT, 'index.html')).read(); act = open(os.path.join(ROOT, 'portal', 'act_now.js')).read()
        for f in (page, act):
            for t in CH.TAGS: self.assertIn(f"{t}: 'NFL cold: home team vs a visitor not used to it", f)
        self.assertRegex(page, r'portal/act_now\.js\?v=[0-9a-f]{8}"')


class Logger(unittest.TestCase):
    def rows(self, ko, temps, winds=None):
        spec = importlib.util.spec_from_file_location('nflwx', os.path.join(ROOT, 'loggers', 'nfl', 'weather.py')); W = importlib.util.module_from_spec(spec)
        with mock.patch.object(sys, 'argv', ['weather.py']): spec.loader.exec_module(W)
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d); W.OUT = d; W.VEN = os.path.join(d, 'v.json')
        ev = dict(id='g1', date=ko.strftime('%Y-%m-%dT%H:%MZ'), competitions=[dict(venue=dict(id='1', fullName='X', indoor=False, address=dict(city='Orchard Park', state='NY')),
                  competitors=[dict(homeAway='home', team=dict(abbreviation='BUF')), dict(homeAway='away', team=dict(abbreviation='MIA'))])])
        times = [(ko.replace(hour=0, minute=0) + dt.timedelta(hours=i)).strftime('%Y-%m-%dT%H:00') for i in range(48)]
        fc = dict(hourly=dict(time=times, temperature_2m=temps, wind_speed_10m=winds or [5.0] * 48, wind_gusts_10m=[9.0] * 48, precipitation=[0.0] * 48)); urls = []
        with mock.patch.object(W, 'g', lambda u, timeout=15: (urls.append(u), dict(events=[ev]) if 'espn' in u else fc)[1]), contextlib.redirect_stdout(io.StringIO()): W.main()
        return [json.loads(l) for l in open(os.path.join(d, 'weather.jsonl'))][0], urls

    def test_kickoff_minute_temperature(self):
        ko = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=2)).replace(hour=1, minute=20, second=0, microsecond=0); T = [float(i) for i in range(48)]
        r, urls = self.rows(ko, T); self.assertEqual((r['temp_f'], r['temp_kick_f']), (1.0, 1.33))
        self.assertEqual(self.rows(ko.replace(minute=0), T)[0]['temp_kick_f'], 1.0)
        self.assertIsNone(self.rows(ko, [1.0] * 2 + [None] * 46)[0]['temp_kick_f'])
        r = self.rows(ko.replace(hour=23, minute=30), T, [10.0] * 24 + [30.0] * 24)[0]                # past midnight UTC: next day's hour for the temperature only
        self.assertEqual((r['temp_kick_f'], r['wind_mph']), (23.5, 10.0))


NAMES = dict(BUF='Buffalo Bills', MIA='Miami Dolphins', DET='Detroit Lions')
class Engine(unittest.TestCase):
    """systems.main() end to end on a throwaway folder."""
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d); self.addCleanup(self.forget)      # no fake schedule left for other tests
        for p in ('data/state', 'data/nfl/weather'): os.makedirs(os.path.join(self.d, p))
        self.sd = os.path.join(self.d, 'data', 'state'); self.wx = os.path.join(self.d, 'data', 'nfl', 'weather', 'weather.jsonl')
        j = lambda *p: os.path.join(self.d, *p)
        for o, k in ((S, dict(ROOT=self.d, SD=self.sd, DB=j('data', 'state', 'x.sqlite'), FIRED=j('data', 'state', 'system_fired.json'), VIEW=j('data', 'state', 'system_fires.json'), WX=self.wx,
                              WX_CFB=j('none'), MOS=j('none'), BLP=j('none'))), (FI, dict(FILLS=j('data', 'state', 'fills.jsonl'))), (SEA, dict(ROOT=self.d))):
            for a, v in k.items(): m = mock.patch.object(o, a, v); m.start(); self.addCleanup(m.stop)
        m = mock.patch.object(PP, 'log_sys_fire', lambda *a, **k: None); m.start(); self.addCleanup(m.stop)

    def forget(self):
        for c in (CH.MISSED, S.SCHED_CACHE, S._BLP, S.ROOF_SKIPS, S._INDOOR): c.clear()

    def run_at(self, h, line=-3.0, readings=((3.9, 25.0),), home='BUF', st=2, neutral=False, season=None, extra=(), quotes=True):
        now = H(h); open(self.wx, 'w').write(''.join(json.dumps(wx(a, t, home=home)) + '\n' for a, t in readings) + ''.join(json.dumps(r) + '\n' for r in extra))
        team = lambda a: dict(abbr=a, displayName=NAMES[a])
        json.dump({'g1': dict(event_id='g1', start=iso(KO), away='MIA', home=home, away_team=team('MIA'), home_team=team(home), venue='Highmark Stadium' if home == 'BUF' else 'Ford Field', indoor=home != 'BUF',
                              status='STATUS_SCHEDULED', neutral=neutral, season_type=st)}, open(os.path.join(self.d, 'data', 'nfl', 'schedule.json'), 'w'))
        json.dump(dict(games=season or {}, fetched=None), open(os.path.join(self.d, 'data', 'nfl', 'season.json'), 'w'))
        if os.path.exists(S.DB): os.remove(S.DB)
        c = sqlite3.connect(S.DB); c.executescript(open(os.path.join(ROOT, 'sharp', 'schema.sql')).read())
        c.execute("INSERT INTO events VALUES ('g1','nfl','nfl','2027-01-03',?,'MIA',?,'scheduled','{}')", (iso(KO), home))
        for v in ('FD', 'DK', 'Caesars', 'Pinnacle') if quotes else ():
            for side, part, ln in (('home', home, line), ('away', 'MIA', -line)):
                c.execute("INSERT INTO ticks (ts_utc,sport,league,event_id,market,mclass,participant,line,side,venue,price_american,price_decimal,implied,feed,src) VALUES (?,'nfl','nfl','g1','spread','game',?,?,?,?,-110,1.9091,0.5238,'t','t')",
                          (iso(now - dt.timedelta(minutes=5)), part, ln, side, v))
        c.commit(); c.close(); self.forget()
        out = io.StringIO()
        with mock.patch.object(S, 'NOW', now), mock.patch.object(S, 'NOW_S', iso(now)), contextlib.redirect_stdout(out): S.main()
        self.out = out.getvalue(); self.fired = json.load(open(S.FIRED)); self.view = {g['event_id']: g for g in json.load(open(S.VIEW))['games']}
        return [f for f in FI.load()]

    def test_one_home_spread_row_that_never_lapses(self):
        self.assertEqual(self.run_at(5.0, readings=[(5.2, 25.0)]), [])
        L = self.run_at(3.3); self.assertEqual(len(L), 1); r = L[0]
        self.assertEqual((r['rule_tag'], r['market'], r['side'], r['line'], r['participant'], r['stake']), ('paper:nfl_cold_home', 'spread', 'home', -3.0, 'BUF', 0.25))
        self.assertIn('Forecast 25.0F at kickoff, read 3.9 h before. Normal this week: Miami Dolphins 76F', r['note'])
        for k in (dict(readings=()), dict(readings=[(3.9, 60.0)]), dict(line=-4.5)):                   # log gone, another forecast, line moved: same bet, not lapsed
            self.assertEqual(len(self.run_at(2.0, **k)), 1); f = self.view['g1']['fills']
            self.assertEqual([(x['tag'], x['line'], bool(x.get('lapsed'))) for x in f], [('nfl_cold_home', -3.0, False)])

    def test_no_bet(self):
        for k in (dict(readings=[(3.9, 36.0), (3.4, 25.0)]), dict(readings=[(4.3, 25.0)]), dict(readings=()), dict(neutral=True), dict(st=1), dict(st=None), dict(home='DET'), dict(quotes=False)):
            self.assertEqual(self.run_at(3.3, **k), [], k)
        self.assertEqual(self.run_at(2.0, readings=()), []); self.assertIn('::warning::[cold]', self.out)      # said out loud
        self.assertEqual(self.run_at(0.8), [])                                                         # under an hour to go: shown, not a bet

    def test_playoffs_run_this_rule_only(self):
        L = self.run_at(3.3, line=8.0, st=3); self.assertEqual([r['rule_tag'] for r in L], ['paper:nfl_cold_home'])      # +8 home dog: nfl_home_dog_7510 stays out
        self.assertEqual(L[0]['line'], 8.0)

    def test_playoffs_leave_other_lanes_fills_alone(self):                                             # review r1: the exchange fade was marked lapsed
        FI.save([dict(fill_id='x1', ts_utc=iso(H(3.4)), event_id='g1', start_utc=iso(KO), market='ml', side='away', line=None, venue='Novig', price_american=-250, implied=0.71, rule_tag='paper:xch_homedog_fade', result=None, note='fade')])
        self.run_at(3.3, st=3, readings=[(3.9, 50.0)]); f = [x for x in self.view['g1']['fills'] if x['tag'] == 'xch_homedog_fade']
        self.assertEqual([bool(x.get('lapsed')) for x in f], [False])

    def test_missing_forecast_sends_one_phone_alert(self):
        sent = []
        with mock.patch.dict(os.environ, NTFY_TOPIC='t'), mock.patch('urllib.request.urlopen', lambda r, timeout=None: (sent.append(r.data.decode()), io.BytesIO())[1]):
            self.run_at(3.0, readings=()); self.assertEqual(sent, [])
            self.run_at(2.0, readings=()); self.assertEqual(len(sent), 1); self.assertIn('Miami Dolphins @ Buffalo Bills', sent[0])
            self.run_at(1.5, readings=()); self.run_at(2.0); self.assertEqual(len(sent), 1)          # once per game
            os.remove(os.path.join(self.sd, 'cold_alert.json'))
            with mock.patch.object(CH, 'normal', lambda t, d: 76.5): self.run_at(2.0, readings=()); self.assertEqual(len(sent), 1)      # a warm home could never qualify

    def test_same_bet_is_never_doubled(self):
        L = self.run_at(3.3, line=8.0); self.assertEqual([r['rule_tag'] for r in L], ['paper:nfl_home_dog_7510'])
        self.assertTrue(self.fired['g1:nfl_cold_home']['stacked']); self.assertEqual(CH.live_count(FI.load()), 0)

    def test_a_system_on_the_visitor_cancels_both(self):
        bad = {f's{i}': dict(event_id=f's{i}', start=iso(KO - dt.timedelta(days=7 * i)), season_type=2, away='MIA', home='NYJ', away_score=3.0, home_score=30.0, final=True, home_spread=-20.0, total=40.0) for i in (1, 2)}
        for k, tag in ((dict(line=-8.0), 'nfl_road_dog_7510'), (dict(line=-3.0, season=bad), 'awfuldog')):      # a paper rule and a live rule
            for p in (S.FIRED, FI.FILLS):
                if os.path.exists(p): os.remove(p)
            L = {r['rule_tag'][6:]: r for r in self.run_at(3.3, **k)}
            self.assertEqual({t: L[t].get('result') for t in (tag, 'nfl_cold_home')}, {tag: 'void', 'nfl_cold_home': 'void'})
            g = self.view['g1']; self.assertEqual(g['fills'], []); self.assertEqual({u['tag'] for u in g['untracked']}, {tag, 'nfl_cold_home'})
            self.run_at(2.2, **k); self.assertEqual(self.view['g1']['fills'], []); self.assertEqual(CH.live_count(FI.load()), 0)      # and it stays cancelled

    def test_after_the_stop_rows_are_paper(self):
        FI.save([dict(fill_id=f'o{i}', ts_utc=iso(H(900)), event_id=f'o{i}', start_utc=iso(H(800)), market='spread', side='home', rule_tag='paper:nfl_cold_home', result='L', pnl_units=-0.25, implied=0.52, venue='FD', price_american=-110) for i in range(25)])
        for h in (3.3, 2.2): self.assertEqual([r['rule_tag'] for r in self.run_at(h)[25:]], ['paper:nfl_cold_home_paper'])


@unittest.skipUnless(NODE, 'node not installed')
class ActionView(unittest.TestCase):
    def test_live_row_is_a_bet_and_paper_row_is_not(self):
        js = """const AN=require(process.argv[1]);const now=Date.parse('2027-01-03T15:00:00Z');
        const L={lanes:{live:['nfl_cold_home'],reset_from:'2026-12-10T05:00:00Z'},rows:[]};
        const row=(id,rule,cat,k)=>Object.assign({id,src:'system',cat,rule,sport:'nfl',event_id:id,game:'Miami Dolphins @ Buffalo Bills',start:'2027-01-03T18:00:00Z',market:'spread',side:'home',line:-3,venue:'FD',price:0.5238,won:null,size:0.25,tags:[],board_status:'bet',ctx:{}},k);
        const M=AN.build({BL:{rows:[row('s:1','nfl_cold_home','lean C'),row('s:2','nfl_cold_home_paper','paper P'),row('s:3','nfl_cold_home','lean C',{corr_opp:['s:9']}),row('s:4','nba_1h_under_hot_over','lean C')]},PL:L,now});
        console.log(JSON.stringify({act:M.act.systems.map(x=>[x.id,x.auto]),w:AN.laneWords('nfl_cold_home')}))"""
        p = subprocess.run([NODE, '-e', js, os.path.abspath(os.path.join(ROOT, 'portal', 'act_now.js'))], capture_output=True, text=True, timeout=60)
        o = json.loads(p.stdout or p.stderr); self.assertEqual(o['act'], [['s:1', False]]); self.assertEqual(o['w'], 'NFL cold: home team vs a visitor not used to it')


if __name__ == '__main__':
    unittest.main()
