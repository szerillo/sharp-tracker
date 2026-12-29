"""12/18 (Sean: "NFL rain live at 0.25u yeah"): NFL rain-forecast under lane (sharp/rain_under.py, systems.py hook, lane_tiers LIVE_1218).
History check (workspace research/nfl/rain_under_1218/scripts/lane_replay.py) reproduces the report's 44 games of 2025-26 exactly; these
tests pin the rule's edges with synthetic MOS rows."""
import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from sharp import rain_under as RU

KO = dt.datetime(2026, 12, 27, 18, 0, tzinfo=dt.timezone.utc)      # 1 PM ET kickoff -> pinned run 06Z (12 h before)


def run(rt, p06=60, tmp=50, typ='R', p06_at='2026-12-27 18:00:00', extra=()):
    """A MOS run: 3-hourly forecast hours 12Z..03Z, p06 on the 6-hourly marks (ending 18Z / 00Z)."""
    rows = []
    for ft in ('2026-12-27 12:00:00', '2026-12-27 15:00:00', '2026-12-27 18:00:00', '2026-12-27 21:00:00', '2026-12-28 00:00:00', '2026-12-28 03:00:00'):
        rows.append(dict(runtime=rt, ftime=ft, p06=str(p06) if ft == p06_at else '0', tmp=str(tmp), typ=typ))
    return rows + [dict(r, runtime=rt) for r in extra]


class Rule(unittest.TestCase):
    def test_target_run(self):
        self.assertEqual(RU.target_run(KO), dt.datetime(2026, 12, 27, 6, tzinfo=dt.timezone.utc))
        self.assertEqual(RU.target_run(dt.datetime(2026, 12, 28, 1, 20, tzinfo=dt.timezone.utc)), dt.datetime(2026, 12, 27, 12, tzinfo=dt.timezone.utc))

    def test_fires_at_50(self):
        r = RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=50, p06_at='2026-12-28 00:00:00')}, KO, ['KBUF'])
        self.assertEqual(r['status'], 'fire'); self.assertEqual(r['pop'], 50.0); self.assertEqual(r['lead_h'], 12.0)

    def test_49_no(self):
        self.assertEqual(RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=49, p06_at='2026-12-28 00:00:00')}, KO, ['KBUF'])['status'], 'no')

    def test_window_uses_period_overlapping_game(self):
        # p06 ending 00Z covers 18Z-00Z (overlaps the game) -> counts; p06 ending 18Z covers 12Z-18Z, ends at kickoff -> does not count
        self.assertEqual(RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=80, p06_at='2026-12-28 00:00:00')}, KO, ['KBUF'])['status'], 'fire')
        r = RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=80, p06_at='2026-12-27 18:00:00')}, KO, ['KBUF'])
        self.assertEqual(r['status'], 'no', r)

    def test_cold_and_snow_skip(self):
        self.assertEqual(RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=90, p06_at='2026-12-28 00:00:00', tmp=34)}, KO, ['KBUF'])['status'], 'no')
        self.assertEqual(RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=90, p06_at='2026-12-28 00:00:00', typ='S')}, KO, ['KBUF'])['status'], 'no')
        self.assertEqual(RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=90, p06_at='2026-12-28 00:00:00', typ='Z')}, KO, ['KBUF'])['status'], 'no')
        self.assertEqual(RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=90, p06_at='2026-12-28 00:00:00', tmp=35)}, KO, ['KBUF'])['status'], 'fire')

    def test_pinned_run_waits_and_ignores_later_runs(self):
        older = run('2026-12-27 00:00:00', p06=90, p06_at='2026-12-28 00:00:00')
        self.assertEqual(RU.evaluate({'KBUF': older}, KO, ['KBUF'])['status'], 'wait')                          # 06Z not in yet
        self.assertEqual(RU.evaluate({'KBUF': older}, KO, ['KBUF'], require_target=False)['status'], 'fire')
        later = run('2026-12-27 12:00:00', p06=0)                                                               # 12Z is < 10 h out: ignored
        pinned = run('2026-12-27 06:00:00', p06=70, p06_at='2026-12-28 00:00:00')
        r = RU.evaluate({'KBUF': older + pinned + later}, KO, ['KBUF'])
        self.assertEqual((r['status'], r['run']), ('fire', '2026-12-27 06:00:00'))

    def test_fallback_station(self):
        r = RU.evaluate({'KAGC': [], 'KPIT': run('2026-12-27 06:00:00', p06=60, p06_at='2026-12-28 00:00:00')}, KO, ['KAGC', 'KPIT'])
        self.assertEqual((r['status'], r['station']), ('fire', 'KPIT'))
        self.assertEqual(RU.evaluate({}, KO, ['KAGC'])['status'], 'no_data')

    def test_why_has_full_names(self):
        r = RU.evaluate({'KBUF': run('2026-12-27 06:00:00', p06=70, p06_at='2026-12-28 00:00:00')}, KO, ['KBUF'])
        w = RU.why_text(r, 'Chicago Bears', 'Buffalo Bills')
        self.assertIn('Chicago Bears @ Buffalo Bills', w); self.assertIn('70%', w); self.assertIn('0.25u', w)

    def test_stop_after_40(self):
        fired = {f'{i}:nfl_rain_under': dict(tag='nfl_rain_under', fill_id=f'f{i}') for i in range(39)}
        self.assertEqual(RU.tag_for(fired, 'new'), RU.LIVE_TAG)
        fired['39:nfl_rain_under'] = dict(tag='nfl_rain_under', fill_id='f39')
        self.assertEqual(RU.tag_for(fired, 'new'), RU.PAPER_TAG)
        self.assertEqual(RU.tag_for(fired, '5'), RU.LIVE_TAG)                           # a game already bet live keeps its tag
        fired['0:nfl_rain_under']['void'] = True; fired['1:nfl_rain_under'] = dict(tag='nfl_rain_under', stacked=True)
        self.assertEqual(RU.tag_for(fired, 'new'), RU.LIVE_TAG)                         # voided / stacked rows don't count

    def test_trigger_reads_log(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'mos.jsonl')
            with open(p, 'w') as f:
                f.write(json.dumps(dict(espn_id='401', home='BUF', station='KBUF', runtime='2026-12-27 06:00:00',
                                        rows=[{k: v for k, v in r.items() if k != 'runtime'} for r in run('2026-12-27 06:00:00', p06=65, p06_at='2026-12-28 00:00:00')])) + '\n')
            now = KO - dt.timedelta(hours=5)
            tag, why = RU.trigger(p, '401', KO, now, 'Chicago Bears', 'Buffalo Bills', {})
            self.assertEqual(tag, 'nfl_rain_under'); self.assertIn('Buffalo Bills', why)
            self.assertIsNone(RU.trigger(p, '402', KO, now, 'A', 'B', {}))


class Wiring(unittest.TestCase):
    def test_lane_live_and_paper(self):
        from sharp import lane_tiers as LT
        self.assertIn('nfl_rain_under', LT.LIVE_LANES); self.assertNotIn('nfl_rain_under_paper', LT.LIVE_LANES)

    def test_systems_registry_and_priority(self):
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sharp', 'systems.py')).read()
        self.assertIn("RULES[RU.LIVE_TAG] = dict(market='total', side='under', stake=0.25)", src)
        self.assertIn("EVIDENCE[RU.LIVE_TAG] = dict(tier='B'", src)
        self.assertIn("EVIDENCE[RU.PAPER_TAG] = dict(tier='P'", src)
        # rain is LAST in the NFL priority order, so a total under already taken (wind1014 etc.) stacks it: one bet per game (12/28: cold home, a side, follows it)
        self.assertIn("'nfl_road_dog_7510', 'nfl_fade_fav_bye', RU.LIVE_TAG, RU.PAPER_TAG) + CH.TAGS if t in trig]", src)
        # only for open-air / roof-open games: the hook sits in the not-roofed branch, right after the wind triggers
        i = src.index('trig.update(nfl_wind_triggers('); j = src.index('RU.trigger(MOS, ev, st, NOW, an_, hn_, fired)')
        self.assertLess(i, j); self.assertLess(j - i, 400)
        self.assertIn("a rain fill already made never lapses", src)          # review 2.2

    def test_logger_window_covers_late_periods(self):                      # review 2.1: periods ending up to ko + 9h15m
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'loggers', 'nfl', 'mos.py')).read()
        self.assertIn("dt.timedelta(hours=10)]", src)


if __name__ == '__main__':
    unittest.main()
