"""12/8 props outage detector (sharp/props_watchdog.py). Real-data replay of the 12/5 outage plus negative cases. No network.
Run: python3 -m unittest -v tests.test_props_watchdog"""
import datetime as dt, json, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import props_watchdog as W

UTC = dt.timezone.utc
with open(os.path.join(ROOT, 'tests', 'fixtures', 'props_outage_1205.json')) as f: FX = json.load(f)
COMMITS = [W.ts(c) for c in FX['live_commits']]; CYCLES = FX['cycles']
T = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=UTC)


def built_at(t):
    """What main's props_live.json showed at time t: the last commit of that file at or before t."""
    b = [c for c in COMMITS if c <= t]
    return b[-1].strftime('%Y-%m-%dT%H:%M:%SZ') if b else None


def ticks(a, b, every=5):
    t = a
    while t <= b: yield t; t += dt.timedelta(minutes=every)


def first_down(a, b, heartbeat=True):
    for t in ticks(a, b):
        r = W.evaluate(t, built_at(t) if heartbeat else None, [c for c in CYCLES if (c.get('start') or c.get('end') or '') <= t.strftime('%Y-%m-%dT%H:%M:%SZ')])
        if r['status'] == 'down': return t, r
    return None, None


class Replay(unittest.TestCase):
    def test_fires_within_60_min_of_the_12_4_10pm_et_failure(self):
        last_good = max(c for c in COMMITS if c < T('2026-12-05T12:00:00'))                # 2026-12-05T04:35:44Z, the last healthy pass
        onset = last_good + dt.timedelta(minutes=5)                                         # the first pass that crashed (11:40 PM ET 12/4)
        t, r = first_down(T('2026-12-04T23:30:00'), T('2026-12-05T18:00:00'))
        mins = (t - onset).total_seconds() / 60
        print(f'\n  last healthy pass {last_good:%Y-%m-%dT%H:%MZ}; first crashed pass {onset:%H:%MZ}; watchdog DOWN at {t:%Y-%m-%dT%H:%MZ} = {mins:.0f} min after onset: {r["reasons"][0]}')
        self.assertGreaterEqual(t, onset); self.assertLessEqual(mins, 60)

    def test_cycle_log_alone_also_catches_it_within_60_min_of_the_first_failed_slate_check(self):
        first_fail = min(W.ts(c['start']) for c in CYCLES if not c.get('kind') and c.get('ok') is False)
        t, r = first_down(T('2026-12-04T23:30:00'), T('2026-12-05T18:30:00'), heartbeat=False)
        mins = (t - first_fail).total_seconds() / 60
        print(f'\n  heartbeat ignored: first failed slate check {first_fail:%Y-%m-%dT%H:%MZ}; DOWN at {t:%H:%MZ} = {mins:.0f} min later: {r["reasons"][0]}')
        self.assertLessEqual(mins, 60); self.assertIn('R2', r['reasons'][0])

    def test_stays_down_through_the_outage_and_clears_after_the_fix(self):
        for s in ('2026-12-06T00:30:00', '2026-12-07T01:00:00', '2026-12-08T01:30:00'):
            self.assertEqual(W.evaluate(T(s), built_at(T(s)), CYCLES)['status'], 'down', s)
        t = T('2026-12-08T21:40:00'); self.assertEqual(W.evaluate(t, built_at(t), [c for c in CYCLES if (c.get('start') or '') <= '2026-12-08T21:40:00Z'])['status'], 'ok')


class Quiet(unittest.TestCase):
    def test_negative_real_healthy_hours_do_not_fire(self):
        n = 0
        for a, b in (('2026-12-04T23:40:00', '2026-12-05T04:35:00'), ('2026-12-08T18:45:00', '2026-12-08T21:40:00')):     # slate night before the crash; off-slate afternoon after the fix
            for t in ticks(T(a), T(b)):
                r = W.evaluate(t, built_at(t), [c for c in CYCLES if (c.get('start') or c.get('end') or '') <= t.strftime('%Y-%m-%dT%H:%M:%SZ')]); n += 1
                self.assertEqual(r['status'], 'ok', (t, r))
        print(f'\n  {n} real healthy ticks, 0 alerts')

    def test_negative_off_slate_quiet_night_does_not_fire(self):
        """Overnight: no game inside the window, the loop writes no cycle line, the idle pass refreshes props_live.json hourly at :02."""
        n = 0
        for t in ticks(T('2026-12-09T06:00:00'), T('2026-12-09T17:30:00')):                # 1 AM ET to 12:30 PM ET, across the 11 AM switch to 5-minute passes
            if t < T('2026-12-09T16:00:00'): built = (t - dt.timedelta(minutes=(t.minute - 2) % 60)).replace(second=0)
            else: built = t - dt.timedelta(minutes=t.minute % 5)
            r = W.evaluate(t, built.strftime('%Y-%m-%dT%H:%M:%SZ'), [c for c in CYCLES if c.get('ok')]); n += 1
            self.assertEqual(r['status'], 'ok', (t, r))
        print(f'\n  {n} quiet-night ticks, 0 alerts')

    def test_negative_one_failed_check_among_good_ones_is_not_an_outage(self):
        now = T('2026-12-09T00:30:00'); mk = lambda m, ok: dict(start=(now - dt.timedelta(minutes=m)).strftime('%Y-%m-%dT%H:%M:%SZ'), games_soon=3, ok=ok)
        self.assertEqual(W.evaluate(now, now.strftime('%Y-%m-%dT%H:%M:%SZ'), [mk(12, True), mk(8, False), mk(4, True)])['status'], 'ok')
        self.assertEqual(W.evaluate(now, now.strftime('%Y-%m-%dT%H:%M:%SZ'), [mk(12, False), mk(8, False), mk(4, False)])['status'], 'down')

    def test_no_odds_api_data_is_down_and_drought_only_warns(self):
        now = T('2026-12-09T02:00:00'); b = now.strftime('%Y-%m-%dT%H:%M:%SZ')
        cred = dict(kind='credits', start='2026-12-09T01:00:00Z', end='2026-12-09T01:55:00Z', checks=14, used=0)
        self.assertIn('R3', W.evaluate(now, b, [cred])['reasons'][0])
        self.assertEqual(W.evaluate(now, b, [dict(cred, used=380)])['status'], 'ok')
        good = [dict(start=(now - dt.timedelta(minutes=4 * i)).strftime('%Y-%m-%dT%H:%M:%SZ'), games_soon=2, ok=True) for i in range(1, 400)]
        r = W.evaluate(now, b, good, ['2026-12-06T23:00:00Z']); self.assertEqual(r['status'], 'warn'); self.assertIn('R4', r['reasons'][0])
        self.assertEqual(W.evaluate(now, b, good, ['2026-12-08T23:00:00Z'])['status'], 'ok')


if __name__ == '__main__':
    unittest.main()
