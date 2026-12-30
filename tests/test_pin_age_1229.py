import collections, datetime as dt, importlib, io, json, os, re, shutil, subprocess, sys, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path[:0] = [ROOT, os.path.join(ROOT, 'loggers')]
from sharp import bet_log as B, pin_age as PA
from email.message import Message


def H(**k):
    m = Message()
    for a, v in k.items(): m[a.replace('_', '-')] = str(v)
    return m


class R(io.BytesIO):
    def __init__(self, body, **h): super().__init__(json.dumps(body).encode()); self.headers = H(**h)


def tape(*q):
    """q = (venue, market, side, line, t, p, age or spread)"""
    T = B.Tape('soccer', set(), []);
    for v, m, s, l, t, p, x in q: T.raw[('e', m, s, l)][v].append((t, p, None, x))
    for k in T.raw:
        for v in T.raw[k]: T.raw[k][v].sort(key=lambda z: z[0])
    return T


class Age(unittest.TestCase):
    def test_copy_age(self):
        self.assertEqual(PA.copy_age(H(Age=431, CF_Cache_Status='HIT')), 431)
        self.assertEqual(PA.copy_age(H(CF_Cache_Status='MISS')), 0)
        for h in (H(), H(CF_Cache_Status='HIT'), H(Age='x'), H(Age=-3), None): self.assertIsNone(PA.copy_age(h))

    def test_at_ts(self):
        t = dt.datetime(2026, 12, 30, tzinfo=dt.timezone.utc)
        self.assertEqual(PA.at_ts(431, t + dt.timedelta(seconds=31), t), 400); self.assertEqual(PA.at_ts(10, t + dt.timedelta(seconds=90), t), 0); self.assertIsNone(PA.at_ts(None, t, t))

    def test_old(self):
        self.assertFalse(PA.is_old(0)); self.assertFalse(PA.is_old(300)); self.assertTrue(PA.is_old(301)); self.assertTrue(PA.is_old(None))

    def test_limit_of(self):
        self.assertEqual(PA.limit_of(dict(fair_at_flag=.6)), .6); self.assertEqual(PA.limit_of(dict(fair_at_flag=.6, limit_fair=dict(p=.5))), .5)
        self.assertIsNone(PA.limit_of(dict(fair_at_flag=.6, limit_fair=dict(p=None))))


class Limit(unittest.TestCase):
    K = ('e', 'total', 'under', 2.5)
    def q(self, age, age2=None, nov=True, spread=.03):
        return tape(('Pinnacle', 'total', 'under', 2.5, 1000, .55, age), ('Pinnacle', 'total', 'over', 2.5, 1000, .50, age if age2 is None else age2), *([('Novig', 'total', 'under', 2.5, 1000, .51, spread)] if nov else []))

    def L(self, T, t): r = T.limit_fair(self.K, t); return r['p'], r['src'], r['pin_age_s'], r['novig_age_s']

    def test_fresh_keeps_pinnacle(self): self.assertEqual(self.L(self.q(100), 1100), (round(.55 / 1.05, 4), 'Pinnacle', 200, 130))

    def test_waiting_counts(self): self.assertEqual(self.L(self.q(100), 1201)[1], 'Novig mid')      # 100 s old when read, 201 s ago

    def test_old_or_unknown_uses_novig(self):
        self.assertEqual(self.L(self.q(400), 1010), (.51, 'Novig mid', 410, 40)); self.assertEqual(self.L(self.q(None), 1010), (.51, 'Novig mid', None, 40))
        self.assertEqual(self.L(self.q(10, 400), 1010)[1], 'Novig mid')      # the oldest side decides

    def test_novig_has_the_same_five_minutes(self):
        self.assertEqual(self.L(self.q(None), 1270)[:2], (.51, 'Novig mid')); self.assertEqual(self.L(self.q(None), 1271), (None, None, None, 301))
        T = tape(('Pinnacle', 'total', 'under', 2.5, 4000, .5, 302), ('Pinnacle', 'total', 'over', 2.5, 4000, .5, 302), ('Novig', 'total', 'under', 2.5, 4000 - 44 * 60, .56, .02))      # review 1's case: was .56
        self.assertEqual(self.L(T, 4000), (None, None, 302, 2670)); self.assertEqual(T.novig_pin(self.K, 4000), (.5, 'Pinnacle'))

    def test_a_flag_priced_by_novig_alone(self):
        T = tape(('Novig', 'total', 'under', 2.5, 1000, .51, .02)); self.assertEqual(self.L(T, 1010), (.51, 'Novig mid', None, 40)); self.assertEqual(self.L(T, 1000 + 924), (None, None, None, 954))
        self.assertEqual(T.novig_pin(self.K, 1924), (.51, 'Novig mid'))      # the flag's own fair price stays

    def test_no_real_novig_is_no_limit(self):
        for T in (self.q(400, nov=False), self.q(400, spread=.05), self.q(400, spread=None)): self.assertEqual(self.L(T, 1010)[:2], (None, None))

    def test_flag_price_untouched(self):
        for a in (10, 400, None): self.assertEqual(self.q(a).novig_pin(self.K, 1010), (.55 / 1.05, 'Pinnacle'))

    def test_no_fair_price_at_all(self): self.assertIsNone(tape().limit_fair(self.K, 1010))

    def test_three_way(self):
        P = [('Pinnacle', 'ml', s, None, 1000, p, a) for s, p, a in (('home', .5, 10), ('away', .3, 10), ('draw', .25, 400))]; k = ('e', 'ml', 'not_home', None)
        self.assertIsNone(tape(*P).limit_fair(k, 1010)['p']); p, s = tape(*P).novig_pin(k, 1010); self.assertAlmostEqual(p, 1 - .5 / 1.05); self.assertEqual(s, 'Pinnacle')
        self.assertEqual(tape(*P[:2]).novig_pin(k, 1010), (None, None))

    def test_past_250(self):
        r = dict(src='sharp', market='ml', price=.75, fair_at_flag=.76); self.assertFalse(B.past_250(r))
        self.assertTrue(B.past_250(dict(r, limit_fair=dict(p=None)))); self.assertFalse(B.past_250(dict(r, limit_fair=dict(p=.76))))

    def test_past_flags_untouched(self):
        s = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read(); self.assertEqual(s.count("b['limit_fair'] = "), 1)
        self.assertIn("b['flagged'] >= PINAGE.FROM and b.get('src') != 'watch'", s); self.assertRegex(PA.FROM, r'^20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
        self.assertNotIn('limit_fair', open(os.path.join(ROOT, 'sharp', 'systems.py')).read())      # which rows flag never reads it


class Loggers(unittest.TestCase):
    MU = [dict(id=1, type='matchup', startTime='2027-01-01T00:00:00Z', participants=[dict(alignment='home', name='H'), dict(alignment='away', name='A')])]
    PR = [dict(matchupId=1, period=0, status='open', type='moneyline', prices=[dict(designation='home', price=-120), dict(designation='away', price=110)], limits=[])]
    def rows(self, **h):
        with mock.patch.object(sys, 'argv', ['lines.py', '--sport', 'nba']):
            import lines as L; L = importlib.reload(L)
        M = mock.Mock(); M.teams.code = lambda x: x; M.match = lambda *a: 'e1'; M.swapped = lambda *a: False; M.orient = lambda ev, a, h: (a, h)
        def op(req, timeout=0): return R(self.MU, Age=800, CF_Cache_Status='HIT') if 'matchups' in req.full_url else R(self.PR, **h)
        with mock.patch.object(L.urllib.request, 'urlopen', op): L.pinnacle(M)
        L.tick('e1', 'ml', 'home', 'Novig', 'novig', bid=.5, ask=.52); return L.ROWS

    def test_saved_from_the_prices_page(self):
        r = self.rows(Age=200, CF_Cache_Status='HIT'); self.assertEqual(len(r), 3); self.assertTrue(all(195 <= x['age_s'] <= 200 for x in r[:2]), r); self.assertNotIn('age_s', r[2])

    def test_unknown_is_absent(self): self.assertTrue(all('age_s' not in x for x in self.rows()))

    def test_ts_stays_the_read_time(self):
        import lines as L; self.assertEqual({x['ts'] for x in self.rows(Age=200)}, {sys.modules['lines'].TS})

    def test_tennis(self):
        import tennis_lines as TL
        with mock.patch.object(TL, 'PIN_AGE', {}), mock.patch.object(TL, 'ROWS', []), mock.patch.object(TL, 'NOW', PA.utc()), mock.patch.object(TL.urllib.request, 'urlopen', lambda q, timeout=0: R([], Age=500)):
            TL.pinnacle(mock.Mock(started=lambda e: False)); TL.tick('e', 'ml', 'home', 'Pinnacle', 'pinnacle_guest', mock.Mock(started=lambda e: False), american=-110); TL.tick('e', 'ml', 'home', 'Kalshi', 'kalshi', mock.Mock(started=lambda e: False), ask=.5)
            self.assertAlmostEqual(TL.ROWS[0]['age_s'], 500, delta=3); self.assertNotIn('age_s', TL.ROWS[1])


class Page(unittest.TestCase):
    def test_js_same_rule(self):
        s = open(os.path.join(ROOT, 'index.html')).read(); fn = re.search(r'function limFair\(b\) \{.*\}\n', s).group(0); tp = re.search(r'function tennisPass\(b\) \{.*?\n\}\n', s, re.S).group(0)
        self.assertIn('r.limit_fair.p : r.fair_at_flag', open(os.path.join(ROOT, 'portal', 'act_now.js')).read())
        if not shutil.which('node'): self.skipTest('no node')
        C = [dict(price=.8, fair_at_flag=.85), dict(price=.8, fair_at_flag=.85, limit_fair=dict(p=None)), dict(price=.8, fair_at_flag=.7, limit_fair=dict(p=.82)), dict(price=.8, fair_at_flag=.7)]
        o = json.loads(subprocess.run(['node', '-e', f'{fn}{tp}console.log(JSON.stringify({json.dumps(C)}.map(tennisPass)))'], capture_output=True, text=True, check=True).stdout)
        self.assertEqual([bool(x) for x in o], [B.past_250(dict(c, src='sharp', market='ml')) for c in C])


if __name__ == '__main__': unittest.main()
