"""12/4: the props fast path (sharp/props_loop.py). Fake clock, fake props_live, no network or git.
Run: python3 -m unittest tests.test_props_loop"""
import datetime as dt, json, os, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import props_loop as PL

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 4, 23, 0, tzinfo=UTC)


class Clock:
    def __init__(self, t): self.t = t
    def now(self): return self.t
    def sleep(self, s): self.t += dt.timedelta(seconds=s)


def root_with(starts):
    d = tempfile.mkdtemp()
    for sp in ('nba', 'nhl', 'nfl'): os.makedirs(os.path.join(d, 'data', sp))
    os.makedirs(os.path.join(d, 'data', 'state'))
    json.dump({str(i): dict(start=s) for i, s in enumerate(starts)}, open(os.path.join(d, 'data', 'nhl', 'schedule.json'), 'w'))
    json.dump(dict(rows=[]), open(os.path.join(d, 'data', 'state', 'props_live.json'), 'w'))
    return d


class PropsLoop(unittest.TestCase):
    def test_games_soon_reads_espn_start_format(self):
        d = root_with(['2026-12-04T23:40Z', '2026-12-05T02:10Z', '2026-12-04T22:50Z'])
        self.assertEqual(PL.games_soon(T0, 65, d), 1)          # 23:40 is inside 65 min; 02:10 is not; 22:50 already started

    def test_runs_every_two_minutes_and_pushes_only_on_change_or_heartbeat(self):
        d = root_with(['2026-12-04T23:50Z']); c = Clock(T0); runs = []; pushes = []
        def run_props():
            runs.append(c.now())
            k = len(runs)
            rows = [dict(key='barkov-sog')] if k >= 4 else []          # a new prop row appears on the 4th check
            json.dump(dict(rows=rows), open(os.path.join(d, 'data', 'state', 'props_live.json'), 'w'))
            c.t += dt.timedelta(seconds=20)                             # props_live takes 20 s
            return True
        cyc = PL.loop(run_props, lambda m: pushes.append(c.now()) or True, now_fn=c.now, sleep_fn=c.sleep, every=120, minutes=30, lookahead=65, root=d)
        gaps = {(b - a).total_seconds() for a, b in zip(runs, runs[1:])}
        self.assertEqual(gaps, {120.0})                                 # one check every 2 minutes, on the clock
        self.assertEqual(len(runs), 15)
        new = [x for x in cyc if x['new_rows']]
        self.assertEqual(len(new), 1); self.assertIsNotNone(new[0]['pushed'])          # pushed in the same cycle it was flagged
        flag_to_push = (PL.parse(new[0]['pushed']) - PL.parse(new[0]['start'])).total_seconds()
        self.assertLessEqual(flag_to_push, 30)
        self.assertEqual(len(pushes), 4)                                # first pass, the new row, two 10-minute heartbeats
        lines = open(os.path.join(d, 'data', 'state', 'props_cycle.jsonl')).read().splitlines()
        self.assertEqual(len(lines), 15)

    def test_stops_when_the_slate_is_over_and_idle_pass_spends_no_window(self):
        d = root_with(['2026-12-05T06:00Z']); c = Clock(T0); runs = []
        cyc = PL.loop(lambda: runs.append(1) or True, lambda m: True, now_fn=c.now, sleep_fn=c.sleep, every=120, minutes=55, lookahead=65, root=d)
        self.assertEqual(len(runs), 1); self.assertTrue(cyc[0]['idle'])  # one idle pass (grading, heartbeat), then exit

    def test_last_game_starts_mid_loop(self):
        d = root_with(['2026-12-04T23:10Z']); c = Clock(T0); runs = []
        PL.loop(lambda: runs.append(c.now()) or True, lambda m: True, now_fn=c.now, sleep_fn=c.sleep, every=120, minutes=55, lookahead=65, root=d)
        self.assertEqual(len(runs), 5)                                  # 23:00 .. 23:08, then the only game has started

    # 12/19 (Sean): 2-minute checks while a game is in its first ~15 minutes of the 1-hour props window
    def test_fast_when_a_game_is_50_minutes_out(self):
        d = root_with(['2026-12-04T23:50Z']); c = Clock(T0); runs = []
        cyc = PL.loop(lambda: runs.append(c.now()) or True, lambda m: True, now_fn=c.now, sleep_fn=c.sleep, every=240, minutes=30,
                      lookahead=65, root=d, fast_every=120)
        self.assertEqual(runs[1] - runs[0], dt.timedelta(seconds=120))          # 50 min out: fast
        self.assertEqual(cyc[0]['every'], 120)
        gaps = [(b - a).total_seconds() for a, b in zip(runs, runs[1:])]
        self.assertEqual(gaps[:3], [120.0, 120.0, 120.0])                        # 50, 48, 46 min out
        self.assertEqual(set(gaps[3:]), {240.0})                                 # 44 min out and closer: normal 4 minutes

    def test_normal_when_no_game_in_fast_window(self):
        d = root_with(['2026-12-04T23:30Z', '2026-12-05T00:20Z']); c = Clock(T0); runs = []   # 30 and 80 min out
        PL.loop(lambda: runs.append(c.now()) or True, lambda m: True, now_fn=c.now, sleep_fn=c.sleep, every=240, minutes=12,
                lookahead=65, root=d, fast_every=120)
        self.assertEqual({(b - a).total_seconds() for a, b in zip(runs, runs[1:])}, {240.0})

    def test_fast_window_edges_and_sports(self):
        d = root_with(['2026-12-04T23:45Z']); self.assertFalse(PL.fast_due(T0, d))     # exactly 45 min: out
        d = root_with(['2026-12-04T23:46Z']); self.assertTrue(PL.fast_due(T0, d))
        d = root_with(['2026-12-05T00:01Z']); self.assertTrue(PL.fast_due(T0, d))      # 61 min: in
        d = root_with(['2026-12-05T00:02Z']); self.assertFalse(PL.fast_due(T0, d))
        d = root_with([]); os.makedirs(os.path.join(d, 'data', 'mlb'))
        json.dump({'1': dict(start='2026-12-04T23:50Z')}, open(os.path.join(d, 'data', 'mlb', 'schedule.json'), 'w'))
        self.assertFalse(PL.fast_due(T0, d))                                     # MLB (paper lane only) never triggers fast

    def test_credit_guard_and_disable(self):
        self.assertTrue(PL.fast_allowed({}, 1_316_000)); self.assertTrue(PL.fast_allowed({}, None))
        self.assertFalse(PL.fast_allowed({}, 199_999)); self.assertTrue(PL.fast_allowed({}, 200_000))
        self.assertFalse(PL.fast_allowed({'PROPS_FAST': '0'}, 1_316_000))
        d = root_with(['2026-12-04T23:50Z']); c = Clock(T0); runs = []          # guard tripped -> main passes fast_every=None
        PL.loop(lambda: runs.append(c.now()) or True, lambda m: True, now_fn=c.now, sleep_fn=c.sleep, every=240, minutes=12,
                lookahead=65, root=d, fast_every=None)
        self.assertEqual({(b - a).total_seconds() for a, b in zip(runs, runs[1:])}, {240.0})

    def test_workflows(self):
        y = open(os.path.join(ROOT, '.github', 'workflows', 'props.yml')).read()
        self.assertIn('python3 sharp/props_loop.py', y); self.assertIn('/data/state/props_paper.jsonl', y)
        s = open(os.path.join(ROOT, '.github', 'workflows', 'signals.yml')).read()
        self.assertNotIn('python3 sharp/props_live.py', s)              # one writer of the props files
        self.assertIn('fire props.yml', open(os.path.join(ROOT, '.github', 'workflows', 'pulse.yml')).read())


if __name__ == '__main__':
    unittest.main()
