"""12/30 (live sharp fills): a refused request is an error, the job always reaches its alert in time, and one outage is one alert.
Polymarket, the phone topic and the clock are stand-ins. Run: python3 -m unittest tests.test_sharp_fills_1230"""
import contextlib, gzip, io, json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.parse
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'loggers')); sys.path.insert(0, os.path.join(ROOT, 'sharp'))
import poly_sharps as PS
from sharp import audit as AU
T0 = 1798650000.0; iso = lambda t: time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(t)) + '+00'


class R(io.BytesIO):
    status = 200
    def __init__(self, d, z=False): super().__init__(gzip.compress(json.dumps(d).encode()) if z else json.dumps(d).encode()); self.headers = {'Content-Encoding': 'gzip'} if z else {}


class Fills(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.now = T0; self.slept = 0.0; self.inbox = []; self.asked = 0; self.lock = threading.Lock()
        self.acc_down = lambda w: None; self.mk_down = lambda: None; self.hang = 0; self.stat = 'moneyline'; self.fresh = False
        p = lambda n: os.path.join(self.d, n)
        self.accounts(414); json.dump({f'w{i}': int(T0 - 600) for i in range(414)}, open(p('state.json'), 'w'))
        real = time.monotonic
        for o, a, v in ((PS, 'LIST', p('list.json')), (PS, 'OUT', p('fills')), (PS, 'PROPS', p('props')), (PS, 'META', p('meta.json')), (PS, 'STATE', p('state.json')),
                        (time, 'sleep', self.sleep), (time, 'time', lambda: self.now), (time, 'monotonic', lambda: real() + self.slept / 8), (PS.urllib.request, 'urlopen', self.urlopen)):
            m = mock.patch.object(o, a, v); m.start(); self.addCleanup(m.stop)
        m = mock.patch.dict(os.environ, NTFY_TOPIC='t'); m.start(); self.addCleanup(m.stop)

    def accounts(self, n): json.dump(dict(accounts=[dict(w=f'w{i}', rank=i + 1) for i in range(n)]), open(os.path.join(self.d, 'list.json'), 'w'))
    def sleep(self, s):
        with self.lock: self.slept += s

    def urlopen(self, req, timeout=None, **k):
        u = req if isinstance(req, str) else req.full_url; q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(u).query))
        if 'ntfy.sh' in u:
            if '/json' in u: return io.BytesIO('\n'.join(json.dumps(dict(event='message', title=t, time=s)) for s, t, _ in self.inbox).encode())
            self.inbox.append((self.now, req.get_header('Title'), req.data.decode())); return R({})
        with self.lock: self.asked += 1
        if self.hang: threading.Event().wait(self.hang); raise TimeoutError
        why = self.acc_down(q.get('user')) if '/trades' in u else self.mk_down()
        if why == 'timeout': self.sleep(timeout); raise TimeoutError
        if why: raise urllib.error.HTTPError(u, why, 'no', {}, io.BytesIO(b'{}'))
        if '/trades' in u:
            c = f"c{int(self.now)}" if self.fresh else 'c1'; w = q['user']
            return R(dict(data=[dict(proxy_wallet=w, condition_id=c, timestamp=int(self.now - 60), price=0.5, size=1000, side='BUY', outcome='A', transaction_hash='t' + w + c)] if w == 'w0' else [], pagination={}))
        return R([dict(conditionId=c, sportsMarketType=self.stat, outcomes='["A", "B"]', clobTokenIds='["1", "2"]', gameStartTime=iso(self.now + 7200), events=[dict(slug='nba-a-b-2026-12-30', title='A vs. B')])
                  for _, c in urllib.parse.parse_qsl(urllib.parse.urlparse(u).query)], z=True)

    def run_job(self, keep_state=True):
        s = os.path.join(self.d, 'state.json'); before = open(s).read()
        with contextlib.redirect_stdout(io.StringIO()) as o: PS.main()
        if not keep_state: open(s, 'w').write(before)
        self.now += 300; return o.getvalue()
    def rows(self, n): p = os.path.join(self.d, n); return len(open(p).readlines()) if os.path.exists(p) else 0
    def titles(self): return [t for _, t, _ in self.inbox]
    def down(self, n=None, code=503): self.acc_down = lambda w: code if n is None or int(w[1:]) < n else None
    def up(self): self.acc_down = lambda w: None

    def test_full_outage_leaves_time_for_the_alert(self):       # reviewer A3
        for code in (403, 429, 503, 'timeout'):
            self.slept = 0; self.down(code=code); self.run_job(); self.assertLess(self.slept / 8, 150, code)

    def test_a_hanging_connection_cannot_hold_the_job(self):
        self.accounts(3); self.hang = 4; t = time.perf_counter()
        with mock.patch.object(PS, 'FETCH_S', 1, create=True): self.run_job()
        self.assertLess(time.perf_counter() - t, 6)

    def test_one_alert_per_outage_and_one_when_over(self):
        self.down(); [self.run_job() for _ in range(40)]; self.assertEqual(len(self.inbox), 1); self.assertIn('414 of 414', self.inbox[0][2])
        self.up(); [self.run_job() for _ in range(30)]; self.assertEqual(len(self.inbox), 2); self.assertNotEqual(*self.titles())

    def test_on_and_off_feed_is_one_outage(self):               # reviewer A4: this sent 12 alerts in 4 hours
        for _ in range(12):
            self.down(); [self.run_job() for _ in range(3)]; self.up(); self.run_job()
        self.assertEqual(len(self.inbox), 1); [self.run_job() for _ in range(20)]; self.assertEqual(len(self.inbox), 2)

    def test_every_other_run_bad_is_told_once(self):
        for i in range(48): (self.down if i % 2 else self.up)(); self.run_job()
        self.assertEqual(len(self.inbox), 1)

    def test_less_than_half_refused_is_told(self):              # reviewer A4: nothing was ever sent
        self.acc_down = lambda w: 403 if int(w[1:]) % 10 < 4 else None; [self.run_job() for _ in range(6)]; self.assertEqual(len(self.inbox), 1)

    def test_short_blip_is_not_told(self): self.run_job(); self.down(); self.run_job(); self.up(); [self.run_job() for _ in range(5)]; self.assertEqual(self.inbox, [])

    def test_night_runs_far_apart_need_three_bad_ones(self):    # round 2: one bad run at night opened an outage (68 of 81 real run times)
        def night(bad, gap=2400):
            (self.down if bad else self.up)(); self.now += gap - 300; self.run_job()
        [night(b) for b in (0, 1, 0, 1, 1, 0, 0)]; self.assertEqual(self.inbox, []); self.assertFalse(json.load(open(os.path.join(self.d, 'state.json')))['_health'].get('open'))
        [night(1) for _ in range(3)]; self.assertEqual(len(self.inbox), 1)

    def test_one_failed_market_lookup_is_not_an_outage(self):   # reviewer A4: "refused (1 of 1), new sharp flags are not coming in"
        self.fresh = True; self.mk_down = lambda: 503; [self.run_job() for _ in range(4)]; self.assertEqual(self.inbox, [])

    def test_market_lookups_that_keep_failing_are_told_as_that(self):
        self.fresh = True; self.mk_down = lambda: 503; [self.run_job() for _ in range(12)]
        self.assertEqual(len(self.inbox), 1); self.assertIn('market lookups', self.inbox[0][2]); self.assertNotIn('could not be read', self.inbox[0][2])

    def test_lost_state_does_not_repeat_the_alert(self):        # a later step is killed, so nothing is committed
        self.down(); [self.run_job() for _ in range(2)]; [self.run_job(keep_state=False) for _ in range(30)]; self.assertEqual(len(self.inbox), 1)
        self.up(); [self.run_job() for _ in range(16)]; self.assertEqual(len(self.inbox), 2)

    def test_refused_lookup_does_not_lose_or_repeat_fills(self):
        self.mk_down = lambda: 500; self.run_job(); self.assertEqual(self.rows('fills'), 0)
        self.mk_down = lambda: None; self.run_job(); self.assertEqual(self.rows('fills'), 1); self.run_job(); self.assertEqual(self.rows('fills'), 1)

    def test_props_are_not_written_twice(self):
        self.stat = 'points'; s = os.path.join(self.d, 'state.json'); b = open(s).read(); self.run_job(); open(s, 'w').write(b); self.run_job(); self.assertEqual(self.rows('props'), 1)

    def test_unread_accounts_go_first_next_time(self):
        self.down(); self.run_job(); st = json.load(open(os.path.join(self.d, 'state.json'))); self.assertEqual(len(st['_unread']), 414); self.assertEqual(st['w0'], int(T0 - 600))

    def test_an_account_new_to_the_list_brings_no_old_bets(self):
        json.dump(dict(accounts=[dict(w='w0', rank=1, since=int(T0))]), open(os.path.join(self.d, 'list.json'), 'w')); json.dump({}, open(os.path.join(self.d, 'state.json'), 'w'))
        self.run_job(); self.assertEqual(self.rows('fills'), 0)

    def test_audit_carries_the_outage_to_telegram(self):        # ntfy has no topic; audit.json is what the Mac's watcher reads
        os.environ.pop('NTFY_TOPIC'); R_ = os.path.join(self.d, 'root'); os.makedirs(R_ + '/data/state'); os.makedirs(R_ + '/data/polymarket')
        def check():
            open(R_ + '/data/polymarket/_sharp_state.json', 'w').write(open(os.path.join(self.d, 'state.json')).read())
            with mock.patch.multiple(AU, ROOT=R_, SD=R_ + '/data/state', OUT=R_ + '/data/state/audit.json'), contextlib.redirect_stdout(io.StringIO()): AU.main()
            return {c['name']: c for c in json.load(open(R_ + '/data/state/audit.json'))['checks']}.get('sharp accounts readable')
        self.run_job(); self.assertTrue(check()['ok']); self.down(); [self.run_job() for _ in range(4)]; c = check(); self.assertFalse(c['ok']); self.assertEqual(c['level'], 'error'); self.assertIn('414 of 414', c['detail'])
        self.up(); self.run_job(); self.assertFalse(check()['ok']); [self.run_job() for _ in range(13)]; self.assertTrue(check()['ok'])


if __name__ == '__main__': unittest.main()
