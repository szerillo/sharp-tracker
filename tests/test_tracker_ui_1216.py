"""12/16 (Sean via Kirk, tracker-ui-1216): system and sharp rows had no sport and showed "? @ ?" because the board job's sparse checkout
left out the schedule files, and sharp/bet_log.py quietly built every row without them. These tests pin the fix:
  - schedules() refuses to build (exit code 3) when a sport's schedule file is missing or no events load; on main it returned {} quietly
  - with schedules present, the NE @ KC row (event 401873139) gets sport nfl and game "NE @ KC"
  - the Action check: tools/export_action_logged.py keeps only queue rows with logged exactly true, a pick id, no expert tail, and an
    order; bet_log marks only placed rows (and their board rows) whose order joins to one of those
Run: python3 -m unittest tests.test_tracker_ui_1216"""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from sharp import bet_log as B

NE_KC = {'401873139': dict(away='NE', home='KC', start_utc='2026-12-22T01:15Z')}


class Schedules(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self._root = B.ROOT; B.ROOT = self.d

    def tearDown(self):
        B.ROOT = self._root; shutil.rmtree(self.d)

    def put(self, sport, events):
        p = os.path.join(self.d, 'data', sport); os.makedirs(p, exist_ok=True)
        json.dump(events, open(os.path.join(p, 'events.json' if sport == 'tennis' else 'schedule.json'), 'w'))

    def test_no_schedule_files_refuses(self):
        # the board job's old sparse checkout: no data/<sport>/schedule.json at all
        with self.assertRaises(SystemExit) as cm: B.schedules()
        self.assertEqual(cm.exception.code, 3)

    def test_one_sport_missing_refuses(self):
        for sp in B.SPORTS:
            if sp not in ('nba',) and sp not in B.OPTIONAL_SCHEDULES: self.put(sp, {})
        self.put('nfl', NE_KC)
        with self.assertRaises(SystemExit): B.schedules()

    def test_with_schedules_ne_at_kc(self):
        for sp in B.SPORTS:
            if sp not in B.OPTIONAL_SCHEDULES: self.put(sp, {})
        self.put('nfl', NE_KC)
        S = B.schedules()
        sport, game = B.game_of(S.get('401873139'))
        self.assertEqual(sport, 'nfl')
        self.assertEqual(game, 'NE @ KC')

    def test_unknown_event_is_not_a_sport(self):
        self.assertEqual(B.game_of(None), (None, '? @ ?'))


QUEUE = [
    dict(order='o1', logged=True, action_pick_id='p1', action_logged_at='2026-12-16T15:00:00Z', stake=500, note='private'),
    dict(order='o2', logged=True, action_pick_id=None),                        # no pick id
    dict(order='o3', logged='skip_expert_tail', action_pick_id='p3'),           # not exactly true
    dict(order='o4', logged=True, action_pick_id='p4', expert='someone'),       # expert tail, logged true anyway
    dict(order='o5', logged=True, action_pick_id='p5', tail_pick_id='t5'),      # expert tail by pick id
    dict(order='o6', logged='sean_manual', action_pick_id='p6'),
    dict(order='o7', logged=1, action_pick_id='p7'),                            # truthy but not true
    dict(logged=True, action_pick_id='p8'),                                     # no order to join on
]


class ActionLogged(unittest.TestCase):
    def setUp(self):
        import export_action_logged as X
        self.X = X; self.d = tempfile.mkdtemp()
        self.q = os.path.join(self.d, 'queue.jsonl'); self.out = os.path.join(self.d, 'action_logged.jsonl')
        with open(self.q, 'w') as fh:
            for r in QUEUE: fh.write(json.dumps(r) + '\n')

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_exporter_rule_and_fields(self):
        self.assertEqual(self.X.export(self.q, self.out), 1)
        rows = [json.loads(l) for l in open(self.out)]
        self.assertEqual(rows, [dict(order='o1', action_pick_id='p1', action_logged_at='2026-12-16T15:00:00Z')])

    def test_exporter_idempotent(self):
        self.X.export(self.q, self.out); a = open(self.out, 'rb').read()
        self.X.export(self.q, self.out); self.assertEqual(open(self.out, 'rb').read(), a)

    def test_join_marks_only_logged_orders(self):
        self.X.export(self.q, self.out)
        AL = B.action_logged(self.out)
        placed = [dict(order=f'o{i}', match=f's:row{i}') for i in range(1, 8)]
        BI = {f's:row{i}': dict(id=f's:row{i}') for i in range(1, 8)}
        B.mark_action_logged(placed, BI, AL)
        self.assertEqual([x['order'] for x in placed if x.get('action_logged')], ['o1'])
        self.assertEqual([k for k, v in BI.items() if v.get('action_logged')], ['s:row1'])
        self.assertNotIn('action_logged', BI['s:row4'])        # expert tail with logged true: no check

    def test_no_file_no_checks(self):
        self.assertEqual(B.action_logged(os.path.join(self.d, 'missing.jsonl')), {})


if __name__ == '__main__':
    unittest.main()
