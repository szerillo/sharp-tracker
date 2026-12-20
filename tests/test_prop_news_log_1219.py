"""12/19 (Sean): prop news log (sharp/prop_news_log.py) + review (sharp/prop_news_review.py). LOGGING ONLY.
No network: every fetch goes through a fake. Pins: report parsing, flag records, the 30-minute flag window, append-only + once per key,
post-game records, the time budget, and that NO exception ever leaves run() or the props_live hook.
Run: python3 -m unittest tests.test_prop_news_log_1219"""
import datetime as dt, io, json, os, sys, tempfile, unittest, urllib.error
from contextlib import redirect_stdout
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import prop_news_log as P
from sharp import prop_news_review as RV

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 20, 0, 10, tzinfo=UTC)          # 7:10 PM ET Dec 19
REPORT_TXT = """Injury Report: 12/19/26 07:00 PM
GameDate GameTime Matchup Team PlayerName CurrentStatus Reason
12/19/2026 08:10(ET) LAL@DEN LosAngelesLakers James,LeBron Questionable Injury/Illness-LeftFoot
Reaves,Austin Out Injury/Illness-Calf
DenverNuggets Murray,Jamal Doubtful Injury/Illness-Hamstring
Braun,Christian Probable Injury/Illness-Ankle
12/19/2026 10:00(ET) SAC@GS SacramentoKings NOT YET SUBMITTED
Page1of1"""
ESPN_INJ = {'injuries': [
    {'displayName': 'Los Angeles Lakers', 'injuries': [
        {'status': 'Day-To-Day', 'shortComment': 'James is questionable and would be on a minutes restriction if he plays.', 'longComment': '',
         'date': '2026-12-19T22:00Z', 'athlete': {'displayName': 'LeBron James'}},
        {'status': 'Out', 'shortComment': 'Reaves will miss Friday.', 'longComment': '', 'date': '2026-12-19T20:00Z', 'athlete': {'displayName': 'Austin Reaves'}}]},
    {'displayName': 'Denver Nuggets', 'injuries': []}]}
ROTO = open(os.path.join(ROOT, 'tests', 'fixtures', 'rotowire_nhl_lineups_1219.html')).read()
NHL_BOX = {'header': {'competitions': [{'status': {'type': {'completed': True}}}]},
           'boxscore': {'players': [
               {'team': {'displayName': 'Ottawa Senators'}, 'statistics': [{'name': 'goalies', 'labels': ['GA', 'SA', 'TOI'], 'athletes': [
                   {'athlete': {'displayName': 'Linus Ullmark'}, 'stats': ['2', '30', '60:00']}]}]},
               {'team': {'displayName': 'Chicago Blackhawks'}, 'statistics': [{'name': 'goalies', 'labels': ['GA', 'SA', 'TOI'], 'athletes': [
                   {'athlete': {'displayName': 'Spencer Knight'}, 'stats': ['3', '25', '40:00']},
                   {'athlete': {'displayName': 'Drew Commesso'}, 'stats': ['0', '8', '20:00']}]}]}]}}


def fake_fetch(calls=None, pdf_ok=True):
    def f(url, binary=False):
        if calls is not None: calls.append(url)
        if 'Injury-Report_' in url:
            if '2026-12-19_07_00PM' in url and pdf_ok: return b'%PDF fake'
            raise urllib.error.HTTPError(url, 404, 'nf', None, None)
        if url.endswith('/basketball/nba/injuries'): return json.dumps(ESPN_INJ)
        if '/roster' in url: return json.dumps({'athletes': []})
        if 'rotowire' in url: return ROTO
        if '/hockey/nhl/summary' in url: return json.dumps(NHL_BOX)
        raise AssertionError('unexpected url ' + url)
    return f


def root_with(rows_by_file):
    d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data', 'state'))
    for fn, rows in rows_by_file.items():
        with open(os.path.join(d, 'data', 'state', fn), 'w') as f:
            for r in rows: f.write(json.dumps(r) + '\n')
    return d


NBA_ROW = dict(key='pl:x|player_threes|LeBron James|1.5|under', lane='nba_threes_under_gap', sport='nba', game='Los Angeles Lakers @ Denver Nuggets',
               start='2026-12-20T01:10:00Z', market='player_threes', player='LeBron James', line=1.5, side='under', price=1.9,
               espn='401', flagged='2026-12-20T00:05:00Z')
NHL_ROW = dict(key='pl:y|player_total_saves|Linus Ullmark|25.5|under', lane='nhl_saves_under_gap', sport='nhl',
               game='Ottawa Senators @ Chicago Blackhawks', start='2026-12-20T01:00:00Z', market='player_total_saves', player='Linus Ullmark',
               line=25.5, side='under', price=1.95, espn='402', flagged='2026-12-20T00:06:00Z')


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with redirect_stdout(buf): r = fn(*a, **k)
    return r, buf.getvalue()


class ReportParse(unittest.TestCase):
    def test_parse_rows_header_and_not_submitted(self):
        r = P.parse_report_text(REPORT_TXT)
        self.assertEqual(r['hdr'], '2026-12-19T19:00:00')
        self.assertIn(['2026-12-19', 'LAL', 'lebronjames', 'Questionable', 'James,LeBron'], r['rows'])
        self.assertIn(['2026-12-19', 'DEN', 'jamalmurray', 'Doubtful', 'Murray,Jamal'], r['rows'])
        self.assertEqual(r['notsub'], [['2026-12-19', 'SAC']])

    def test_labels_and_slots(self):
        t = dt.datetime(2026, 12, 19, 19, 7)
        self.assertEqual(P.report_label(dt.datetime(2026, 12, 19, 19, 0)), '2026-12-19_07_00PM')
        self.assertEqual([P.report_label(x) for x in P.report_slots(t, 3)], ['2026-12-19_07_00PM', '2026-12-19_06_45PM', '2026-12-19_06_30PM'])
        self.assertEqual(len(P.report_slots(dt.datetime(2026, 12, 19, 0, 20))), 2)      # never crosses into the previous ET day

    def test_team_names(self):
        for n, a in (('Los Angeles Clippers', 'LAC'), ('LA Clippers', 'LAC'), ('Philadelphia 76ers', 'PHI'), ('Golden State Warriors', 'GS'), ('Utah Jazz', 'UTAH')):
            self.assertEqual(P.full_abbr(n), a)

    def test_minutes_tag(self):
        self.assertTrue(P.min_tag('He will be on a minutes restriction'))
        self.assertTrue(P.min_tag('', 'expected to play limited minutes'))
        self.assertFalse(P.min_tag('Will play Friday', None))

    def test_rotowire_parse(self):
        g = P.parse_roto_goalies(ROTO)
        self.assertEqual(g[0]['away'], 'Senators'); self.assertEqual(g[0]['away_g'], ('Linus Ullmark', 'Expected'))
        self.assertEqual(g[0]['home_g'], ('Drew Commesso', 'Expected'))


class Logging(unittest.TestCase):
    def setUp(self):
        self.cache = tempfile.mkdtemp()
        self.p = mock.patch.object(P, 'parse_pdf_bytes', lambda b: P.parse_report_text(REPORT_TXT)); self.p.start()

    def tearDown(self): self.p.stop()

    def run_(self, root, now=NOW, calls=None, **k):
        return quiet(P.run, now, root=root, fetch=fake_fetch(calls, **k), cache=self.cache, budget_s=20)[0]

    def log(self, root): return P.load(os.path.join(root, 'data', 'state', 'prop_news_log.jsonl'))

    def test_nba_flag_record(self):
        d = root_with({'props_paper_lanes.jsonl': [NBA_ROW]})
        self.assertEqual(self.run_(d), 1)
        x = self.log(d)[0]
        self.assertEqual((x['kind'], x['own_status'], x['team'], x['report'], x['report_time_et']),
                         ('nba_flag', 'Questionable', 'LAL', '2026-12-19_07_00PM', '2026-12-19T19:00:00'))
        self.assertEqual(x['teammates'], [dict(name='Reaves,Austin', status='Out')]); self.assertEqual(x['teammates_out'], 1)
        self.assertEqual(x['opp_out'], ['Murray,Jamal'])
        self.assertTrue(x['min_tag']); self.assertIn('minutes restriction', x['espn_own']['short'])
        self.assertEqual(x['fetched'], '2026-12-20T00:10:00Z'); self.assertEqual(x['lag_min'], 5.0)

    def test_nhl_flag_record_and_result(self):
        d = root_with({'props_paper_lanes.jsonl': [NHL_ROW]})
        self.assertEqual(self.run_(d), 1)
        x = self.log(d)[0]
        self.assertEqual((x['away_goalie'], x['away_goalie_status'], x['home_goalie'], x['home_goalie_status']),
                         ('Linus Ullmark', 'Expected', 'Drew Commesso', 'Expected'))
        later = NOW + dt.timedelta(hours=5)
        self.assertEqual(self.run_(d, later), 1)
        r = self.log(d)[1]
        self.assertEqual(r['kind'], 'nhl_result'); self.assertEqual(r['teams']['Chicago Blackhawks']['starter'], 'Spencer Knight')
        self.assertEqual(self.run_(d, later + dt.timedelta(hours=1)), 0)          # once per game

    def test_nba_final_after_game(self):
        d = root_with({'props_paper_lanes.jsonl': [NBA_ROW]})
        self.run_(d)
        # final look = latest report printed <= tip - 15 (tip 8:10 PM ET -> 7:55 PM): the fake has only the 7:00 PM file
        self.assertEqual(self.run_(d, NOW + dt.timedelta(hours=5)), 1)
        f = self.log(d)[1]
        self.assertEqual((f['kind'], f['report'], f['flagged_players']['LeBron James']), ('nba_final', '2026-12-19_07_00PM', 'Questionable'))

    def test_once_per_key_and_append_only(self):
        d = root_with({'props_paper_lanes.jsonl': [NBA_ROW], 'props_paper_1217.jsonl': [dict(NBA_ROW, key='p17:other', lane='nba_ast_under_b2b')]})
        path = os.path.join(d, 'data', 'state', 'prop_news_log.jsonl')
        open(path, 'w').write('{"kind": "old", "keep": true}\n')
        self.assertEqual(self.run_(d), 2)
        self.assertEqual(self.run_(d, NOW + dt.timedelta(minutes=4)), 0)
        L = self.log(d)
        self.assertEqual(L[0], {'kind': 'old', 'keep': True}); self.assertEqual(len(L), 3)

    def test_bad_start_row_does_not_end_the_pass(self):
        bad = dict(NBA_ROW, key='k_bad', start='not a time')                 # review r2: one bad row is skipped, the rest still log
        d = root_with({'props_paper_lanes.jsonl': [bad, NBA_ROW]})
        self.assertEqual(self.run_(d), 1)

    def test_only_fresh_flags(self):
        old = dict(NBA_ROW, flagged='2026-12-19T23:30:00Z')                  # 40 minutes before NOW: not a flag-time look
        started = dict(NBA_ROW, key='k2', start='2026-12-20T00:00:00Z')      # game already started
        d = root_with({'props_paper_lanes.jsonl': [old, started, dict(NBA_ROW, sport='nfl', key='k3')]})
        self.assertEqual(self.run_(d), 0)

    def test_no_report_still_logs_espn(self):
        d = root_with({'props_paper_lanes.jsonl': [NBA_ROW]})
        self.run_(d, pdf_ok=False)
        x = self.log(d)[0]
        self.assertIn('report_error', x); self.assertIsNone(x.get('own_status')); self.assertEqual(x['team'], 'LAL')
        self.assertTrue(x['min_tag'])

    def test_missing_pdfplumber_is_a_note(self):
        self.p.stop()
        with mock.patch.object(P, 'parse_pdf_bytes', side_effect=ImportError('no pdfplumber')):
            d = root_with({'props_paper_lanes.jsonl': [NBA_ROW]})
            self.run_(d)
        self.p.start()
        self.assertEqual(self.log(d)[0]['report_error'], 'pdfplumber not installed')

    def test_no_odds_api_calls(self):
        calls = []
        d = root_with({'props_paper_lanes.jsonl': [NBA_ROW, NHL_ROW]})
        self.run_(d, calls=calls); self.run_(d, NOW + dt.timedelta(hours=5), calls=calls)
        self.assertTrue(calls); self.assertFalse([u for u in calls if 'odds-api' in u])


class ReviewFixes(unittest.TestCase):
    def test_espn_injuries_keyed_by_abbr(self):
        inj = {'injuries': [{'displayName': 'LA Clippers', 'injuries': [{'status': 'Out', 'shortComment': 'x', 'athlete': {'displayName': 'Kawhi Leonard'}}]}]}
        ctx = P.Ctx(NOW, 5, fetch=lambda u, b=False: json.dumps(inj), cache=tempfile.mkdtemp())
        self.assertEqual(list(P.espn_injuries(ctx)), ['LAC'])

    def test_final_with_no_report_is_retried_then_kept(self):
        with mock.patch.object(P, 'parse_pdf_bytes', side_effect=ImportError('x')):
            d = root_with({'props_paper_lanes.jsonl': [NBA_ROW], 'prop_news_log.jsonl': [
                dict(kind='nba_flag', key=NBA_ROW['key'], sport='nba', espn='401', game=NBA_ROW['game'], start=NBA_ROW['start'], player='LeBron James')]})
            f = fake_fetch()
            n1, _ = quiet(P.run, NOW + dt.timedelta(hours=5), root=d, fetch=f, cache=tempfile.mkdtemp(), budget_s=5)
            n2, _ = quiet(P.run, NOW + dt.timedelta(days=2, hours=2), root=d, fetch=f, cache=tempfile.mkdtemp(), budget_s=5)
        self.assertEqual((n1, n2), (0, 1))

    def test_atomic_write(self):
        d = tempfile.mkdtemp(); fp = os.path.join(d, 'a')
        P._atomic_write(fp, b'abc'); self.assertEqual(open(fp, 'rb').read(), b'abc'); self.assertEqual(os.listdir(d), ['a'])


class NeverRaises(unittest.TestCase):
    def test_run_swallows_every_failure(self):
        d = root_with({'props_paper_lanes.jsonl': [NBA_ROW, NHL_ROW]})
        def boom(url, binary=False): raise RuntimeError('network on fire')
        n, out = quiet(P.run, NOW, root=d, fetch=boom, cache=tempfile.mkdtemp(), budget_s=5)
        self.assertIsInstance(n, int)
        with mock.patch.object(P, '_pass', side_effect=ValueError('bug')):
            n, out = quiet(P.run, NOW, root=d, cache=tempfile.mkdtemp(), budget_s=5)
        self.assertEqual(n, 0); self.assertIn('pass error', out)
        with mock.patch.object(P, 'Ctx', side_effect=MemoryError('x')):
            n, out = quiet(P.run, NOW, root=d, budget_s=5)
        self.assertEqual(n, 0); self.assertIn('failed', out)
        n, out = quiet(P.run, NOW, root='/nonexistent/dir', fetch=boom, budget_s=5)      # unwritable log
        self.assertEqual(n, 0)

    def test_budget_bounds_a_hung_fetch(self):
        import time
        d = root_with({'props_paper_lanes.jsonl': [NBA_ROW]})
        def slow(url, binary=False): time.sleep(30); return None
        t0 = time.monotonic()
        # simulate the pass still running at the deadline: join returns after 0.3 s while the fetch sleeps 30 s
        with mock.patch.object(P.threading.Thread, 'join', lambda self, timeout=None: time.sleep(0.3)):
            n, out = quiet(P.run, NOW, root=d, fetch=slow, cache=tempfile.mkdtemp(), budget_s=8)
        self.assertLess(time.monotonic() - t0, 5); self.assertEqual(n, 0); self.assertIn('over budget', out)

    def test_loop_calls_news_after_push_and_swallows(self):
        """props_loop runs the news log AFTER each check's push (the board reaches main first), any exception (even SystemExit) is
        swallowed, the checks keep their 2-minute rhythm, and the news records get one last push at the end."""
        from sharp import props_loop as PL
        sys.path.insert(0, os.path.join(ROOT, 'tests')); from test_props_loop import Clock, root_with as loop_root, T0
        d = loop_root(['2026-12-04T23:50Z']); c = Clock(T0); events = []
        def run_props(): events.append('props'); c.t += dt.timedelta(seconds=20); return True
        def push(m): events.append('push:' + m.split()[1]); return True
        n = [0]
        budgets = []
        def news(budget):
            budgets.append(budget); n[0] += 1; events.append('news'); c.t += dt.timedelta(seconds=30)
            if n[0] == 1: raise SystemExit('news blew up')
            if n[0] == 2: raise RuntimeError('again')
            return 1
        out = io.StringIO()
        with redirect_stdout(out):
            cyc = PL.loop(run_props, push, now_fn=c.now, sleep_fn=c.sleep, every=120, minutes=10, lookahead=65, root=d, after_fn=news)
        self.assertEqual(events[:3], ['props', 'push:2026-12-04T23:00:20Z', 'news'])     # push before news
        self.assertEqual(len(cyc), 5); self.assertTrue(all(x['ok'] for x in cyc))
        self.assertEqual(events[-1].split(':')[0], 'push')                                 # final push of news records
        self.assertIn('prop news log failed', out.getvalue())
        self.assertTrue(all(b <= 30 for b in budgets))
        # check start t0 -> props 20 s -> news gets at most (120 - 20) - 10 = 30 s, so the next check stays on its 2-minute clock
        self.assertEqual(PL.after_push(None), 0)
        self.assertEqual(PL.after_push(lambda b: (_ for _ in ()).throw(KeyboardInterrupt())), 0)
        got = []
        self.assertEqual(PL.after_push(lambda b: got.append(b) or 3, left_s=12), 0); self.assertEqual(got, [])   # too little time: skipped
        PL.after_push(lambda b: got.append(b), left_s=25); self.assertEqual(got, [15])                          # budget = left - 10

    def test_slow_props_and_news_never_push_the_next_check_late(self):
        from sharp import props_loop as PL
        sys.path.insert(0, os.path.join(ROOT, 'tests')); from test_props_loop import Clock, root_with as loop_root, T0
        d = loop_root(['2026-12-04T23:50Z']); c = Clock(T0); runs = []
        def run_props(): runs.append(c.now()); c.t += dt.timedelta(seconds=100); return True     # slow props_live: 100 of 120 s
        def news(budget): c.t += dt.timedelta(seconds=budget); return 0                          # news uses its whole budget
        with redirect_stdout(io.StringIO()):
            PL.loop(run_props, lambda m: True, now_fn=c.now, sleep_fn=c.sleep, every=120, minutes=10, lookahead=65, root=d, after_fn=news)
        self.assertEqual({(b - a).total_seconds() for a, b in zip(runs, runs[1:])}, {120.0})

    def test_props_live_untouched(self):
        self.assertNotIn('prop_news', open(os.path.join(ROOT, 'sharp', 'props_live.py')).read())

    def test_loop_pushes_the_log(self):
        from sharp import props_loop
        self.assertIn('data/state/prop_news_log.jsonl', props_loop.FILES)
        y = open(os.path.join(ROOT, '.github', 'workflows', 'props.yml')).read()
        self.assertIn('/data/state/prop_news_log.jsonl', y)
        i = y.index('pip install -q pdfplumber'); self.assertIn('|| true) &', y[i:i + 80])          # background install, never blocks
        self.assertLess(i, y.index('python3 sharp/props_loop.py'))


class Review(unittest.TestCase):
    def test_gate_bar(self):
        self.assertTrue(RV.gate_verdict((60, -15.0), (500, 3.0))[0])
        self.assertFalse(RV.gate_verdict((60, -12.0), (500, -5.0))[0])       # worse than -10% but only 7 points below the rest
        self.assertFalse(RV.gate_verdict((60, -9.0), (500, 5.0))[0])         # 14 below but not worse than -10%
        self.assertFalse(RV.gate_verdict((0, None), (5, 1.0))[0])

    def test_review_runs_on_a_log(self):
        g1 = dict(NBA_ROW, won=0); g2 = dict(NHL_ROW, won=1)
        d = root_with({'props_paper_lanes.jsonl': [g1, g2], 'prop_news_log.jsonl': [
            dict(kind='nba_flag', key=NBA_ROW['key'], lane='nba_threes_under_gap', player='LeBron James', espn='401', own_status='Questionable', teammates_out=1, min_tag=True),
            dict(kind='nhl_flag', key=NHL_ROW['key'], lane='nhl_saves_under_gap', market='player_total_saves', player='Linus Ullmark', espn='402',
                 away_goalie='Linus Ullmark', away_goalie_status='Expected', home_goalie='Drew Commesso', home_goalie_status='Expected'),
            dict(kind='nhl_result', espn='402', teams={'A': dict(starter='Linus Ullmark'), 'B': dict(starter='Spencer Knight')})]})
        with mock.patch.object(RV, 'live_lanes', lambda: {'nba_threes_under_gap', 'nhl_saves_under_gap'}):
            lines, _ = quiet(RV.main, [], root=d, today='2026-12-20')
        txt = '\n'.join(lines)
        self.assertIn('Questionable at flag: 1 bets, ROI -100.0%', txt)
        self.assertIn('not yet (1/60', txt); self.assertIn('too early', txt)
        self.assertIn('saves: own goalie status Expected: 1 bets, ROI +95.0%', txt)
        self.assertIn('a projected goalie did not start: 1 bets', txt)
        lines, _ = quiet(RV.main, [], root=d, today='2027-02-13')
        self.assertIn('Review due: YES', '\n'.join(lines))


if __name__ == '__main__':
    unittest.main()
