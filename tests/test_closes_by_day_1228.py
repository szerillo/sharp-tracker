"""12/28: graded closing prices are saved as one file per game day (sharp/closes_store.py). What must hold: the same rows as the old single file,
the same bytes for the same rows, only changed days written, a loud stop on anything missing or damaged, a move from the old file that can be cut
off anywhere, and no row lost when two jobs save at once (real git, the tracker's own commit loop).
Run: python3 -m unittest tests.test_closes_by_day_1228"""
import contextlib, gzip, io, json, os, random, shutil, sqlite3, subprocess, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import closes_store as CS, grade as G, moves as MV

DRIVER = f'python3 {os.path.join(ROOT, "sharp", "append_merge.py")} %O %A %B %P'
D1, D2, D3 = '2026-12-24', '2026-12-25', '2026-12-26'


def row(ev, day, venue='DK', side='home', line=-3.0, outcome=1, n=5, market='spread'):
    r = dict.fromkeys(CS.COLS); r.update(event_id=ev, et_date=day, start_utc=day + 'T23:00:00Z', venue=venue, vclass='book', market=market, mclass='game', line=line,
                                         side=side, p_close=0.5123, close_age_min=3.2, outcome=outcome, push=0, void=0, n_ticks=n)
    return CS.encode([r[c] for c in CS.COLS])


def game(ev, day, **k): return [row(ev, day, v, s, **k) for v in ('Pinnacle', 'DK', 'FD') for s in ('home', 'away')]


SEED = game('g3', D2) + game('g1', D1) + game('g2', D1) + game('g4', D3)      # the old file is not in day order


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True); self.s = CS.Store(self.d)

    def old(self, lines=SEED, store=None):
        with gzip.open((store or self.s).old, 'wt') as f: f.writelines(l + '\n' for l in lines)

    def seed(self): self.old(); self.quiet(self.s.ensure)

    def quiet(self, f, *a):
        with contextlib.redirect_stdout(io.StringIO()): return f(*a)

    def files(self): return {f: open(os.path.join(self.s.dir, f), 'rb').read() for f in sorted(os.listdir(self.s.dir))}


class Files(Base):
    def test_move_keeps_every_row_and_happens_once(self):
        self.seed(); self.assertEqual(sorted(self.s.lines()), sorted(SEED)); self.assertFalse(os.path.exists(self.s.old))
        self.assertEqual(sorted(self.files()), [D1 + '.jsonl.gz', D2 + '.jsonl.gz', D3 + '.jsonl.gz', 'index.jsonl'])
        with mock.patch.object(CS.Store, '_put', side_effect=AssertionError('wrote')): self.s.ensure(); self.s.add([]); self.s.add(game('g1', D1))      # nothing new: no file is written

    def test_same_rows_same_bytes(self):
        self.seed(); want = self.files(); L = list(SEED)
        for i in range(5):
            random.Random(i).shuffle(L); shutil.rmtree(self.s.dir); self.old(L); self.quiet(self.s.ensure); self.assertEqual(self.files(), want)
        self.assertEqual(want[D1 + '.jsonl.gz'][4:8], b'\0\0\0\0')      # no time stamp inside

    def test_late_game_changes_its_own_day_only(self):
        self.seed(); was = self.files(); self.assertEqual(self.s.add(game('late', D1)), {D1: 6}); now = self.files()
        self.assertEqual({f for f in now if now[f] != was[f]}, {D1 + '.jsonl.gz', 'index.jsonl'}); self.assertEqual(sorted(self.s.lines()), sorted(SEED + game('late', D1)))

    def test_a_saved_row_is_never_changed(self):
        self.seed(); was = self.files(); self.assertEqual(self.s.add(game('g1', D1, outcome=0, n=99)), {}); self.assertEqual(self.files(), was)
        with self.assertRaises(CS.StoreError): self.s._write_day(D1, game('g1', D1))      # g2 would be gone

    def test_join_gives_the_old_file_back(self):
        self.seed(); out = os.path.join(self.d, 'j.gz'); self.assertEqual(self.s.join(out), len(SEED))
        self.assertEqual(sorted(gzip.open(out, 'rt').read().splitlines()), sorted(SEED))

    def test_join_onto_the_old_file_never_shortens_it(self):
        self.old(); self.assertEqual(self.s.join(self.s.old), len(SEED)); self.quiet(self.s.ensure); self.old(); was = open(self.s.old, 'rb').read(); p = self.s.path(D3); raw = open(p, 'rb').read(); open(p, 'wb').write(raw[:-9])
        with self.assertRaises(CS.StoreError): self.s.join(self.s.old)
        self.assertEqual(open(self.s.old, 'rb').read(), was)

    def test_move_cut_off_at_any_point(self):
        self.seed(); want = self.files(); steps = 0
        for stop in range(1, 50):
            shutil.rmtree(self.s.dir); self.old(); n = [0]; put, rm = os.replace, os.remove
            def cut(f):
                def g(*a, **k):
                    if self.d in str(a[0]):
                        n[0] += 1
                        if n[0] == stop: raise KeyboardInterrupt
                    return f(*a, **k)
                return g
            try:
                with mock.patch('os.replace', cut(put)), mock.patch('os.remove', cut(rm)): self.quiet(self.s.ensure)
                break
            except KeyboardInterrupt: steps += 1
            self.assertEqual(sorted(self.s.lines()), sorted(SEED)); self.quiet(self.s.ensure); self.assertEqual(self.files(), want); self.assertFalse(os.path.exists(self.s.old))
        self.assertEqual(steps, 5)      # 3 days, the index, the removal

    def test_old_file_saved_once_more_after_the_move(self):
        self.seed(); self.old(SEED + game('g5', D3) + game('g6', '2026-12-27')); self.quiet(self.s.ensure)
        self.assertEqual(sorted(self.s.lines()), sorted(SEED + game('g5', D3) + game('g6', '2026-12-27'))); self.assertFalse(os.path.exists(self.s.old))


class Stops(Base):
    """every kind of damage: an error for both readers, and grade.py writes nothing"""
    def grade(self):
        db = os.path.join(self.d, 'sharp.sqlite'); conn = sqlite3.connect(db); conn.executescript(open(os.path.join(ROOT, 'sharp', 'schema.sql')).read()); conn.commit(); conn.close()
        with mock.patch.object(G, 'SD', self.d), mock.patch.object(G, 'DB', db): self.quiet(G.build)

    def snap(self): return {os.path.relpath(os.path.join(p, f), self.d): open(os.path.join(p, f), 'rb').read() for p, _, fs in os.walk(self.d) for f in fs if 'sqlite' not in f}

    def stops(self):
        was = self.snap()
        with self.assertRaises(CS.StoreError): self.grade()
        with mock.patch.object(MV, 'SD', self.d), self.assertRaises(CS.StoreError): MV.load_closes()
        self.assertEqual(self.snap(), was)

    def test_nothing_there(self): self.stops()

    def test_folder_damage(self):
        p = os.path.join(self.s.dir, D2 + '.jsonl.gz'); self.seed(); good = self.files(); raw = good[D2 + '.jsonl.gz']
        other = CS.pack(game('g3', D2, outcome=0))[0]      # readable, right count, wrong rows
        bad = {'gone': None, 'empty': b'', 'cut off': raw[:-9], 'not gzip': b'<<<<<<< HEAD', 'bit': raw[:60] + bytes([raw[60] ^ 1]) + raw[61:], 'other rows': other, 'fewer': CS.pack(game('g3', D2)[:3])[0]}
        for name, data in bad.items():
            with self.subTest(name):
                os.remove(p) if data is None else open(p, 'wb').write(data); self.stops(); open(p, 'wb').write(raw)
        idx = good['index.jsonl']
        for name, data in {'gone': None, 'empty': b'', 'conflict marks': b'<<<<<<< HEAD\n' + idx, 'bad byte': b'\xff' + idx[1:], 'a day short': b''.join(idx.splitlines(True)[1:])}.items():
            with self.subTest('index ' + name):
                os.remove(self.s.index) if data is None else open(self.s.index, 'wb').write(data); self.stops(); open(self.s.index, 'wb').write(idx)
        self.grade(); self.assertEqual(self.files(), good)

    def test_old_file_damage(self):
        self.old(); raw = open(self.s.old, 'rb').read(); text = ''.join(l + '\n' for l in SEED)
        for name, data in {'empty': b'', 'cut off': raw[:-9], 'bad line': gzip.compress((text + '{"event_id":"x"\n').encode()), 'same row, two results': gzip.compress((text + row('g1', D1, outcome=0) + '\n').encode())}.items():
            with self.subTest(name):
                open(self.s.old, 'wb').write(data)
                with self.assertRaises(CS.StoreError): self.grade()
                self.assertEqual(open(self.s.old, 'rb').read(), data); self.assertFalse(os.path.exists(self.s.index)); shutil.rmtree(self.s.dir, True)

    def test_moves_reads_the_old_file_until_the_tracker_has_moved_it(self):
        self.old()
        with mock.patch.object(MV, 'SD', self.d): a = MV.load_closes(); self.assertTrue(os.path.exists(self.s.old)); self.quiet(self.s.ensure); self.assertEqual(MV.load_closes(), a)
        self.assertEqual(len(a), 8); self.assertEqual(a[('g1', 'spread', -3.0, 'home')], (1, 0))


class Grade(Base):
    def test_new_game_is_graded_saved_and_kept_when_its_prices_are_gone(self):
        self.old(); db = os.path.join(self.d, 'sharp.sqlite'); conn = sqlite3.connect(db); conn.executescript(open(os.path.join(ROOT, 'sharp', 'schema.sql')).read())
        ev = [('g1', D1), ('n1', D3)]
        conn.executemany("INSERT INTO events (event_id,sport,league,et_date,start_utc,away,home) VALUES (?,'nba','nba',?,?,'BOS','NYK')", [(e, d, d + 'T23:00:00Z') for e, d in ev])
        conn.executemany("INSERT INTO results (event_id,status,home_score,away_score,players) VALUES (?,'final',110,100,'{}')", [(e,) for e, _ in ev])
        conn.executemany("INSERT INTO ticks (ts_utc,sport,league,event_id,start_utc,market,mclass,line,side,venue,price_american,implied,feed,src) VALUES (?,'nba','nba',?,?,'ml','game',NULL,?,?,-110,0.5238,'t','t')",
                         [(f'{d}T22:{m}:00Z', e, d + 'T23:00:00Z', s, v) for e, d in ev for m in (10, 50) for s in ('home', 'away') for v in ('Pinnacle', 'DK')]); conn.commit(); conn.close()
        with mock.patch.object(G, 'SD', self.d), mock.patch.object(G, 'DB', db):
            self.quiet(G.build); first = self.files(); new = [r for r in self.s.rows() if r['event_id'] == 'n1']
            self.assertEqual(len(new), 4); self.assertEqual({(r['side'], r['outcome']) for r in new}, {('home', 1), ('away', 0)}); self.assertEqual(sorted(l for l in self.s.lines() if '"n1"' not in l), sorted(SEED))
            q = "SELECT * FROM closes"; conn = sqlite3.connect(db); self.assertEqual({r[0] for r in conn.execute(q)}, {'g1', 'g2', 'g3', 'g4', 'n1'}); conn.execute("DELETE FROM events"); conn.execute("DELETE FROM ticks"); conn.commit(); conn.close()
            self.quiet(G.build); self.assertEqual(self.files(), first)      # second run, prices rolled off: nothing written, nothing lost
            conn = sqlite3.connect(db); self.assertEqual({CS.encode(r) for r in conn.execute(q)}, set(self.s.lines())); conn.close()


class TwoJobs(Base):
    """real git, the tracker's commit loop, .gitattributes from this repository"""
    def sh(self, cwd, *a):
        r = subprocess.run(a, cwd=cwd, capture_output=True, text=True); return r.returncode, r.stdout + r.stderr

    def setUp(self):
        super().setUp(); self.origin = os.path.join(self.d, 'origin.git'); self.sh(self.d, 'git', 'init', '-q', '--bare', '-b', 'main', self.origin)
        p, s = self.clone('seed', seed=True); shutil.copy(os.path.join(ROOT, '.gitattributes'), p); self.old(store=s); self.quiet(s.ensure); self.commit(p); self.assertEqual(self.sh(p, 'git', 'push', '-q', 'origin', 'HEAD:main')[0], 0)

    def clone(self, name, seed=False):
        p = os.path.join(self.d, name); self.sh(self.d, 'git', 'clone', '-q', self.origin, p)
        if seed: self.sh(p, 'git', 'checkout', '-q', '-b', 'main')
        for k, v in (('user.name', 't'), ('user.email', 't@t'), ('merge.rowlog.driver', DRIVER)): self.sh(p, 'git', 'config', k, v)
        sd = os.path.join(p, 'data', 'state'); os.makedirs(sd, exist_ok=True); return p, CS.Store(sd)

    def commit(self, p): self.sh(p, 'git', 'add', '-A', 'data/state', '.gitattributes'); return self.sh(p, 'git', 'commit', '-qm', 'x')

    def push(self, p):
        for _ in range(3):
            c, out = self.sh(p, 'git', 'pull', '--rebase', '-X', 'theirs', '--no-tags', 'origin', 'main')
            if c == 0 and self.sh(p, 'git', 'push', '-q')[0] == 0: return True, out
            self.sh(p, 'git', 'rebase', '--abort')
        return False, out

    def race(self, a, b, settle=True):
        (pa, sa), (pb, sb) = self.clone('a'), self.clone('b'); sa.add(a); sb.add(b); self.commit(pa); self.commit(pb)
        self.assertTrue(self.push(pa)[0]); ok, out = self.push(pb); self.assertTrue(ok, out); p, s = self.clone('after'); L = list(s.lines()); self.quiet(s.ensure)
        self.assertTrue(all('+' not in sha for _, sha in s.days().values())); self.assertEqual(list(s.lines()), L); return p, s, L

    def test_same_day(self): self.assertEqual(sorted(self.race(game('a1', D3), game('b1', D3) + game('b2', D1))[2]), sorted(SEED + game('a1', D3) + game('b1', D3) + game('b2', D1)))

    def test_different_days_need_no_repair(self):
        p, s, L = self.race(game('a1', D1), game('b1', '2026-12-27')); self.assertEqual(sorted(L), sorted(SEED + game('a1', D1) + game('b1', '2026-12-27'))); self.assertEqual(self.sh(p, 'git', 'status', '--porcelain')[1], '')

    def test_same_new_day_same_rows(self): self.assertEqual(sorted(self.race(game('x', '2026-12-27'), game('x', '2026-12-27'))[2]), sorted(SEED + game('x', '2026-12-27')))

    def test_same_game_graded_by_both(self):
        """each job saw a price row the other did not; the shared rows are kept as the first job saved them"""
        x = game('x', D3, n=5); extra_a, extra_b = row('x', D3, 'Caesars'), row('x', D3, 'BetRivers')
        self.assertEqual(sorted(self.race(x + [extra_a], game('x', D3, n=6) + [extra_b])[2]), sorted(SEED + x + [extra_a, extra_b]))

    def test_three_jobs_on_one_day(self):
        ps = [self.clone(n) for n in 'abc']
        for (p, s), ev in zip(ps, 'abc'): s.add(game(ev, D3)); self.commit(p)
        for p, _ in ps: self.assertTrue(self.push(p)[0])
        self.assertEqual(sorted(self.clone('after')[1].lines()), sorted(SEED + game('a', D3) + game('b', D3) + game('c', D3)))

    def test_checksum_put_back_while_a_third_job_waits(self):
        """found in review: C has merged A+B but its push is beaten by X, which only puts the checksum back. C's rows and X's index line must not end up together"""
        J = {n: self.clone(n) for n in 'abc'}
        for n, (p, s) in J.items(): s.add(game(n, D3)); self.commit(p)
        self.assertTrue(self.push(J['a'][0])[0]); self.assertTrue(self.push(J['b'][0])[0]); c = J['c'][0]
        self.assertEqual(self.sh(c, 'git', 'pull', '--rebase', '-X', 'theirs', '--no-tags', 'origin', 'main')[0], 0)
        p, s = self.clone('x'); self.assertIn('+', s.days()[D3][1]); s.ensure(); self.commit(p); self.assertTrue(self.push(p)[0]); self.assertTrue(self.push(c)[0])
        s = self.clone('after')[1]; s.ensure(); self.assertEqual(sorted(s.lines()), sorted(SEED + game('a', D3) + game('b', D3) + game('c', D3))); self.assertNotIn('+', s.days()[D3][1])

    def test_damaged_side_is_not_merged(self):
        (pa, sa), (pb, sb) = self.clone('a'), self.clone('b'); sa.add(game('a1', D3)); sb.add(game('b1', D3)); f = sa.path(D3); raw = open(f, 'rb').read(); open(f, 'wb').write(raw[:-20])
        self.commit(pa); self.commit(pb); self.assertTrue(self.push(pa)[0]); self.assertFalse(self.push(pb)[0])

    def test_control_without_the_driver_the_first_job_loses_its_rows(self):
        """why the commit step must set merge.rowlog.driver: git takes the second job's day file and its index line, and nothing looks wrong.
        tests/test_append_merge.py checks that every workflow that pushes sets it."""
        (pa, sa), (pb, sb) = self.clone('a'), self.clone('b'); self.sh(pb, 'git', 'config', '--unset', 'merge.rowlog.driver'); sa.add(game('a1', D3)); sb.add(game('b1', D3)); self.commit(pa); self.commit(pb)
        self.push(pa); self.assertTrue(self.push(pb)[0]); self.assertEqual(sorted(self.clone('after')[1].lines()), sorted(SEED + game('b1', D3)))


class Wiring(unittest.TestCase):
    def test_index_and_day_files_use_the_row_merge(self):
        for f in ('index.jsonl', '2026-12-28.jsonl.gz'):
            r = subprocess.run(['git', 'check-attr', 'merge', '--', CS.FOLDER + f], cwd=ROOT, capture_output=True, text=True); self.assertIn('rowlog', r.stdout)
            self.assertEqual(subprocess.run(['git', 'check-ignore', '-q', CS.FOLDER + f], cwd=ROOT).returncode, 1)

    def test_roll_off_never_reaches_the_folder(self):
        import fnmatch
        from sharp import rolloff as R
        self.assertFalse([p for p in R.PATTERNS if fnmatch.fnmatch(CS.FOLDER + '2026-10-06.jsonl.gz', p)])


if __name__ == '__main__': unittest.main()
