#!/usr/bin/env python3
"""The graded closing prices on disk: one file per game day (12/28). Before, all of them sat in data/state/closes.jsonl.gz, 65 MB, and every
tracker run saved it whole; git kept every copy.

  data/state/closes/<et_date>.jsonl.gz   that day's rows, sorted, with a fixed gzip header
  data/state/closes/index.jsonl          one line per day: {"day", "rows", "sha256"}; sha256 is of the unpacked rows

Rules
  * A save writes only the days that got rows. The rest are not opened for writing, so git stores nothing new for them.
  * A row, once saved, stays as it is. New rows are added next to it; nothing here removes one.
  * Anything missing, damaged or not listed raises StoreError. "No file" is never read as "no history": grade.py would then save a history that
    starts today. To go on after an error, restore the folder from git (git restore --source=<good commit> --staged --worktree -- data/state/closes; plain checkout leaves newer day files behind).
  * Two jobs that save at once: git calls sharp/append_merge.py per file, which calls merge_file() below. A day both changed gets the rows of both.
    Its index line then has the checksums of both sides, "x+y" ("merged, at least this many rows"), because git merges the index without seeing the
    day files. The next tracker run checks such a day row by row and writes one checksum back. Never a blank there: two different merges would look
    the same to git, which then keeps one job's day file next to the other's index line.
  * With only the old single file on disk, ensure() moves it over once: day files first, then the index, then the old file goes. Stopped at any
    point before the index is there, the old file is still whole and the next run starts again.

Usage: python3 sharp/closes_store.py check        read everything, compare with the index
       python3 sharp/closes_store.py join OUT.gz  all days back in one file in the old format (research, or going back)"""
import gzip, hashlib, io, json, os, re, sys, tempfile, zlib

COLS = ['event_id', 'et_date', 'start_utc', 'venue', 'vclass', 'market', 'mclass', 'line', 'side', 'participant', 'open_ts', 'open_implied', 'p_open',
        'close_ts', 'close_implied', 'p_close', 'close_age_min', 'close_limit', 'close_flags', 'p_24h', 'p_6h', 'p_1h', 'outcome', 'push', 'void', 'n_ticks']
KEY = ('event_id', 'venue', 'market', 'line', 'side', 'participant')      # one row each (the primary key of table closes)
FOLDER = 'data/state/closes/'; INDEX = 'index.jsonl'
DAY = re.compile(r'\d{4}-\d{2}-\d{2}')


class StoreError(RuntimeError): pass


def encode(row):
    return json.dumps(dict(zip(COLS, row)), separators=(',', ':'))


def parse(line, where):
    try: r = json.loads(line)
    except ValueError: raise StoreError(f'{where}: a line is not readable: {line[:80]!r}')
    if not isinstance(r, dict) or list(r) != COLS: raise StoreError(f'{where}: a line does not have the {len(COLS)} columns: {line[:80]!r}')
    if not isinstance(r['et_date'], str) or not DAY.fullmatch(r['et_date']): raise StoreError(f"{where}: a row has no game day: {line[:80]!r}")
    return r


def key(r):
    return json.dumps([r[k] for k in KEY])


def keyed(lines, where, day=None):
    """key -> line; stops on a repeated key and on a row that belongs to another day"""
    out = {}
    for l in lines:
        r = parse(l, where); k = key(r)
        if k in out: raise StoreError(f'{where}: two rows for {k}')
        if day and r['et_date'] != day: raise StoreError(f"{where}: holds a row of {r['et_date']}")
        out[k] = l
    return out


def pack(lines):
    """(bytes of the file, sha256 of the rows). The same rows always give the same bytes, in whatever order they come."""
    buf = io.BytesIO(); h = hashlib.sha256()          # line by line: whole-day buffers made the Mac hold 1.4 GB
    with gzip.GzipFile(filename='', mode='wb', fileobj=buf, mtime=0) as f:
        for l in sorted(lines): b = (l + '\n').encode('utf-8'); f.write(b); h.update(b)
    return buf.getvalue(), h.hexdigest()


def unpack(raw, where):
    """(lines, sha256 of the rows)"""
    lines = []; h = hashlib.sha256(); b = b''
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
            for b in f: h.update(b); lines.append(b.rstrip(b'\n').decode('utf-8'))
    except (OSError, EOFError, ValueError, zlib.error) as e: raise StoreError(f'{where}: damaged ({type(e).__name__}: {e})')
    if not b.endswith(b'\n'): raise StoreError(f'{where}: empty or cut off')
    return lines, h.hexdigest()


def read_index(text, where):
    out = {}
    for l in text.splitlines():
        try:
            d = json.loads(l); day, n, sha = d['day'], d['rows'], d['sha256']
            ok = DAY.fullmatch(day) and day not in out and isinstance(n, int) and n > 0 and re.fullmatch(r'[0-9a-f]{64}(\+[0-9a-f]{64})*', sha)
        except (ValueError, KeyError, TypeError): ok = False
        if not ok: raise StoreError(f'{where}: line not readable: {l[:80]!r}')
        out[day] = (n, sha)
    if not out: raise StoreError(f'{where}: empty')
    return out


def index_text(idx):
    return ''.join(json.dumps(dict(day=d, rows=n, sha256=sha)) + '\n' for d, (n, sha) in sorted(idx.items()))


class Store:
    def __init__(self, state_dir):
        self.dir = os.path.join(state_dir, 'closes'); self.index = os.path.join(self.dir, INDEX); self.old = os.path.join(state_dir, 'closes.jsonl.gz')

    def path(self, day): return os.path.join(self.dir, day + '.jsonl.gz')

    def _put(self, path, data):
        tmp = path + '.tmp'
        with open(tmp, 'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)

    def _on_disk(self):
        return {f[:-len('.jsonl.gz')] for f in os.listdir(self.dir) if f.endswith('.jsonl.gz')} if os.path.isdir(self.dir) else set()

    def days(self):
        """{day: (rows, sha256)}, after checking that the folder holds exactly these days"""
        if not os.path.exists(self.index): raise StoreError(f'{self.index} is missing. The graded history is not here; not starting an empty one')
        with open(self.index, encoding='utf-8', errors='replace') as f: idx = read_index(f.read(), self.index)
        have = self._on_disk()
        if set(idx) - have: raise StoreError(f'{self.dir}: day files missing: {sorted(set(idx) - have)}')
        if have - set(idx): raise StoreError(f'{self.dir}: day files that are not in the index: {sorted(have - set(idx))}')
        return idx

    def read_day(self, day, want):
        """that day's lines, checked against its index entry `want`"""
        p = self.path(day)
        with open(p, 'rb') as f: lines, sha = unpack(f.read(), p)
        n, sha_want = want
        if '+' in sha_want:                    # merged by git: no checksum yet, so look at every row
            keyed(lines, p, day)
            if len(lines) < n: raise StoreError(f'{p}: {len(lines)} rows, the index says at least {n}')
        elif sha != sha_want or len(lines) != n: raise StoreError(f'{p}: not the rows the index lists ({len(lines)} rows, index {n})')
        return lines

    def lines(self):
        """every saved row as text, day by day. Reads the old single file while that is all there is (moves.py can run before the tracker does)."""
        if not os.path.exists(self.index) and os.path.exists(self.old): yield from self._old_lines(); return
        for day, want in sorted(self.days().items()): yield from self.read_day(day, want)

    def rows(self):
        for l in self.lines(): yield parse(l, 'closes')

    def _old_lines(self):
        n = 0
        try:
            with gzip.open(self.old, 'rt', encoding='utf-8') as f:
                for l in f:
                    if not l.endswith('\n'): raise StoreError(f'{self.old}: cut off')
                    n += 1; yield l[:-1]
        except (OSError, EOFError, ValueError, zlib.error) as e: raise StoreError(f'{self.old}: damaged ({type(e).__name__}: {e})')
        if not n: raise StoreError(f'{self.old}: empty')

    def _write_day(self, day, lines):
        """write one day; refuses to drop a row that is on disk. Returns its index entry."""
        p = self.path(day); data, sha = pack(lines)
        if os.path.exists(p):
            with open(p, 'rb') as f: was, sha_was = unpack(f.read(), p)
            if sha_was == sha: return len(lines), sha
            gone = set(was) - set(lines)
            if gone: raise StoreError(f'{p}: this save would drop or change {len(gone)} saved rows')
        self._put(p, data)
        return len(lines), sha

    def _write_index(self, idx):
        text = index_text(idx).encode()
        if os.path.exists(self.index):
            with open(self.index, 'rb') as f:
                if f.read() == text: return
        self._put(self.index, text)

    def add(self, lines):
        """Add rows (text, as encode() gives them). Only the days they belong to are written. A row whose key is saved already is left out: the
        saved one stays. Returns {day: rows added}."""
        idx = self.days(); by = {}
        for l in lines: by.setdefault(parse(l, 'new rows')['et_date'], []).append(l)
        done = {}
        for day, new in sorted(by.items()):
            new = keyed(new, f'new rows of {day}'); have = keyed(self.read_day(day, idx[day]), self.path(day), day) if day in idx else {}
            extra = [l for k, l in new.items() if k not in have]
            if not extra: continue
            idx[day] = self._write_day(day, list(have.values()) + extra); done[day] = len(extra)
        self._write_index(idx)
        return done

    def ensure(self):
        """Call before grading: moves the old single file over if that has not been done, and gives merged days their checksum back."""
        for f in os.listdir(self.dir) if os.path.isdir(self.dir) else []:
            if f.endswith('.tmp'): os.remove(os.path.join(self.dir, f))        # a save that was cut off
        if not os.path.exists(self.index):
            if not os.path.exists(self.old): raise StoreError(f'neither {self.dir} nor {self.old} is here. The graded history is missing; not starting an empty one')
            self._migrate(); return
        idx = self.days()
        for day, (n, sha) in idx.items():
            if '+' in sha: L = self.read_day(day, (n, sha)); idx[day] = (len(L), pack(L)[1])
        self._write_index(idx)
        if os.path.exists(self.old):          # stopped right before the last step, or a job with the old code saved once more: keep what is new in it
            got = self._by_day(lambda day, lines: self.add(lines))
            os.remove(self.old); print(f'[closes] old single file: {got[0]} rows looked at, the missing ones added, file removed')

    def _by_day(self, use):
        """Hand the old file to use(day, lines) one day at a time. It is not in day order, so the rows go through temporary files outside the
        repository. Returns (rows, sum of the row hashes): the same for the same rows in any order."""
        n = total = 0; buf = {}; held = 0; days = set()
        with tempfile.TemporaryDirectory(prefix='closes_') as tmp:
            def flush():
                for day, L in buf.items():
                    with open(os.path.join(tmp, day), 'a', encoding='utf-8') as f: f.writelines(l + '\n' for l in L)
                buf.clear()
            for l in self._old_lines():
                day = parse(l, self.old)['et_date']; days.add(day); buf.setdefault(day, []).append(l); n += 1; held += 1; total += row_hash(l)
                if held >= 20_000: flush(); held = 0
            flush()
            for day in sorted(days):
                with open(os.path.join(tmp, day), encoding='utf-8') as f: use(day, [l.rstrip('\n') for l in f])
        return n, total % 2 ** 256

    def _migrate(self):
        os.makedirs(self.dir, exist_ok=True); idx = {}
        def one(day, lines): keyed(lines, f'{self.old}, {day}'); idx[day] = self._write_day(day, lines)
        want = self._by_day(one); stray = self._on_disk() - set(idx)
        if stray: raise StoreError(f'{self.dir}: has days the old file does not: {sorted(stray)}, and no index')
        n = total = 0
        for day in idx:                         # read back from disk before the old file goes
            for l in self.read_day(day, idx[day]): n += 1; total += row_hash(l)
        if (n, total % 2 ** 256) != want: raise StoreError(f'moving to day files: {want[0]} rows in, {n} out, or not the same rows. The old file is untouched')
        self._write_index(idx); os.remove(self.old)
        print(f'[closes] moved {n} rows from one file to {len(idx)} day files')

    def join(self, out):
        n = 0; tmp = out + '.tmp'          # only a complete file gets the name: `out` may be the old file itself, and a short one would be believed
        with open(tmp, 'wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as f:
            for l in self.lines(): f.write((l + '\n').encode('utf-8')); n += 1
        os.replace(tmp, out)
        return n


def row_hash(line):
    return int.from_bytes(hashlib.sha256(line.encode('utf-8')).digest(), 'big')


# ---- two jobs saved at once: called by sharp/append_merge.py for every path under FOLDER
def merge_file(path, O, A, B):
    """bytes of the base, main and this job's version -> merged bytes. Raises when a side can't be read (git then keeps the conflict and the
    push fails)."""
    name = path[len(FOLDER):]
    if name == INDEX: return merge_index(O, A, B)
    day = name[:-len('.jsonl.gz')]
    side = lambda raw, who: keyed(unpack(raw, f'{path} ({who})')[0], f'{path} ({who})', day)
    a, b = side(A, 'main'), side(B, 'this job'); o = side(O, 'base') if O else {}
    out = {**b, **a}                            # rows of both; for the same row the one already on main stays
    out.update({k: b[k] for k in o.keys() & a.keys() & b.keys() if a[k] == o[k]})      # unless only this job changed it
    for k in o.keys() - out.keys(): out[k] = o[k]
    return pack(out.values())[0]


def merge_index(O, A, B):
    side = lambda raw, who: read_index(raw.decode('utf-8'), f'{FOLDER}{INDEX} ({who})')
    a, b = side(A, 'main'), side(B, 'this job'); o = side(O, 'base') if O else {}
    out = {**o, **b, **a}
    for d in a.keys() & b.keys():
        if a[d] == b[d] or b[d] == o.get(d): continue
        out[d] = b[d] if a[d] == o.get(d) else (max(a[d][0], b[d][0]), '+'.join(sorted({*a[d][1].split('+'), *b[d][1].split('+')})))
    return index_text(out).encode()


def main(argv):
    s = Store(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'state'))
    if argv[1:] == ['check']:
        n = 0
        for day, want in sorted(s.days().items()): n += len(keyed(s.read_day(day, want), s.path(day), day))
        print(f'[closes] ok: {n} rows, {len(s.days())} days')
    elif len(argv) == 3 and argv[1] == 'join': print(f'[closes] {s.join(argv[2])} rows written to {argv[2]}')
    else: print(__doc__); return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
