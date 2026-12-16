"""12/16 (Duet 9.5d): the 5-minute board job (.github/workflows/board.yml) checks out only part of the repo. It left out the per-sport
schedules, so 796 system rows and 127 sharp C rows were published with no sport (the 'Other' bucket) and no team names, and it left out
the Kalshi NHL flow / tennis / MMA steam logs and the Polymarket sharp fills, so 1,217 rows and the sharp-account tags came and went
between builds. These tests pin that every data file sharp/bet_log.py reads (tick files aside) is in the board checkout, that the board
refuses to publish rows with no sport, and that it leaves the price-path cache to the 20-minute job.
Run: python3 -m unittest tests.test_board_inputs_1216"""
import fnmatch
import os
import re
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
WF = open(os.path.join(ROOT, '.github', 'workflows', 'board.yml')).read()
SRC = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()


def patterns():
    block = WF.split('sparse-checkout: |', 1)[1].split('sparse-checkout-cone-mode', 1)[0]
    return [l.strip() for l in block.splitlines() if l.strip() and not l.strip().startswith('#')]


def covered(path):
    P = patterns()
    return any(fnmatch.fnmatch('/' + path, p) or (p.endswith('/') and ('/' + path).startswith(p)) for p in P)


SPORTS = ('nfl', 'nba', 'nhl', 'cfb', 'cbb', 'soccer', 'mlb', 'wnba', 'mma')
NEEDED = ['data/%s/schedule.json' % s for s in SPORTS] + [
    'data/state/bet_log.json', 'data/state/fills.jsonl', 'data/state/sharp_c_paper.jsonl', 'data/state/sharp_paper.jsonl',
    'data/tennis/events.json', 'data/tennis/fs_paper.jsonl', 'data/tennis/fs_graded.json', 'data/tennis/hot_paper.jsonl',
    'data/tennis/hot_graded.json', 'data/tennis/hotdog_paper.jsonl', 'data/tennis/hotdog_graded.json', 'data/tennis/serve_paper.jsonl',
    'data/tennis/serve_graded.json', 'data/mma/steam_paper.jsonl', 'data/mma/steam_graded.json', 'data/kalshi/flow_paper.jsonl',
    'data/kalshi/fast_meta_tennis.json', 'data/research/day_review_2026-12-15.json', 'data/research/tennis_levels_1209_rows.json',
    'data/research/signal_log.jsonl', 'data/polymarket/sharp_fills.jsonl', 'data/polymarket/_sharp_meta.json']


class BoardInputs(unittest.TestCase):
    def test_every_input_checked_out(self):
        miss = [p for p in NEEDED if not covered(p)]
        self.assertEqual(miss, [], 'board.yml sparse checkout is missing inputs of sharp/bet_log.py')

    def test_literal_paths_in_bet_log_are_checked_out(self):
        # any fixed file under data/<dir>/ that bet_log.py names (variable or tick paths are covered by NEEDED above)
        lits = set(re.findall(r"os\.path\.join\(ROOT, 'data', '([a-z_]+)', '([A-Za-z0-9_.\-*]+)'\)", SRC))
        miss = [f'data/{a}/{b}' for a, b in lits if not covered(f'data/{a}/{b}'.replace('*', 'x'))]
        self.assertEqual(miss, [])

    def test_no_sport_guard_and_no_path_cache_commit(self):
        self.assertIn('rows have no sport', WF)
        commit = WF.split('name: commit', 1)[1]
        F = re.search(r'F="([^"]+)"', commit).group(1)
        self.assertNotIn('bet_paths.json', F)
        self.assertIn('path=sharp/bet_log.py', WF)       # ROWS-DROP-OK also read from the last rule commit (dispatched runs)
        self.assertIn('bet_log.json', F)


class AlertGate(unittest.TestCase):
    """tools/board/alert_gate.py: one phone ping per outage (12/16 review round 2)."""
    def test_gate(self):
        sys.path.insert(0, os.path.join(ROOT, 'tools', 'board')); import alert_gate as G
        t = '2026-12-16T20:00:00Z'
        R = lambda i, c, end=t: dict(id=i, conclusion=c, created_at=t, run_started_at=t, updated_at=end)
        self.assertEqual(G.decide({'workflow_runs': [R(8, 'success')]}, 9), 'ping')                          # first failure
        self.assertEqual(G.decide({'workflow_runs': [R(9, 'failure'), R(8, 'failure')]}, 9), 'skip')          # already pinged
        self.assertEqual(G.decide({'workflow_runs': [R(7, 'cancelled', '2026-12-16T20:00:04Z'), R(6, 'failure')]}, 9), 'skip')   # queue cancel ignored
        self.assertEqual(G.decide({'workflow_runs': [R(7, 'cancelled', '2026-12-16T20:08:02Z')]}, 9), 'skip')  # time-out = failure
        self.assertEqual(G.decide({}, 9), 'ping')


if __name__ == '__main__':
    unittest.main()
