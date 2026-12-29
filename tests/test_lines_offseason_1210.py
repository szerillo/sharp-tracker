"""12/10: loggers/lines.py skips venue calls for a league with no upcoming ESPN event (WNBA in December). Pinnacle answered the offseason
WNBA job's runner with 401/403, which the board audit read as 'Pinnacle data stale' although every in-season job was fine."""
import os, sys, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'loggers'))
_argv = sys.argv; sys.argv = ['lines.py', '--sport', 'wnba']
try:
    import lines as L
finally:
    sys.argv = _argv

NOW = dt.datetime(2026, 12, 10, 17, 0, tzinfo=dt.timezone.utc)


class Offseason(unittest.TestCase):
    def test_empty_schedule_skips(self):
        self.assertFalse(L.has_upcoming({}, NOW))

    def test_only_old_events_skips(self):
        self.assertFalse(L.has_upcoming({'1': dict(start='2026-10-20T23:00Z')}, NOW))

    def test_event_in_window_runs(self):
        self.assertTrue(L.has_upcoming({'1': dict(start='2026-10-20T23:00Z'), '2': dict(start='2026-12-11T00:00Z')}, NOW))

    def test_game_in_progress_runs(self):
        self.assertTrue(L.has_upcoming({'1': dict(start='2026-12-10T08:00Z')}, NOW))

    def test_unparseable_start_fails_open(self):
        self.assertTrue(L.has_upcoming({'1': dict(start='not a date')}, NOW))
        self.assertTrue(L.has_upcoming({'1': dict(start=None)}, NOW))

    def test_main_skips_before_any_venue_call(self):
        src = open(os.path.join(ROOT, 'loggers', 'lines.py')).read()
        i, j = src.index('if not has_upcoming(sched)'), src.index("for name, fn in (('pinnacle', pinnacle)")
        self.assertLess(i, j)


if __name__ == '__main__':
    unittest.main()
