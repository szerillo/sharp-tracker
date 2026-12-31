"""12/30: the monthly account-list rebuild only proposes. It never writes the list in use, a refusal or a thin answer (too few games next to our own
schedules) stops it loudly with nothing saved. A local server stands in for Polymarket.
Run: python3 -m unittest tests.test_account_list_1230"""
import contextlib, datetime as dt, glob, gzip, http.server, io, json, os, re, shutil, sys, tempfile, threading, time, unittest, urllib.parse
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'loggers'))
import polydata, polymarket_history as PH, gamma
import sharp.poly_agg as PA, sharp.flow_volume as V
NOW = time.time(); DAYS = 20
day = lambda k: dt.datetime.fromtimestamp(NOW - k * 86400, dt.timezone.utc).replace(hour=20, minute=0, second=0)
SINCE = day(DAYS).strftime('%Y-%m-%d'); TAG = {'nfl': 'nfl', 'nba': 'nba', 'nhl': 'nhl', 'cfb': 'cfb', 'ncaa-basketball': 'cbb', 'epl': 'epl'}


def event(lg, k, j, n=6):
    s = f"{lg}-aa{j}-bb{j}-{day(k):%Y-%m-%d}"
    return dict(id=s, slug=s, startDate=f"{day(k + 9):%Y-%m-%dT%H:%M:%SZ}", endDate=f"{day(k):%Y-%m-%dT%H:%M:%SZ}",
                markets=[dict(conditionId=f"{s}-{i}", sportsMarketType='moneyline', volume='50000', outcomes='["A", "B"]', outcomePrices='["1", "0"]', gameStartTime=f"{day(k):%Y-%m-%d %H:%M:%S}+00") for i in range(n)])


class Poly(http.server.BaseHTTPRequestHandler):
    ev = {}; refuse_all = bad_trades = empty_first = False
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); C = Poly; z = 'gzip' in (self.headers.get('Accept-Encoding') or '')
        if u.path.startswith('/events'):
            lim = int(q.get('limit', 20))
            if C.refuse_all or (lim > 50 and not z): return self.out(406, dict(error='gzip_required'))
            k = q.get('order', 'endDate'); E = sorted(C.ev.get(q['tag_slug'], []), key=lambda e: e[k], reverse=q.get('ascending') != 'true')
            if 'end_date_min' in q: E = [e for e in E if e['endDate'] >= q['end_date_min']]
            if u.path.endswith('keyset'):
                if C.empty_first and 'after_cursor' not in q: return self.out(200, dict(events=[], next_cursor='0'))
                o = int(q.get('after_cursor') or 0); P = E[o:o + lim]; return self.out(200, dict(events=P, **({'next_cursor': str(o + lim)} if len(P) == lim else {})))
            o = int(q.get('offset') or 0); return self.out(200, E[o:o + lim])
        if C.bad_trades: return self.out(403, {})
        c = q['condition']; t = time.mktime(time.strptime(re.search(r'\d{4}-\d\d-\d\d', c).group(0), '%Y-%m-%d')) - 86400 * 2
        return self.out(200, dict(data=[dict(proxy_wallet=('old0', 'new0', 'zz')[i % 3], condition_id=c, timestamp=t + i, price=0.5, size=1000, side='BUY', outcome='AB'[i % 2], transaction_hash=f't{i}') for i in range(8)], pagination={}))
    def out(self, code, d):
        b = json.dumps(d).encode(); z = code == 200 and 'gzip' in (self.headers.get('Accept-Encoding') or ''); b = gzip.compress(b) if z else b; self.send_response(code)
        if z: self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass


class Base(unittest.TestCase):
    def setUp(self):
        self.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Poly); threading.Thread(target=self.srv.serve_forever, daemon=True).start(); base = f'http://127.0.0.1:{self.srv.server_address[1]}'
        self.d = tempfile.mkdtemp(); p = lambda *x: os.path.join(self.d, *x); os.makedirs(p('trades'))
        Poly.ev = {t: [event(lg, k, j) for k in range(1, DAYS) for j in range(2)] for t, lg in TAG.items()}; Poly.refuse_all = Poly.bad_trades = Poly.empty_first = False
        for sp in ('nfl', 'nba', 'nhl', 'cfb', 'cbb', 'mlb', 'wnba', 'soccer'): os.makedirs(p('data', sp))
        for t, lg in TAG.items(): self.schedule('soccer' if lg == 'epl' else lg, [(k, j) for k in range(1, DAYS) for j in range(2)], lg if lg == 'epl' else None)
        for sp in ('mlb', 'wnba'): json.dump({}, open(p('data', sp, 'schedule.json'), 'w'))
        self.lst, self.agg = p('list.json'), p('agg.json.gz')
        for o, a, v in ((PH, 'G', base), (PH, 'OUT', self.d), (V, 'PH', self.d), (polydata, 'BASE', base), (gamma, 'BASE', base), (PA, 'AGG', self.agg), (PA, 'LIST', self.lst), (PA, 'P_AGG', p('p.json.gz')), (PA, 'P_LIST', p('p.json')), (PA, 'REPORT', p('r.md')), (PA, 'ROOT', self.d)):
            m = mock.patch.object(o, a, v, create=True); m.start(); self.addCleanup(m.stop)
        m = mock.patch('time.sleep'); m.start(); self.addCleanup(m.stop); self.addCleanup(self.srv.server_close); self.addCleanup(self.srv.shutdown)
        W = {f'old{i}': [300.0 - i, 30, 15, 1.0] for i in range(250)}; json.dump(dict(w=W, done={}, through=SINCE, ws={}), gzip.open(self.agg, 'wt'))
        json.dump(dict(built='2026-11-02T00:00:00Z', history_through=SINCE, scored=250, accounts=[dict(w=f'old{i}', rank=i + 1, clv=round(10 - i / 30, 2), fills=30, games=15, sport_top50=[]) for i in range(200)], specialists=[]), open(self.lst, 'w'))
        self.before = self.files()
    def schedule(self, sp, G, sub=None): json.dump({f'{k}-{j}': dict(event_id=f'{k}-{j}', start=f'{day(k):%Y-%m-%dT%H:%MZ}', completed=True, status='STATUS_FINAL', league=sub) for k, j in G}, open(os.path.join(self.d, 'data', sp, 'schedule.json'), 'w'))
    def files(self): return open(self.lst, 'rb').read(), open(self.agg, 'rb').read()
    def run_it(self):          # the workflow's own command: --propose now, --update in the reviewed version
        with contextlib.redirect_stdout(io.StringIO()) as o: (getattr(PA, 'propose', None) or PA.update)()
        return o.getvalue()
    def stopped(self, words):
        with self.assertRaises(Exception) as c: self.run_it()
        self.assertIn(words, str(c.exception)); self.assertEqual(self.files(), self.before); self.assertFalse(os.path.exists(PA.P_LIST))
    def proposal(self): return json.load(open(PA.P_LIST)), json.load(gzip.open(PA.P_AGG, 'rt')), open(PA.REPORT).read()


class Propose(Base):
    def test_a_good_month_only_proposes(self):                     # reviewer A1
        self.run_it(); self.assertEqual(self.files(), self.before); L, A, R = self.proposal()
        self.assertEqual(len(A['done']), len(TAG) * (DAYS - 1) * 2 * 6); self.assertIn('PROPOSAL, not in use', R); self.assertIn('| NBA | 36 | 36 | 228 | ok |', R)

    def test_one_of_38_nba_games_stops_it(self):                   # reviewer A2
        full = Poly.ev['nba']; Poly.ev['nba'] = full[5:6]; self.stopped('NBA: 1 of 36')
        Poly.ev['nba'] = full; self.run_it(); self.assertEqual(sum(c.startswith('nba-') for c in self.proposal()[1]['done']), 38 * 6)

    def test_an_empty_soccer_league_stops_it(self): Poly.ev['epl'] = []; self.stopped('Premier League: 0 of 36')

    def test_an_empty_page_with_a_cursor_is_not_the_end(self): Poly.empty_first = True; self.run_it(); self.assertEqual(sum(c.startswith('nba-') for c in self.proposal()[1]['done']), 38 * 6)

    def test_nfl_night_games_dated_the_next_day_are_not_missing(self):
        r, bad, short = PA.compare_games({**{l: {} for l in PA.LEAGUES}, 'nfl': {'2026-11-05': 1, '2026-11-08': 13, '2026-11-15': 5}}, {'nfl': {'2026-11-06': 1, '2026-11-08': 12, '2026-11-09': 1, '2026-11-15': 5}}, '2026-11-01', '2026-11-20'); self.assertEqual((bad, short), ([], {}))

    def test_missing_days_are_read_again_after_a_switch(self):     # reviewer A2: the covered date moved on and the games never came back
        full = Poly.ev['nba']; hole = {f'{day(k):%Y-%m-%d}' for k in (15,)}; Poly.ev['nba'] = [e for e in full if e['slug'][-10:] not in hole]; self.run_it(); _, A, _ = self.proposal()
        self.assertEqual(set(A['short']['nba']), hole); self.assertGreater(A['through'], max(hole))
        os.replace(PA.P_AGG, self.agg); Poly.ev['nba'] = full; self.run_it(); _, A, _ = self.proposal(); self.assertEqual(sum(c.startswith('nba-') for c in A['done']), 38 * 6); self.assertNotIn('nba', A['short'])

    def test_refusals_stop_it(self): Poly.refuse_all = True; self.stopped('406'); Poly.refuse_all = False; Poly.bad_trades = True; self.stopped('could not be read')

    def test_unread_markets_wait_for_the_next_run(self):
        real = PH.trades_for; bad = f"nba-aa0-bb0-{day(3):%Y-%m-%d}-0"
        def some(c):
            if c == bad: raise gamma.Refused(c)
            return real(c)
        with mock.patch.object(PH, 'trades_for', some): self.run_it()
        A = self.proposal()[1]; self.assertEqual([c['cond'] for c in A['missed']], [bad]); self.assertNotIn(bad, A['done'])
        os.replace(PA.P_AGG, self.agg); self.run_it(); A = self.proposal()[1]; self.assertEqual(A['missed'], []); self.assertIn(bad, A['done'])

    def test_low_overlap_is_a_line_in_the_report_not_a_switch(self):
        A = json.load(gzip.open(self.agg, 'rt')); A['w'].update({f'new{i}': [9000.0 - i, 30, 15, 1.0] for i in range(150)}); json.dump(A, gzip.open(self.agg, 'wt')); self.before = self.files()
        self.run_it(); R = self.proposal()[2]; self.assertEqual(self.files(), self.before); self.assertRegex(R, r'Old accounts still on the list \| [45]\d of 200 \| .* \| MISSED')

    def test_the_rebuild_cannot_write_the_list_in_use(self):
        src = ''.join(open(os.path.join(ROOT, 'sharp', f)).read() for f in ('poly_agg.py', 'poly_rescore.py')); self.assertEqual(re.findall(r'put\((?:LIST|AGG),|os\.replace\([^,]+, (?:LIST|AGG)\)|save\(A, AGG\)', src), [])
        self.assertNotIn("'poly_sharps_list.json'), 'w'", src); y = open(os.path.join(ROOT, '.github/workflows/poly_rescore.yml')).read()
        self.assertIn('--propose', y); self.assertNotIn('poly_switch', y.split('jobs:')[1]); add = re.search(r'git add (.+?) &&', y).group(1).split(); self.assertEqual(len(add), 3); self.assertFalse({'data/state/poly_sharps_list.json', 'data/research/poly_agg.json.gz'} & set(add))


class Flags(unittest.TestCase):
    L = staticmethod(lambda *a: dict(accounts=[dict(w=w, rank=r, sport_top50=s) for w, r, s in a]))
    def test_same_rule_as_the_live_flags(self):
        g = lambda slug, *F: (slug, 'ml', 0, ['A', 'B'], [(i, w, f) for i, (w, f) in enumerate(F)]); T = [g('epl-1', ('a', True)), g('epl-2', ('b', True)), g('epl-3', ('b', True), ('c', True)), g('nba-1', ('a', True)), g('nba-2', ('a', True), ('b', True)), g('nhl-1', ('b', False), ('a', True)), g('ufc-1', ('a', True)), g('lal-1', ('a', True))]
        old = self.L(('a', 1, ['soccer']), ('b', 100, []), ('c', 120, [])); O = PA.flags(T, old); self.assertEqual({k[0]: v for k, v in O.items()}, {'epl-1': 'soccer A', 'epl-3': 'soccer B', 'nba-1': 'nba watch', 'nba-2': 'nba B'})
        c = PA.flag_change(T, old, self.L(('b', 2, []), ('c', 120, [])), 0); self.assertEqual((c['old'], c['same'], c['gone'], c['added'], c['regraded']), (4, 1, 2, 2, 1)); self.assertEqual(c['lanes']['soccer A'], [1, 0, 1, 0])


class History(Base):
    def test_refused_catalog_keeps_the_old_file(self):
        p = os.path.join(self.d, 'catalog.jsonl'); open(p, 'w').write('old\n'); Poly.refuse_all = True
        with self.assertRaises(Exception), contextlib.redirect_stdout(io.StringIO()): PH.catalog()
        self.assertEqual(open(p).read(), 'old\n')
    def test_refused_trades_leave_no_empty_file(self):
        Poly.bad_trades = True
        with self.assertRaises(Exception): PH.trades_for('c-2026-12-01')
        self.assertEqual(os.listdir(os.path.join(self.d, 'trades')), [])


if __name__ == '__main__': unittest.main()
