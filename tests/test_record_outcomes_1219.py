"""12/19 ~8:45 PM (Sean): placer outcomes take scratched (Kalshi own-line move) and not-fillable live prop rows out of the record.
A fill always wins; a decision after the start is ignored; nothing but props rows changes."""
import json, os, tempfile, unittest

from sharp import record_outcomes as RO, lane_tiers as LT

PID = 'pr:p17:nba_threes_under_dog_b2b:abc|player_threes|Austin Reaves|under'
LANE = 'nba_threes_under_dog_b2b'


def row(pid=PID, start='2026-12-20T02:10:00Z', **kw):
    b = dict(id=pid, src='props', cat='lean C', rule=LANE, sport='nba', start=start, flagged='2026-12-20T01:10:41Z', board_status='bet', size=0.25)
    b.update(kw); return b


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.O = os.path.join(self.d, 'o.jsonl'); self.P = os.path.join(self.d, 'p.jsonl')
        open(self.O, 'w').close(); open(self.P, 'w').close()

    def out(self, *lines):
        with open(self.O, 'a') as fh:
            for l in lines: fh.write((l if isinstance(l, str) else json.dumps(l)) + '\n')

    def fill(self, pid=PID):
        with open(self.P, 'a') as fh: fh.write(json.dumps(dict(id='f:1', match=pid, venue='Kalshi', size=0.25)) + '\n')

    def run_(self, bets):
        n = RO.stamp_all(bets, self.O, self.P)
        for b in bets:
            if b.get('record_off'): RO.board_override(b)
            LT.stamp_record(b)
        return n

    def test_scratch_out_of_record_and_off_the_list(self):
        self.out(dict(pick=PID, outcome='scratched_kalshi', why='Kalshi moved toward the Over 6.5 pts', t='2026-12-20T01:11:37.3+00:00'))
        b = row(); self.assertEqual(self.run_([b]), 1)
        self.assertFalse(b['in_record']); self.assertEqual(b['board_status'], 'dropped')
        self.assertTrue(b['record_why'].startswith('scratched: Kalshi moved against')); self.assertIn('6.5 pts', b['record_why'])

    def test_not_fillable_out_of_record_status_kept(self):
        self.out(dict(pick=PID, outcome='not_fillable', why='heavy favorite', t='2026-12-20T01:11:52Z'))
        b = row(); self.run_([b])
        self.assertFalse(b['in_record']); self.assertEqual(b['board_status'], 'bet'); self.assertTrue(b['record_why'].startswith('not fillable'))

    def test_fill_always_wins(self):
        self.out(dict(pick=PID, outcome='scratched_kalshi', t='2026-12-20T01:11:37Z'), dict(pick=PID, outcome='not_fillable', t='2026-12-20T01:20:00Z'))
        self.fill(); b = row(); self.assertEqual(self.run_([b]), 0)
        self.assertTrue(b['in_record']); self.assertNotIn('record_off', b); self.assertEqual(b['board_status'], 'bet')

    def test_later_filled_or_counts_line_wins(self):
        for k in ('filled', 'counts'):
            open(self.O, 'w').close()
            self.out(dict(pick=PID, outcome='not_fillable', t='2026-12-20T01:11:00Z'), dict(pick=PID, outcome=k, t='2026-12-20T01:15:00Z'))
            b = row(); self.run_([b]); self.assertTrue(b['in_record'], k)

    def test_earlier_filled_line_then_not_fillable_line_is_ignored_only_by_fill(self):
        # latest line wins: a filled line BEFORE a not_fillable line means the last word is not_fillable, but a placed.jsonl fill still wins
        self.out(dict(pick=PID, outcome='filled', t='2026-12-20T01:11:00Z'), dict(pick=PID, outcome='not_fillable', t='2026-12-20T01:15:00Z'))
        b = row(); self.run_([b]); self.assertFalse(b['in_record'])
        self.fill(); b = row(); self.run_([b]); self.assertTrue(b['in_record'])

    def test_latest_by_cleaned_time(self):
        self.out(dict(pick=PID, outcome='scratched_kalshi', t='2026-12-20T01:11:00Z'), dict(pick=PID, outcome='filled', t='2026-12-20T01:11:00.123+00:00'))
        b = row(); self.run_([b]); self.assertTrue(b['in_record'])

    def test_decision_after_start_ignored(self):
        self.out(dict(pick=PID, outcome='scratched_kalshi', t='2026-12-20T02:10:00Z'), dict(pick=PID + 'x', outcome='not_fillable', t='2026-12-20T03:00:00+00:00'))
        a, b = row(), row(pid=PID + 'x'); self.assertEqual(self.run_([a, b]), 0)
        self.assertTrue(a['in_record']) ; self.assertTrue(b['in_record'])

    def test_no_start_ignored(self):
        self.out(dict(pick=PID, outcome='scratched_kalshi', t='2026-12-20T01:00:00Z'))
        b = row(start=None); self.run_([b]); self.assertNotIn('record_off', b)

    def test_only_props_rows(self):
        self.out(dict(pick=PID, outcome='scratched_kalshi', t='2026-12-20T01:00:00Z'))
        b = row(src='system'); self.assertEqual(self.run_([b]), 0); self.assertNotIn('record_off', b)

    def test_bad_lines_and_missing_file(self):
        self.out('not json', dict(pick='s:abc', outcome='not_fillable', t='2026-12-20T01:00:00Z'), dict(pick=PID, outcome='weird', t='2026-12-20T01:00:00Z'),
                 dict(pick=PID, outcome='not_fillable'))
        b = row(); self.assertEqual(self.run_([b]), 0); self.assertTrue(b['in_record'])
        b = row(); self.assertEqual(RO.stamp_all([b], os.path.join(self.d, 'nope.jsonl'), self.P), 0)

    def test_stale_stamp_cleared(self):
        b = row(record_off='scratched', record_off_why='old'); self.run_([b]); self.assertNotIn('record_off', b); self.assertTrue(b['in_record'])

    def test_paper_lane_keeps_its_own_reason(self):
        self.out(dict(pick=PID, outcome='scratched_kalshi', t='2026-12-20T01:00:00Z'))
        b = row(rule='nba_points_under_gap', cat='paper P'); self.run_([b])
        self.assertFalse(b['in_record']); self.assertIn('paper or retired', b['record_why'])

    def test_board_rows(self):
        self.out(dict(pick=PID, outcome='scratched_kalshi', why='w', t='2026-12-20T01:11:37Z'),
                 dict(pick='pr:k2', outcome='not_fillable', why='thin', t='2026-12-20T01:11:37Z'),
                 dict(pick='pr:k3', outcome='scratched_kalshi', t='2026-12-20T01:11:37Z'))
        self.fill('pr:k3')
        R = [dict(key=PID[3:], start='2026-12-20T02:10:00Z', live=True, tier='live'), dict(key='k2', start='2026-12-20T02:10:00Z', live=True),
             dict(key='k3', start='2026-12-20T02:10:00Z', live=True), dict(key='k4', start='2026-12-20T02:10:00Z', live=True)]
        a, b, c, d = RO.board_rows(R, self.O, self.P)
        self.assertIs(a['live'], False); self.assertTrue(a['scratched']); self.assertEqual(a['tier'], 'paper')
        self.assertIs(b['live'], True); self.assertTrue(b['not_fillable'])
        self.assertIs(c['live'], True); self.assertNotIn('scratched', c)          # filled: never pulled
        self.assertEqual(d, R[3])

    def test_backfill_file_is_well_formed(self):
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'state', 'placer_outcomes.jsonl')
        if not os.path.exists(p): self.skipTest('data/state not checked out')
        for l in open(p):
            o = json.loads(l)
            self.assertTrue(o['pick'].startswith('pr:')); self.assertIn(o['outcome'], RO.OFF + RO.KEEP); self.assertTrue(o['t'])


if __name__ == '__main__':
    unittest.main()
