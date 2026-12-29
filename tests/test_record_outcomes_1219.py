"""12/19 ~8:45 PM (Sean): data/state/record_off.json takes scratched (Kalshi own-line move) and not-fillable live prop rows out of the record.
A decision after the start is ignored; nothing but props rows changes."""
import json, os, tempfile, unittest

from sharp import record_outcomes as RO, lane_tiers as LT

PID = 'pr:p17:nba_threes_under_dog_b2b:abc|player_threes|Austin Reaves|under'
LANE = 'nba_threes_under_dog_b2b'


def row(pid=PID, start='2026-12-20T02:10:00Z', **kw):
    b = dict(id=pid, src='props', cat='lean C', rule=LANE, sport='nba', start=start, flagged='2026-12-20T01:10:41Z', board_status='bet', size=0.25)
    b.update(kw); return b


class T(unittest.TestCase):
    def setUp(self):
        self.O = os.path.join(tempfile.mkdtemp(), 'o.json')

    def off(self, **rows): self.write({'rows': {PID if k == 'pid' else k: v for k, v in rows.items()}})
    def write(self, d): open(self.O, 'w').write(d if isinstance(d, str) else json.dumps(d))

    def run_(self, bets):
        n = RO.stamp_all(bets, self.O)
        for b in bets:
            if b.get('record_off'): RO.board_override(b)
            LT.stamp_record(b)
        return n

    def test_scratch_out_of_record_and_off_the_list(self):
        self.off(pid=dict(off='scratched', t='2026-12-20T01:11:37.3+00:00')); b = row(); self.assertEqual(self.run_([b]), 1)
        self.assertFalse(b['in_record']); self.assertEqual(b['board_status'], 'dropped'); self.assertTrue(b['record_why'].startswith('scratched: Kalshi moved against'))

    def test_not_fillable_out_of_record_status_kept(self):
        self.off(pid=dict(off='not_fillable', t='2026-12-20T01:11:52Z')); b = row(); self.run_([b])
        self.assertFalse(b['in_record']); self.assertEqual(b['board_status'], 'bet'); self.assertTrue(b['record_why'].startswith('not fillable'))

    def test_a_row_not_in_the_list_counts(self):
        self.off(); b = row(record_off='scratched', record_off_why='old'); self.assertEqual(self.run_([b]), 0); self.assertTrue(b['in_record']); self.assertNotIn('record_off', b)

    def test_after_the_start_or_no_start_ignored(self):
        self.off(pid=dict(off='scratched', t='2026-12-20T02:10:00Z')); a, b = row(), row(start=None); self.assertEqual(self.run_([a, b]), 0); self.assertTrue(a['in_record'])

    def test_only_props_rows(self):
        self.off(pid=dict(off='scratched', t='2026-12-20T01:00:00Z')); b = row(src='system'); self.assertEqual(self.run_([b]), 0)

    def test_bad_file_changes_nothing(self):
        for d in ('not json', '[]', '{"rows": []}', {'rows': {PID: dict(off='weird', t='2026-12-20T01:00:00Z')}}, {'rows': {PID: dict(off='scratched')}}, {'rows': {PID: 'x'}}):
            self.write(d); b = row(); self.assertEqual(self.run_([b]), 0, d); self.assertTrue(b['in_record'])
        self.assertEqual(RO.stamp_all([row()], self.O + '.none'), 0)

    def test_board_rows(self):
        self.off(pid=dict(off='scratched', t='2026-12-20T01:11:37Z'), **{'pr:k2': dict(off='not_fillable', t='2026-12-20T01:11:37Z')})
        R = [dict(key=PID[3:], start='2026-12-20T02:10:00Z', live=True, tier='live'), dict(key='k2', start='2026-12-20T02:10:00Z', live=True), dict(key='k4', start='2026-12-20T02:10:00Z', live=True)]
        a, b, d = RO.board_rows(R, self.O)
        self.assertIs(a['live'], False); self.assertTrue(a['scratched']); self.assertEqual(a['tier'], 'paper'); self.assertIs(b['live'], True); self.assertTrue(b['not_fillable']); self.assertEqual(d, R[2])


if __name__ == '__main__':
    unittest.main()
