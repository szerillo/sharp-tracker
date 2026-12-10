"""12/9: gz append logs (data/oddsapi/compact/soccer.jsonl.gz 92 MB, tennis kalshi/poly trades 80 MB shards) close into
<stem>_parts/<stem>.pNNN.jsonl.gz past PART_MAX (sharp/log_rotate.py rotate_gz) and readers read parts then the live file.
Checks: rows in = rows out in write order, no dupes, parts ordered numerically, the writers and readers in the repo use the parts."""
import glob
import gzip
import json
import os
import random
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'loggers'))
from sharp import log_rotate as LR  # noqa: E402


def _append(path, rows):
    with gzip.open(path, 'at') as fh:
        for r in rows: fh.write(json.dumps(r) + '\n')


def _rows(n, start=0):
    rnd = random.Random(start)
    return [{'i': start + i, 'pad': ''.join(rnd.choice('abcdef0123456789') for _ in range(120))} for i in range(n)]


class TestGzRotate(unittest.TestCase):
    def test_small_file_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'soccer.jsonl.gz'); _append(p, _rows(10))
            self.assertIsNone(LR.rotate_gz(p))
            self.assertEqual(LR.parts(p), [p])
            self.assertFalse(os.path.exists(os.path.join(d, 'soccer_parts')))

    def test_rotate_then_append_keeps_order(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'soccer.jsonl.gz'); want = []
            for k in range(12):                     # writer loop: rotate before every append, tiny cap -> many parts
                LR.rotate_gz(p, max_bytes=3000)
                rows = _rows(40, start=k * 40); _append(p, rows); want += rows
            ps = LR.parts(p)
            self.assertGreater(len(ps), 3)
            self.assertEqual(ps[-1], p)              # live file last
            self.assertEqual([LR._part_no(x) for x in ps[:-1]], list(range(1, len(ps))))
            got = [json.loads(l) for l in LR.gz_lines(p)]
            self.assertEqual(got, want)              # every row once, in write order

    def test_part_order_is_numeric_not_lexical(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'trades.jsonl.gz'); pd_, stem = LR.parts_dir(p); os.makedirs(pd_)
            for n in (1, 2, 10, 9, 100):
                _append(os.path.join(pd_, f'{stem}.p{n:03d}.jsonl.gz') if n < 100 else os.path.join(pd_, f'{stem}.p{n}.jsonl.gz'), [{'n': n}])
            _append(os.path.join(pd_, f'{stem}.p1000.jsonl.gz'), [{'n': 1000}])
            _append(p, [{'n': 'live'}])
            self.assertEqual([json.loads(l)['n'] for l in LR.gz_lines(p)], [1, 2, 9, 10, 100, 1000, 'live'])

    def test_parts_only_still_read_and_listed(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'soccer3.jsonl.gz'); _append(p, _rows(50))
            LR.rotate_gz(p, max_bytes=10)            # rotated, nothing appended since: no live file
            self.assertFalse(os.path.exists(p))
            self.assertEqual(len(list(LR.gz_lines(p))), 50)
            _append(os.path.join(d, 'nba.jsonl.gz'), _rows(3))
            self.assertEqual(LR.live_paths(os.path.join(d, '*.jsonl.gz')), [os.path.join(d, 'nba.jsonl.gz'), p])
            self.assertEqual(LR.live_paths(os.path.join(d, 'nba*.jsonl.gz')), [os.path.join(d, 'nba.jsonl.gz')])

    def test_split_rows_in_equals_rows_out(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'trades.jsonl.gz'); p2 = os.path.join(d, 'trades_2.jsonl.gz'); want = []
            for k in range(30):                      # many small gz members, like gzip.open(.., 'at') appends
                rows = _rows(1000, start=k * 1000); _append(p if k < 18 else p2, rows); want += rows
            with gzip.open(p2, 'ab') as fh: fh.write(b'{"last": "no newline"}')
            raw_before = b''.join(gzip.open(f, 'rb').read() for f in (p, p2))
            n, out = LR.split_gz(p, sources=[p, p2], max_bytes=400_000)
            self.assertEqual(n, len(want) + 1)
            self.assertFalse(os.path.exists(p2))
            self.assertEqual(out[-1], p); self.assertGreater(len(out), 1)
            self.assertTrue(all(os.path.getsize(f) < 400_000 for f in out), [os.path.getsize(f) for f in out])
            raw_after = b''.join(gzip.open(f, 'rb').read() for f in LR.parts(p))
            self.assertEqual(raw_after, raw_before)  # byte-identical decompressed stream, same order
            self.assertFalse(glob.glob(os.path.join(d, 'trades_split_*')))

    def test_split_small_stays_one_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'soccer.jsonl.gz'); rows = _rows(200)
            for i in range(0, 200, 5): _append(p, rows[i:i + 5])
            n, out = LR.split_gz(p)
            self.assertEqual((n, out), (200, [p]))
            self.assertFalse(os.path.exists(os.path.join(d, 'soccer_parts')))
            self.assertEqual([json.loads(l) for l in LR.gz_lines(p)], rows)

    def test_tennis_history_appends_rotate_and_read_back(self):
        import tennis_history as TH
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'trades.jsonl.gz'); old = LR.PART_MAX
            try:
                LR.PART_MAX = 500                   # the writer's own call (no max_bytes) picks up the module cap
                for k in range(8): TH.append(p, [dict(ticker=f't{k}_{j}', ts='x', yes=0.5, n=1) for j in range(30)])
            finally:
                LR.PART_MAX = old
            self.assertGreater(len(TH.shards(p)), 2)
            self.assertEqual(len(TH.have(p, 'ticker')), 240)

    def test_odds_db_reads_parts_in_place_of_the_file(self):
        import sharp.odds_db as ODB
        with tempfile.TemporaryDirectory() as d:
            c = os.path.join(d, 'compact'); os.makedirs(c); p = os.path.join(c, 'soccer.jsonl.gz')
            rows = [dict(t=f'2026-01-{i % 28 + 1:02d}', id=str(i), sport='soccer', key='k', start='s', home='h', away='a', books={}) for i in range(60)]
            for i in range(0, 60, 10): LR.rotate_gz(p, max_bytes=300); _append(p, rows[i:i + 10])
            self.assertGreater(len(LR.parts(p)), 2)
            old = ODB.OA; ODB.OA = d
            try: got = list(ODB.compact_rows())
            finally: ODB.OA = old
            self.assertEqual([r['id'] for r in got], [r['id'] for r in rows])


class TestRepoWiring(unittest.TestCase):
    """The writers rotate before appending and the readers no longer open the bare file (a reader that misses the parts drops rows)."""
    def _src(self, rel): return open(os.path.join(ROOT, rel)).read()

    def test_writers_rotate(self):
        self.assertIn("rotate_gz(os.path.join(OUT, f'{sport}.jsonl.gz'))", self._src('loggers/oddsapi_bulk.py'))
        self.assertIn('log_rotate.rotate_gz(path)', self._src('loggers/tennis_history.py'))
        self.assertIn('rotate_gz(out)', self._src('loggers/oddsapi_lines_at.py'))

    def test_readers_use_parts(self):
        for rel in ('sharp/line_outlier.py', 'loggers/oddsapi_props.py', 'sharp/combat_sharps.py', 'sharp/boxing_test.py', 'loggers/boxing_results.py',
                    'sharp/wncaab_replay.py', 'sharp/odds_db.py', 'sharp/tennis_firstset.py', 'loggers/tennis_history.py'):
            s = self._src(rel)
            self.assertTrue('gz_lines' in s or 'parts(' in s or 'gz_parts' in s, rel)
        self.assertNotIn("glob(os.path.join(TH, 'trades*.jsonl.gz'))", self._src('sharp/tennis_firstset.py'))
        for rel in ('sharp/nfl_1h_replay.py', 'sharp/validate_systems.py', 'loggers/oddsapi_derivs.py'):
            self.assertIn('gz_lines(', self._src(rel), rel)

    def test_more_writers_rotate(self):
        self.assertIn('rotate_gz(path)', self._src('loggers/oddsapi_derivs.py'))
        self.assertIn('dated_target(', self._src('loggers/novig_history.py'))
        self.assertIn('dated_target(', self._src('loggers/novig_catalog.py'))
        self.assertIn("git add -A -- 'data/oddsapi/derivs/", self._src('.github/workflows/oddsapi_derivs.yml'))

    def test_gzlines_reads_parts_then_live(self):
        from sharp.gzlines import lines
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'mlb_props.jsonl.gz'); old = LR.PART_MAX; want = []
            try:
                LR.PART_MAX = 20_000
                for k in range(6):
                    rows = _rows(150, k * 150); want += rows
                    LR.rotate_gz(p); _append(p, rows)
            finally: LR.PART_MAX = old
            self.assertGreaterEqual(len(LR.parts(p)), 3)
            self.assertEqual([json.loads(l) for l in lines(p)], want)
            with self.assertRaises(FileNotFoundError): list(lines(os.path.join(d, 'missing.jsonl.gz')))

    def test_dated_target_and_catalog_order(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'history-2026-10-29.jsonl.gz')
            self.assertEqual(LR.dated_target(p, 1000), p)
            _append(p, _rows(40)); self.assertGreater(os.path.getsize(p), 1000)
            p2 = LR.dated_target(p, 1000); self.assertTrue(p2.endswith('history-2026-10-29.p2.jsonl.gz'))
            _append(p2, [{'i': 0, 'pad': 'newer'}])
            files = sorted(glob.glob(os.path.join(d, '*.jsonl.gz')))
            self.assertEqual(files, [p, p2])          # load_catalog's sorted glob reads the older file first, so later rows win


if __name__ == '__main__':
    unittest.main()
