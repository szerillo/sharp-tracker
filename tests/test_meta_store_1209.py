"""12/9: _sharp_meta.json size cap (sharp/meta_store.py). Readers must see exactly the old single-file dict after any roll."""
import os, sys, json, tempfile, unittest, datetime as dt
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import meta_store

NOW = dt.datetime(2026, 12, 10, 1, 0, tzinfo=dt.timezone.utc).timestamp()


def entry(i, start):
    return dict(type='ml', stat='moneyline', q=f'Game {i}', line=None, outcomes=['A', 'B'], tokens=[str(i), str(i + 1)], start=start,
                slug=f'nba-a-b-{i}', title=f'A vs B {i}')


class MetaStore(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.p = os.path.join(self.d, '_sharp_meta.json')
        self.meta = {}
        for i in range(300):
            day = dt.datetime.fromtimestamp(NOW - (i % 40) * 86400, dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S+00')
            self.meta[f'0x{i:04x}'] = entry(i, day)
        for i in range(300, 340): self.meta[f'0x{i:04x}'] = dict(type=None, stat=None)        # stubs (settled, not returned)
        self.meta['0xfuture'] = entry(999, '2026-12-20 00:00:00+00')

    def test_roundtrip_and_roll(self):
        meta_store.save(self.p, dict(self.meta), now=NOW, hot_max=2000, keep_days=3)
        self.assertEqual(meta_store.load(self.p), self.meta)                              # merged == old single file
        hot = json.load(open(self.p))
        self.assertIn('0xfuture', hot); self.assertNotIn('0x0130', hot)                    # stubs rolled, future kept
        for k, v in hot.items(): self.assertLess(NOW - meta_store._start_ts(v), 3 * 86400 + 1)
        parts = os.listdir(meta_store.parts_dir(self.p))
        self.assertTrue(any(p.startswith('nostart-2026-12-10') for p in parts)); self.assertTrue(any(p.startswith('2026-W') for p in parts))

    def test_second_save_keeps_parts_and_adds_new(self):
        meta_store.save(self.p, dict(self.meta), now=NOW, hot_max=2000, keep_days=3)
        m = dict(meta_store.load(self.p)); m['0xnew'] = entry(5000, '2026-12-11 00:00:00+00'); m['0x0005'] = entry(5, '2026-12-12 00:00:00+00')
        meta_store.save(self.p, m, now=NOW, hot_max=10**9)                               # no roll: changed + new go hot
        self.assertEqual(meta_store.load(self.p), m)
        hot = json.load(open(self.p)); self.assertIn('0xnew', hot); self.assertEqual(hot['0x0005']['start'], '2026-12-12 00:00:00+00')

    def test_part_max_splits(self):
        old = meta_store.PART_MAX; meta_store.PART_MAX = 1500
        try:
            meta_store.save(self.p, dict(self.meta), now=NOW, hot_max=10, keep_days=3)
            self.assertEqual(meta_store.load(self.p), self.meta)
            for f in os.listdir(meta_store.parts_dir(self.p)):
                n = os.path.getsize(os.path.join(meta_store.parts_dir(self.p), f)); self.assertTrue(n <= 1500 or len(json.load(open(os.path.join(meta_store.parts_dir(self.p), f)))) == 1)
        finally: meta_store.PART_MAX = old

    def test_no_file_is_empty_dict(self):
        self.assertEqual(meta_store.load(os.path.join(self.d, 'none.json')), {})


if __name__ == '__main__':
    unittest.main()
