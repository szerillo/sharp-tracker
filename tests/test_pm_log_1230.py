"""12/30: Polymarket prices are logged again, with the fee, where no board, best price, fair price, flag, close or bet limit can read them, until
PM_PRICES_LIVE is turned on. Run: python3 -m unittest tests.test_pm_log_1230"""
import contextlib, datetime as dt, glob, gzip, io, json, os, re, subprocess, sys, tempfile, unittest, urllib.error, urllib.parse
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'loggers'))
from sharp import constants as C, fair as F
with mock.patch.object(sys, 'argv', ['lines.py', '--sport', 'nba']): import lines as LN
import polymarket as PMK
NOW = dt.datetime.now(dt.timezone.utc); START = (NOW + dt.timedelta(hours=5)).replace(microsecond=0); JAN = '2027-01-05T00:00:00Z'
switch = lambda on: mock.patch.dict(getattr(C, 'PM_PRICES_LIVE', {}), value=on)


class R(io.BytesIO):
    status = 200
    def __init__(self, d, z=False): super().__init__(gzip.compress(json.dumps(d).encode()) if z else json.dumps(d).encode()); self.headers = {'Content-Encoding': 'gzip'} if z else {}


def site(refuse=False):
    m = lambda c, t, line, q: dict(conditionId=c, id=c, sportsMarketType=t, line=line, question=q, outcomes='["Rockets", "Lakers"]' if t != 'totals' else '["Over", "Under"]', clobTokenIds=json.dumps([c + '1', c + '2']),
                                   outcomePrices='["0.5", "0.5"]', gameStartTime=START.strftime('%Y-%m-%d %H:%M:%S') + '+00', volume='90000')
    ev = dict(slug='nba-hou-lal-x', title='Rockets vs. Lakers', endDate=START.strftime('%Y-%m-%dT%H:%M:%SZ'), markets=[m('a', 'moneyline', None, 'Rockets vs. Lakers'), m('b', 'totals', 220.5, 'O/U')])
    def urlopen(req, *a, **k):
        u = req.full_url; q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(u).query)); z = 'gzip' in (req.get_header('Accept-encoding') or '')
        if 'gamma' in u:
            if refuse or (int(q.get('limit', 20)) > 50 and not z): raise urllib.error.HTTPError(u, 406, 'gzip_required', {}, io.BytesIO(b''))
            E = [ev] if q['tag_slug'] == 'nba' and not q.get('offset', '0').strip('0') else []; return R(dict(events=E) if 'keyset' in u else E, z)
        if u.endswith('/books'): return R([dict(asset_id=t['token_id'], bids=[dict(price='0.48', size='2000')], asks=[dict(price='0.50', size='2000')], last_trade_price='0.49') for t in json.loads(req.data)])
        return R(dict(data=[], pagination={}))
    return urlopen


class Log(unittest.TestCase):
    def lines(self, refuse=False, spent=False):
        """One pass of the real lines.main() with only Polymarket answering -> folder of data/nba."""
        d = os.path.join(tempfile.mkdtemp(), 'data', 'nba'); os.makedirs(d + '/ticks')
        t = lambda n: dict(displayName=n, shortDisplayName=n.split()[-1], name=n.split()[-1], abbr={'H': 'HOU', 'L': 'LAL'}[n[0]])
        sched = {'1': dict(event_id='1', start=START.strftime('%Y-%m-%dT%H:%MZ'), away='HOU', home='LAL', away_team=t('Houston Rockets'), home_team=t('Los Angeles Lakers'), status='STATUS_SCHEDULED')}
        json.dump(sched, open(d + '/schedule.json', 'w')); off = lambda M: 0; used = []
        for k in ('ROWS', 'LIVE', 'PMLOG'): getattr(LN, k, []).clear()
        with mock.patch.multiple(LN, OUT=d, TD=d + '/ticks', espn_schedule=lambda: sched, pinnacle=off, kalshi=off, action_network=off, novig=lambda M: used.append(1) or 0, over_budget=lambda: spent and bool(used)), \
             mock.patch('urllib.request.urlopen', site(refuse)), mock.patch('time.sleep'), contextlib.redirect_stdout(io.StringIO()) as o: LN.main()
        return d, o.getvalue()
    def read(self, d, sub): return [json.loads(l) for f in glob.glob(f'{d}/{sub}/**/*.gz', recursive=True) for l in gzip.open(f, 'rt')]
    def snap(self, refuse=False, before=None):
        d = tempfile.mkdtemp(); s = os.path.join(d, '_status.json')
        if before: json.dump(before, open(s, 'w'))
        with mock.patch.multiple(PMK, OUT=d, STATE=d + '/_last_trade.json', META=d + '/_markets.json', STATUS=s, create=True), mock.patch('urllib.request.urlopen', site(refuse)), mock.patch('time.sleep'), contextlib.redirect_stdout(io.StringIO()) as o:
            try: PMK.main(); rc = 0
            except SystemExit as e: rc = e.code
        return d, rc, o.getvalue()

    def test_lines_rows_are_logged_apart_with_the_fee(self):       # reviewer B1, B2
        d, _ = self.lines(); self.assertEqual([r for r in self.read(d, 'ticks') if r['venue'] == 'Polymarket'], [])
        pm = self.read(d, 'ticks_pm'); self.assertEqual(len(pm), 4); x = pm[0]['extra']
        self.assertAlmostEqual(x['cost'], 0.5 + C.exch_fee('Polymarket', 0.5, pm[0]['ts']), 4); self.assertAlmostEqual(x['fee_gross'], 0.0695 * 0.25, 4); self.assertEqual((x['depth3'], x['ask_depth3']), (960.0, 1000.0))

    def test_logged_even_when_the_job_has_used_its_time(self):       # NFL and college runs use all 420 seconds, and Polymarket comes last
        d, o = self.lines(spent=True); self.assertEqual(len(self.read(d, 'ticks_pm')), 4); self.assertNotIn('::error::', o)

    def test_switch_puts_them_back_on_the_board_tape(self):
        with switch(True): d, _ = self.lines()
        self.assertEqual(len([r for r in self.read(d, 'ticks') if r['venue'] == 'Polymarket']), 4); self.assertFalse(os.path.exists(d + '/ticks_pm'))

    def test_snapshot_goes_to_the_log_folder(self):
        self.assertTrue(os.path.normpath(PMK.OUT).endswith(os.path.join('data', 'polymarket', 'log')))
        d, rc, _ = self.snap(); r = self.read(os.path.dirname(d), os.path.basename(d)); self.assertEqual((rc, len(r)), (0, 2)); self.assertGreater(r[0]['sides']['Rockets']['cost'], 0.5)

    def test_refusal_is_reported_and_saves_no_empty_file(self):
        d, rc, o = self.snap(True, dict(ok_at='2026-12-01T00:00:00Z')); self.assertEqual((rc, glob.glob(d + '/**/*.gz', recursive=True)), (1, [])); self.assertIn('::error::', o); self.assertEqual(json.load(open(d + '/_status.json'))['ok_at'], '2026-12-01T00:00:00Z')
        d, o = self.lines(True); self.assertIn('::error::', o); self.assertFalse(os.path.exists(d + '/ticks_pm'))

    def test_nothing_reads_the_log_folders(self):
        ok = {'loggers/pm_log.py', 'loggers/lines.py', 'loggers/polymarket.py', 'sharp/audit.py'}; hits = set()
        for base in ('sharp', 'loggers', 'portal', 'tools'):
            for p, _, fs in os.walk(os.path.join(ROOT, base)):
                for f in fs:
                    if f.endswith(('.py', '.js', '.mjs', '.html', '.sh')) and re.search(r"ticks_pm|polymarket/log|'polymarket', 'log'", open(os.path.join(p, f), errors='ignore').read()): hits.add(os.path.relpath(os.path.join(p, f), ROOT))
        self.assertLessEqual(hits, ok); self.assertNotRegex(open(os.path.join(ROOT, 'index.html')).read(), 'ticks_pm|polymarket/log')

    def test_price_database_and_big_money_do_not_see_them(self):
        from sharp import build_db as BD, flow_live as FL
        d, _ = self.lines(); root = os.path.dirname(os.path.dirname(d)); seen = []; L = os.path.join(root, 'data', 'polymarket', 'log', f'{NOW:%Y-%m-%d}'); os.makedirs(L)
        with gzip.open(os.path.join(L, 'x.jsonl.gz'), 'wt') as f: f.write(json.dumps(dict(league='MLB', type='moneyline', sides={'a': {}}, event='mlb-cle-tb-2026-12-30', start='2026-12-30 23:00:00+00', ts=1)) + '\n')
        with mock.patch.object(BD, 'ROOT', root), mock.patch.object(BD, 'T', mock.Mock(conn=None, add=lambda *a, **k: seen.append(a))): BD.load_sport('nba'); n = BD.load_polymarket()
        self.assertEqual((seen, n), ([], 0)); self.assertEqual(FL.recent(os.path.join(root, 'data', 'polymarket')), [])

    def quotes(self, **q):
        E = mock.Mock(sport='nba'); mk = lambda v, a, fl: (JAN, v, 'ml', None, 'home', a, a - .02, a, a - .01, fl, -100, None, 'LAL', None, None)
        E.idx = {(v, 'ml', None, 'home', 'LAL'): [mk(v, *x)] for v, x in q.items()}; E.latest = lambda v, m, l, s, t, age, p: E.idx[(v, m, l, s, p)][0]
        return [(r['venue'], round(r['cost'], 4)) for r in F.best_price(E, 'ml', None, 'home', JAN, 'LAL')]

    def test_best_price_counts_the_fee_once_on(self):               # reviewer B1: 50.0 beat Novig at 51.25; the real cost is 51.74
        nov = 0.5049
        with switch(True): r = self.quotes(Polymarket=(0.50, None), Novig=(nov, None)); self.assertEqual(r[0][0], 'Novig'); self.assertEqual(dict(r)['Polymarket'], 0.5174)

    def test_weak_quotes_cannot_win_once_on(self):                  # reviewer B3
        for fl in ('wide', 'open,oneside'):
            with switch(True): self.assertEqual([v for v, _ in self.quotes(Polymarket=(0.40, fl), Novig=(0.5, None))], ['Novig'])

    def test_switch_is_off(self): self.assertIs(C.PM_PRICES_LIVE['value'], False)

    def test_loaders_start_on_their_own(self):                      # reviewer B4
        for a in (['-c', "import sys; sys.argv=['lines.py','--sport','nba']; sys.path.insert(0,'loggers'); import lines"], ['-c', "import sys; sys.path.insert(0,'loggers'); import polymarket"]):
            self.assertEqual(subprocess.run([sys.executable] + a, cwd=ROOT, capture_output=True).returncode, 0)

    def test_the_job_checks_out_the_state_it_continues(self): self.assertIn("'/data/polymarket/log/_*.json'", open(os.path.join(ROOT, '.github/workflows/prices.yml')).read())

    def test_log_stays_small(self):                                 # all markets came to 1.25 MB a run, 60 MB a day; 80 MB stops every price push
        ev = dict(slug='g'); M = [(ev, dict(sportsMarketType=t, outcomePrices=f'["{p}", "0"]', line=p), {}) for t in ('spreads', 'totals', 'points') for p in (.1, .3, .45, .5, .6, .9)] + [(ev, dict(sportsMarketType='moneyline', outcomePrices='["0.9", "0.1"]'), {})]
        K = PMK.PM.main_lines(M); self.assertEqual(len(K), 7); self.assertEqual({x[1]['line'] for x in K if x[1]['sportsMarketType'] == 'totals'}, {.45, .5, .6})
        a, b = (PMK.PM.run_file(tempfile.mkdtemp(), '2026-12-30', NOW + dt.timedelta(minutes=m)) for m in (0, 20)); self.assertNotEqual(os.path.basename(a), os.path.basename(b))


if __name__ == '__main__': unittest.main()
