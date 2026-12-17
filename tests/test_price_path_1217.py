"""12/17 (Sean, signal hunt S5 / T2): price-path logging (sharp/price_path.py). Logging only: pins the marks, the dedupe, the bounds, that
a failure never raises, and that the hooks in sharp_live / systems / late_pass swallow errors.
Run: python3 -m unittest tests.test_price_path_1217"""
import datetime as dt
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import price_path as PP   # noqa: E402

NOW = dt.datetime(2026, 12, 17, 20, 0, tzinfo=dt.timezone.utc)
iso = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ')
START = iso(NOW + dt.timedelta(hours=3))

BOARD = {'built': '2026-12-17T19:58:00Z', 'board': [{'event_id': '401', 'priced_at': '2026-12-17T19:58:00Z', 'markets': [
    {'market': 'total', 'side': 'under', 'line': 220.5, 'fair': 0.51,
     'best': [{'venue': 'DK', 'cost': 0.50, 'ts': 'a'}, {'venue': 'Novig', 'cost': 0.52, 'ts': 'b'}, {'venue': 'FD', 'cost': 0.53, 'ts': 'c'}],
     'ladder': [{'venue': 'Pinnacle', 'p': 0.512, 'american': -108, 'age_min': 12}]},
    {'market': 'total', 'side': 'under', 'line': 221.5, 'fair': 0.55, 'best': [{'venue': 'FD', 'cost': 0.56}]}]}]}


def paper_row(age_min, cond='c1', **kw):
    r = dict(cond=cond, side='Under', slug='nba-x', bet='Under 220.5', mtype='total', grade='A', event_id='401', start=START,
             logged=iso(NOW - dt.timedelta(minutes=age_min)), price=0.5)
    r.update(kw); return r


def flag_row(cond='c1'):
    return dict(cond=cond, sport='nba', event_id='401', side_std='under', mtype='total', bet='Under 220.5', ask=0.49, status='live')


class Alerts(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = self.t.name

    def tearDown(self):
        self.t.cleanup()

    def rows(self):
        p = PP._path('alerts', NOW, self.d)
        return [json.loads(l) for l in open(p)] if os.path.exists(p) else []

    def test_marks(self):
        for age, mk in ((1, 0), (6, 5), (16, 15), (31, 30), (61, 60)):
            n = PP.log_alerts([paper_row(age, cond=f'c{age}')], [flag_row(f'c{age}')], {'nba': BOARD}, NOW, self.d)
            self.assertEqual(n, 1)
            self.assertEqual(self.rows()[-1]['mark'], mk)
        for age in (12.5, 26, 46, 91, 200):          # between windows / too old: nothing
            self.assertEqual(PP.log_alerts([paper_row(age, cond='z')], [flag_row('z')], {'nba': BOARD}, NOW, self.d), 0)

    def test_snapshot_content(self):
        PP.log_alerts([paper_row(6)], [flag_row()], {'nba': BOARD}, NOW, self.d)
        r = self.rows()[0]; v = r['venues']
        self.assertEqual(v['line'], 220.5)
        self.assertEqual(v['best_venue'], 'Novig')               # DK left out of best (low limits), as in sharp_live
        self.assertEqual(v['q']['DK']['cost'], 0.5)              # but still recorded
        self.assertEqual(v['pinnacle']['american'], -108)
        self.assertEqual(v['fair'], 0.51)
        self.assertEqual(r['poly_ask'], 0.49); self.assertEqual(r['age_min'], 6.0)

    def test_no_duplicate_mark(self):
        for _ in range(3): PP.log_alerts([paper_row(6)], [flag_row()], {'nba': BOARD}, NOW, self.d)
        self.assertEqual(len(self.rows()), 1)
        # a later run in the same window (8 min) is the same mark: still one
        PP.log_alerts([paper_row(8)], [flag_row()], {'nba': BOARD}, NOW, self.d)
        self.assertEqual(len(self.rows()), 1)

    def test_upgrade_uses_first_logged(self):
        p = paper_row(1, first=dict(logged=iso(NOW - dt.timedelta(minutes=16))))
        PP.log_alerts([p], [flag_row()], {'nba': BOARD}, NOW, self.d)
        self.assertEqual(self.rows()[0]['mark'], 15)

    def test_started_or_graded_skipped(self):
        self.assertEqual(PP.log_alerts([paper_row(6, start=iso(NOW - dt.timedelta(minutes=1)))], [flag_row()], {'nba': BOARD}, NOW, self.d), 0)
        self.assertEqual(PP.log_alerts([paper_row(6, result='W')], [flag_row()], {'nba': BOARD}, NOW, self.d), 0)

    def test_missing_board_still_logs_row(self):
        self.assertEqual(PP.log_alerts([paper_row(6)], [], {}, NOW, self.d), 1)
        self.assertIsNone(self.rows()[0]['venues'])

    def test_never_raises(self):
        self.assertEqual(PP.log_alerts(None, None, None, NOW, self.d), 0)
        self.assertEqual(PP.log_alerts([{'cond': 'x', 'logged': 'garbage'}, 5, None, paper_row(6, cond='ok')], [None, flag_row('ok')], {'nba': 'not a dict'}, NOW, self.d), 1)   # bad rows skipped, good row kept
        self.assertEqual(PP.log_alerts([paper_row(6)], [flag_row()], {'nba': {'board': 'oops'}}, NOW, self.d), 1)
        bad = os.path.join(self.d, 'file'); open(bad, 'w').write('x')     # directory path is a file: cannot write
        self.assertEqual(PP.log_alerts([paper_row(6, cond='q')], [flag_row('q')], {'nba': BOARD}, NOW, os.path.join(bad, 'sub')), 0)

    def test_size_cap_and_row_cap(self):
        p = PP._path('alerts', NOW, self.d); os.makedirs(self.d, exist_ok=True)
        with mock.patch.object(PP, 'MAX_BYTES', 10):
            open(p, 'w').write('{"cond":"pad","side":"x","mark":0}\n')
            self.assertEqual(PP.log_alerts([paper_row(6)], [flag_row()], {'nba': BOARD}, NOW, self.d), 0)
        os.remove(p)
        many = [paper_row(6, cond=f'm{i}') for i in range(PP.MAX_ROWS_RUN + 50)]
        self.assertEqual(PP.log_alerts(many, [], {}, NOW, self.d), PP.MAX_ROWS_RUN)

    def test_monthly_file(self):
        jan = dt.datetime(2027, 1, 1, 0, 3, tzinfo=dt.timezone.utc)
        PP.log_alerts([paper_row(0, logged=iso(jan - dt.timedelta(minutes=6)), start=iso(jan + dt.timedelta(hours=2)))], [], {}, jan, self.d)
        self.assertTrue(os.path.exists(os.path.join(self.d, 'alerts_2027-01.jsonl')))
        # the December file is still read for dedupe
        self.assertEqual(len(PP._paths('alerts', jan, self.d)), 2)


def make_db():
    c = sqlite3.connect(':memory:')
    c.execute("CREATE TABLE events(event_id TEXT, et_date TEXT, start_utc TEXT, away TEXT, home TEXT, sport TEXT)")
    c.execute("""CREATE TABLE ticks(event_id TEXT, ts_utc TEXT, venue TEXT, market TEXT, line REAL, side TEXT, implied REAL, bid REAL, ask REAL, mid REAL,
                 flags TEXT, price_american INT, "limit" REAL, participant TEXT, player_name TEXT, extra TEXT)""")
    st = iso(NOW + dt.timedelta(minutes=55))
    c.execute("INSERT INTO events VALUES ('401','2026-12-17',?,'BOS','NYK','nba')", (st,))
    c.execute("INSERT INTO events VALUES ('402','2026-12-17',?,'LAL','GSW','nba')", (iso(NOW + dt.timedelta(hours=3)),))
    T = lambda ts, v, m, l, s, imp, am, p: c.execute("INSERT INTO ticks VALUES ('401',?,?,?,?,?,?,NULL,NULL,NULL,'',?,NULL,?,NULL,NULL)", (ts, v, m, l, s, imp, am, p))
    t1, t2 = iso(NOW - dt.timedelta(minutes=30)), iso(NOW - dt.timedelta(minutes=5))
    T(t1, 'Pinnacle', 'spread', -3.5, 'home', 0.52, -108, 'NYK'); T(t1, 'Pinnacle', 'spread', 3.5, 'away', 0.50, 100, 'BOS')
    T(t2, 'Pinnacle', 'spread', -4.0, 'home', 0.51, -104, 'NYK'); T(t2, 'Pinnacle', 'spread', 4.0, 'away', 0.51, -104, 'BOS')
    T(t2, 'FD', 'spread', -3.5, 'home', 0.53, -112, 'NYK')
    return c


class SysFires(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = self.t.name
        try:
            from sharp import fair as F
        except Exception as e:
            raise unittest.SkipTest(f'sharp.fair not importable: {e}')
        self.F = F; self.c = make_db()

    def tearDown(self):
        self.t.cleanup()

    def rows(self):
        p = PP._path('sys', NOW, self.d)
        return [json.loads(l) for l in open(p)] if os.path.exists(p) else []

    def test_fire_row(self):
        eq = self.F.EventQuotes(self.c, '401')
        row = dict(fill_id='f1', rule_tag='paper:tagx', event_id='401', market='spread', line=-3.5, side='home', participant='NYK',
                   start_utc=iso(NOW + dt.timedelta(minutes=55)), venue='FD', implied=0.53)
        self.assertEqual(PP.log_sys_fire(eq, row, iso(NOW), self.d), 1)
        r = self.rows()[0]; pin = r['pinnacle']
        self.assertEqual((r['mark'], r['tag'], r['min_to_start']), ('fire', 'tagx', 55.0))
        self.assertEqual(pin['this']['american'], -108)       # Pinnacle on the fired line
        self.assertEqual(pin['other']['line'], 3.5)           # other side of that line (for a no-vig price later)
        self.assertEqual(pin['main']['line'], -4.0)           # Pinnacle's own latest line

    def test_fire_never_raises(self):
        self.assertEqual(PP.log_sys_fire(None, {}, iso(NOW), self.d), 0)
        self.assertEqual(PP.log_sys_fire(object(), dict(fill_id='x', start_utc='bad'), 'bad', self.d), 0)

    def test_t60(self):
        fired = {'401:tagx': dict(fill_id='f1', tag='tagx', market='spread', line=-3.5, side='home', ts='t'),
                 '401:tagv': dict(fill_id='f2', tag='tagv', market='spread', line=-3.5, side='home', void=True),
                 '402:tagy': dict(fill_id='f3', tag='tagy', market='spread', line=-3.5, side='home')}       # 3 h out: not yet
        self.assertEqual(PP.log_sys_t60(self.c, fired, NOW, self.d), 1)
        r = self.rows()[0]
        self.assertEqual((r['fill_id'], r['mark'], r['min_to_start']), ('f1', 't60', 55.0))
        self.assertEqual(r['pinnacle']['this']['american'], -108)
        self.assertEqual(PP.log_sys_t60(self.c, fired, NOW + dt.timedelta(minutes=10), self.d), 0)   # once per fire
        self.assertEqual(PP.log_sys_t60(self.c, fired, NOW + dt.timedelta(minutes=30), self.d), 0)   # 25 min left: outside the window

    def test_t60_does_not_touch_fired(self):
        fired = {'401:tagx': dict(fill_id='f1', tag='tagx', market='spread', line=-3.5, side='home')}
        before = json.dumps(fired, sort_keys=True)
        PP.log_sys_t60(self.c, fired, NOW, self.d)
        self.assertEqual(json.dumps(fired, sort_keys=True), before)

    def test_t60_never_raises(self):
        self.assertEqual(PP.log_sys_t60(None, {}, NOW, self.d), 0)
        self.assertEqual(PP.log_sys_t60(self.c, {'401:x': 'junk', '401:y': dict(fill_id='z')}, NOW, self.d), 1)   # missing fields -> row with no quotes


class Hooks(unittest.TestCase):
    """The callers swallow a failure in the logger (a broken logger must never stop an alert, a fill or the late pass)."""
    def test_sharp_live_hook(self):
        try:
            from sharp import sharp_live as SL
        except Exception as e:
            raise unittest.SkipTest(f'sharp_live not importable: {e}')
        with mock.patch.object(PP, 'log_alerts', side_effect=RuntimeError('boom')):
            SL.log_price_path([paper_row(6)], [flag_row()])          # no exception

    def test_hooks_present_and_wrapped(self):
        src = {f: open(os.path.join(ROOT, 'sharp', f)).read() for f in ('systems.py', 'late_pass.py', 'sharp_live.py')}
        for f, call in (('systems.py', 'PP.log_sys_fire('), ('late_pass.py', 'PP.log_sys_t60('), ('sharp_live.py', 'PP.log_alerts(')):
            s = src[f]; i = s.index(call)
            self.assertIn('try:', s[max(0, i - 400):i], f)
            self.assertIn('except Exception', s[i:i + 400], f)

    def test_no_network_in_logger(self):
        s = open(os.path.join(ROOT, 'sharp', 'price_path.py')).read()
        for bad in ('urllib', 'requests', 'http', 'socket', 'ODDS_API'):
            self.assertNotIn(bad, s.replace('https', '').replace('no network', ''), bad)


if __name__ == '__main__':
    unittest.main()
