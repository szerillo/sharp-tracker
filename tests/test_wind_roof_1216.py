"""12/16 (Duet 12.3): wind rules never play a game under a roof. sharp/roofs.py is the roof table; sharp/systems.py skips and logs roofed
games for wind1014 / wind1014_1h / wind1014_cold / cfb_wind14; sharp/bet_log.py takes past wind fills on roofed games out of the record.
Pins: the table types, unknown retractable status = skip, the per-game status file, and that the new check never skips FEWER games than
the 11/14 check (systems.roofed) on any game in the committed NFL / CFB schedules.
Run: python3 -m unittest tests.test_wind_roof_1216"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import roofs as RF


def rec(venue, indoor=False, home='X'):
    return dict(venue=venue, indoor=indoor, home=home)


class RoofTable(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); RF._STATUS.clear()

    def tearDown(self):
        self.d.cleanup(); RF._STATUS.clear()

    def status(self, sport, m):
        os.makedirs(os.path.join(self.d.name, 'data', sport), exist_ok=True)
        json.dump(m, open(os.path.join(self.d.name, 'data', sport, 'roof_status.json'), 'w')); RF._STATUS.clear()

    def test_types(self):
        self.assertEqual(RF.roof_type('nfl', rec('Lucas Oil Stadium', True), 'IND'), 'retractable')
        self.assertEqual(RF.roof_type('cfb', rec('Ford Field', True)), 'dome')
        self.assertEqual(RF.roof_type('nfl', rec('SoFi Stadium'), 'LAR'), 'canopy')
        self.assertEqual(RF.roof_type('nfl', rec('Caesars Superdome', True), 'NO'), 'dome')
        self.assertIsNone(RF.roof_type('nfl', rec('GEHA Field at Arrowhead Stadium'), 'KC'))
        self.assertEqual(RF.roof_type('cfb', rec('Some New Dome', True)), 'dome')          # ESPN indoor, not on the table
        self.assertEqual(RF.roof_type('nfl', {}, 'IND'), 'retractable')                     # no venue: the home team's roof
        self.assertEqual(RF.roof_type('nfl', {'venue': {'fullName': 'AT&T Stadium'}}, 'DAL'), 'retractable')   # dict venue

    def test_dal_at_ind_is_skipped(self):
        skip, lab, t, st = RF.wind_roof('nfl', '401873040', rec('Lucas Oil Stadium', True, 'IND'), 'IND', self.d.name)
        self.assertTrue(skip); self.assertIsNone(st); self.assertIn('unknown', lab)

    def test_status_file(self):
        self.status('nfl', {'1': 'open', '2': 'closed', '3': 'OPEN ', '4': 'maybe'}); RF.ERRORS.clear()
        r = rec('Lucas Oil Stadium', True, 'IND')
        self.assertFalse(RF.wind_roof('nfl', '1', r, 'IND', self.d.name)[0])
        self.assertTrue(RF.wind_roof('nfl', '2', r, 'IND', self.d.name)[0])
        self.assertFalse(RF.wind_roof('nfl', '3', r, 'IND', self.d.name)[0])
        self.assertTrue(RF.wind_roof('nfl', '4', r, 'IND', self.d.name)[0])               # junk status = unknown = skip
        self.assertTrue(RF.wind_roof('nfl', '1', rec('Ford Field', True, 'DET'), 'DET', self.d.name)[0])     # a fixed roof never opens
        self.assertTrue(RF.wind_roof('nfl', '1', rec('SoFi Stadium', False, 'LAR'), 'LAR', self.d.name)[0])  # nor does the canopy

    def test_bad_status_file_is_loud_and_safe(self):
        RF.ERRORS.clear()
        os.makedirs(os.path.join(self.d.name, 'data', 'nfl'), exist_ok=True)
        open(os.path.join(self.d.name, 'data', 'nfl', 'roof_status.json'), 'w').write('{"1": "open",}'); RF._STATUS.clear()
        self.assertTrue(RF.wind_roof('nfl', '1', rec('Lucas Oil Stadium', True, 'IND'), 'IND', self.d.name)[0])
        self.assertEqual(len(RF.ERRORS), 1)
        RF.ERRORS.clear(); self.status('nfl', {'1': {'status': 'open'}, ' 2': 'open', '3': 'opened', '4': 'open'})
        r = rec('Lucas Oil Stadium', True, 'IND')
        for ev in ('1', '2', ' 2', '3'): self.assertTrue(RF.wind_roof('nfl', ev, r, 'IND', self.d.name)[0])
        self.assertFalse(RF.wind_roof('nfl', '4', r, 'IND', self.d.name)[0])
        self.assertEqual(len(RF.ERRORS), 3); RF.ERRORS.clear()

    def test_duplicate_game_is_unknown(self):
        RF.ERRORS.clear()
        os.makedirs(os.path.join(self.d.name, 'data', 'nfl'), exist_ok=True)
        open(os.path.join(self.d.name, 'data', 'nfl', 'roof_status.json'), 'w').write('{"5": "closed", "5": "open", "6": "open"}'); RF._STATUS.clear()
        r = rec('Lucas Oil Stadium', True, 'IND')
        self.assertTrue(RF.wind_roof('nfl', '5', r, 'IND', self.d.name)[0])
        self.assertFalse(RF.wind_roof('nfl', '6', r, 'IND', self.d.name)[0])
        self.assertEqual(len(RF.ERRORS), 1); RF.ERRORS.clear()

    def test_open_air_not_skipped(self):
        self.assertFalse(RF.wind_roof('nfl', '9', rec('Highmark Stadium', False, 'BUF'), 'BUF', self.d.name)[0])
        self.assertFalse(RF.wind_roof('cfb', '9', rec('Kyle Field'), None, self.d.name)[0])


class RecordsFrozen(unittest.TestCase):
    """bet_log._wind_roofed: records never follow later edits of roof_status.json."""
    def test_rules(self):
        from sharp import bet_log as B
        S = {'1': rec('Lucas Oil Stadium', True, 'IND'), '2': rec('Ford Field', True, 'DET'), '3': rec('Highmark Stadium', False, 'BUF')}
        row = lambda ev, fl, sp='nfl': dict(event_id=ev, flagged=fl, sport=sp)
        self.assertTrue(B._wind_roofed(row('1', '2026-11-07T14:51:20Z'), S)[0])      # old retractable fill: out
        self.assertFalse(B._wind_roofed(row('1', '2026-12-20T14:00:00Z'), S)[0])     # new one fired only when listed open: stays
        self.assertTrue(B._wind_roofed(row('2', '2026-12-20T14:00:00Z'), S)[0])      # dome: always out
        self.assertFalse(B._wind_roofed(row('3', '2026-11-07T14:00:00Z'), S)[0])     # open air: never touched
        self.assertFalse(B._wind_roofed(row('9', '2026-11-07T14:00:00Z'), S)[0])     # game not in the schedule: unchanged


class NeverFewerSkips(unittest.TestCase):
    def test_superset_of_1114_check(self):
        try:
            from sharp import systems as SYS
        except Exception as e:      # systems.py needs its feed modules; skip, do not fail, where they are missing
            self.skipTest(f'sharp.systems not importable here: {e}')
        n = 0
        for sport in ('nfl', 'cfb'):
            p = os.path.join(ROOT, 'data', sport, 'schedule.json')
            if not os.path.exists(p): continue
            for ev, r in json.load(open(p)).items():
                home = r.get('home'); n += 1
                if SYS.roofed(sport, ev, home if sport == 'nfl' else None):
                    self.assertTrue(SYS.wind_roofed(sport, ev, home if sport == 'nfl' else None)[0], f'{sport} {ev} {RF.venue_name(r)}')
        if not n: self.skipTest('no schedules checked out')


class CardRecordMatchesBetLog(unittest.TestCase):
    """12/16 (Sean): the rule cards' "On this tracker" record drops the same roofed wind fills as the bet log (one function for both)."""
    def test_same_four_fills_drop(self):
        try:
            from sharp import systems as SYS, fills as FI
        except Exception as e:
            self.skipTest(f'sharp.systems not importable here: {e}')
        out = set()
        for f in FI.load():
            t = (f.get('rule_tag') or '')[6:]
            if t not in RF.WIND_TAGS or f.get('result') not in ('W', 'L', 'P'): continue      # graded fills (a void one is never counted)
            sp = 'cfb' if t.startswith('cfb') else 'nfl'
            if RF.record_roofed(sp, SYS.sched_rec(sp, str(f.get('event_id'))), f.get('ts_utc'))[0]: out.add((t, str(f['event_id'])))
        if not out: self.skipTest('no fills ledger checked out')
        self.assertEqual(out, {('wind1014', '401873032'), ('cfb_wind14', '401866456'), ('wind1014_1h', '401873040'), ('wind1014', '401873040')})


if __name__ == '__main__':
    unittest.main()
