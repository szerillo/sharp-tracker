"""12/9: data/cfb/weather/msw.jsonl reached GitHub's 100 MB file limit and every prices push was refused. sharp/log_rotate.py moves rows
older than KEEP_DAYS to a gzip archive once a log passes MAX_BYTES. Checks: nothing lost or duplicated, the live window stays, small logs untouched."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from sharp import log_rotate  # noqa: E402

NOW = dt.datetime(2026, 12, 9, 18, 0, tzinfo=dt.timezone.utc)


def _write(path, days_back):
    with open(path, 'w') as f:
        for i, d in enumerate(days_back):
            ts = (NOW - dt.timedelta(days=d)).strftime('%Y-%m-%dT%H:%M:%SZ')
            f.write(json.dumps({'ts': ts, 'event_id': str(i), 'wind_mph': 10 + i % 5, 'pad': 'x' * 200}) + '\n')


class TestLogRotate(unittest.TestCase):
    def test_small_log_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'msw.jsonl'); _write(p, [30, 20, 1])
            before = open(p).read()
            self.assertEqual(log_rotate.rotate(p, now=NOW), 0)
            self.assertEqual(open(p).read(), before)
            self.assertFalse(os.path.exists(os.path.join(d, 'msw_archive')))

    def test_rotation_keeps_every_row_once(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'msw.jsonl'); days = [40, 30, 15, 11, 9, 3, 0.1] * 50
            _write(p, days)
            before = open(p).readlines()
            moved = log_rotate.rotate(p, max_bytes=1000, keep_days=10, now=NOW)
            self.assertEqual(moved, 4 * 50)
            live = open(p).readlines()
            self.assertEqual(len(live), 3 * 50)
            self.assertTrue(all(log_rotate._ts(l) >= NOW - dt.timedelta(days=10) for l in live))
            self.assertEqual(sorted(log_rotate.rows(p)), sorted(before))          # history reader sees every row exactly once
            self.assertLess(os.path.getsize(p), len(''.join(before)))

    def test_second_rotation_appends_new_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'weather.jsonl'); _write(p, [40, 1] * 20)
            log_rotate.rotate(p, max_bytes=100, keep_days=10, now=NOW)
            later = NOW + dt.timedelta(days=20)
            with open(p, 'a') as f: f.write(json.dumps({'ts': later.strftime('%Y-%m-%dT%H:%M:%SZ'), 'event_id': 'n'}) + '\n')
            log_rotate.rotate(p, max_bytes=100, keep_days=10, now=later)
            arch = os.listdir(os.path.join(d, 'weather_archive'))
            self.assertEqual(len(arch), 2)
            self.assertEqual(len(list(log_rotate.rows(p))), 41)


if __name__ == '__main__':
    unittest.main()
