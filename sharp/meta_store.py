#!/usr/bin/env python3
"""Size-capped Polymarket market-metadata cache (12/9, Sean OK: cap data/polymarket/_sharp_meta.json).

The cache (conditionId -> question, type, line, outcomes, tokens, start, slug, title) was one JSON file rewritten in full every 5 minutes.
It reached 48 MB by 12/9 (about 28 MB a month), and full rewrites are not covered by the gz log rotation (sharp/log_rotate.py).

Layout now:
  data/polymarket/_sharp_meta.json            HOT: entries that are new or recent. Rewritten every run, kept under HOT_MAX bytes.
  data/polymarket/_sharp_meta_parts/<P>.json  ARCHIVE: entries rolled out of the hot file, never rewritten after the roll except to add
                                              more entries of the same part. <P> = ISO week of the game start (2026-W47) for entries
                                              with a start, nostart-<YYYY-MM-DD> (day of the roll) for stubs and entries with no start.
Readers call load(path): parts first, then the hot file on top, so the merged dict is exactly the old single-file cache.
The writer calls save(path, meta): only entries that differ from the archive go to the hot file; when the hot file would pass HOT_MAX
it rolls every entry whose game started more than KEEP_DAYS ago (and every no-start entry) into the parts.
"""
import os, json, glob, datetime as dt

HOT_MAX = 15_000_000           # bytes; the hot file rolls past this (CI size guard fails at 80 MB, log rotation at 45 MB)
KEEP_DAYS = 3                  # entries whose game started within this many days stay hot when rolling
PART_MAX = 40_000_000          # a single part never grows past this; a full part continues in <P>.2, <P>.3, ...
SEP = (',', ':')
_cache = {}


def parts_dir(path):
    return path[:-5] + '_parts' if path.endswith('.json') else path + '_parts'


def _sig(files):
    out = []
    for f in files:
        try: s = os.stat(f); out.append((f, s.st_mtime_ns, s.st_size))
        except OSError: out.append((f, None, None))
    return tuple(out)


def _part_files(path):
    return sorted(glob.glob(os.path.join(parts_dir(path), '*.json')))


def load_archive(path):
    A = {}
    for f in _part_files(path):
        A.update(json.load(open(f)))
    return A


def load(path):
    """Merged cache: archive parts, then the hot file on top. Same dict the single 48 MB file used to hold. Cached per file signature."""
    files = _part_files(path) + [path]
    sig = _sig(files)
    hit = _cache.get(path)
    if hit and hit[0] == sig: return hit[1]
    M = {}
    for f in files[:-1]: M.update(json.load(open(f)))
    if os.path.exists(path): M.update(json.load(open(path)))
    _cache[path] = (sig, M)
    return M


def _start_ts(v):
    s = v.get('start') if isinstance(v, dict) else None
    if not s: return None
    try: return dt.datetime.fromisoformat(str(s).replace(' ', 'T').replace('+00', '+00:00').replace('Z', '+00:00')).timestamp()
    except Exception: return None


def _part_name(v, now):
    t = _start_ts(v)
    if t is None: return 'nostart-' + dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime('%Y-%m-%d')
    y, w, _ = dt.datetime.fromtimestamp(t, dt.timezone.utc).isocalendar()
    return f'{y}-W{w:02d}'


def _atomic_dump(obj, f):
    tmp = f + '.tmp'
    with open(tmp, 'w') as fh: json.dump(obj, fh, separators=SEP)
    os.replace(tmp, f)


def _add_to_part(pd, name, entries):
    """Add entries to part <name>, continuing in <name>.2, .3 ... when a part would pass PART_MAX."""
    k = 1
    while entries:
        f = os.path.join(pd, name + ('' if k == 1 else f'.{k}') + '.json')
        cur = json.load(open(f)) if os.path.exists(f) else {}
        size = len(json.dumps(cur, separators=SEP))
        if size >= PART_MAX: k += 1; continue
        moved = []
        for key, v in entries.items():
            n = len(json.dumps({key: v}, separators=SEP))
            if cur and size + n > PART_MAX: break
            cur[key] = v; size += n; moved.append(key)
        for key in moved: entries.pop(key)
        _atomic_dump(cur, f)
        k += 1


def save(path, meta, now=None, hot_max=None, keep_days=None):
    """Write the hot file (entries that differ from the archive); roll old entries into parts when the hot file passes HOT_MAX.
    Returns a short status string for the job log."""
    now = now if now is not None else dt.datetime.now(dt.timezone.utc).timestamp()
    hot_max = HOT_MAX if hot_max is None else hot_max
    keep_days = KEEP_DAYS if keep_days is None else keep_days
    A = load_archive(path)
    hot = {k: v for k, v in meta.items() if A.get(k, None) != v or k not in A}
    s = json.dumps(hot, separators=SEP)
    rolled = 0
    if len(s) > hot_max:
        cut = now - keep_days * 86400
        by_part = {}
        for k, v in list(hot.items()):
            t = _start_ts(v)
            if t is None or t < cut:
                by_part.setdefault(_part_name(v, now), {})[k] = v
        pd = parts_dir(path); os.makedirs(pd, exist_ok=True)
        for name, E in sorted(by_part.items()):
            rolled += len(E)
            keys = list(E)
            _add_to_part(pd, name, E)
            for k in keys: hot.pop(k, None)
    _atomic_dump(hot, path)
    _cache.pop(path, None)
    return f'meta: {len(hot)} hot ({os.path.getsize(path) / 1e6:.1f} MB), {len(A) + rolled} archived' + (f', rolled {rolled}' if rolled else '')


if __name__ == '__main__':          # python3 sharp/meta_store.py [path]: sizes of the hot file and parts
    import sys
    p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'polymarket', '_sharp_meta.json')
    for f in _part_files(p) + [p]:
        if os.path.exists(f): print(f'{os.path.getsize(f) / 1e6:8.2f} MB  {f}')
    print(len(load(p)), 'entries merged')
