#!/usr/bin/env python3
"""Keep an append-only row log under GitHub's 100 MB per-file limit (12/9: data/cfb/weather/msw.jsonl reached 100.00 MB and GitHub
rejected every prices push from 16:43 UTC; the snap job failed at its commit step until this rotation landed).

rotate(path): when the log is over MAX_BYTES, rows older than KEEP_DAYS (by their 'ts') move to <dir>/<stem>_archive/<stem>_<date>.jsonl.gz
and only the recent rows stay in the live file. Readers that need the live window (systems.py: the latest forecast for an upcoming game)
keep reading the live file; readers that need the full history (wx_accuracy.py) use rows(path), which reads the archives then the live file.
Every row ends up in exactly one place, so nothing is double-counted."""
import datetime as dt
import fnmatch
import glob
import gzip
import json
import os

MAX_BYTES = 45_000_000           # GitHub warns at 50 MB and refuses at 100 MB (12/9: was 50 MiB = 52.4 MB, over the 50 MB warning)
PART_MAX = 45_000_000            # gz append logs: the live file closes into a part past this size (rotate_gz)
KEEP_DAYS = 10                    # the live window: games inside 7 days plus a few days after kickoff


def _ts(line):
    try: s = json.loads(line).get('ts') or ''
    except Exception: return None
    try: return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception: return None


def archive_dir(path):
    stem = os.path.basename(path).rsplit('.jsonl', 1)[0]
    return os.path.join(os.path.dirname(path), stem + '_archive'), stem


def rotate(path, max_bytes=MAX_BYTES, keep_days=KEEP_DAYS, now=None):
    """Returns the number of rows moved to the archive (0 when the file is under the limit)."""
    if not os.path.exists(path) or os.path.getsize(path) <= max_bytes: return 0
    now = now or dt.datetime.now(dt.timezone.utc); cut = now - dt.timedelta(days=keep_days)
    old, keep = [], []
    with open(path) as f:
        for line in f:
            if not line.strip(): continue
            t = _ts(line)
            (old if (t is not None and t < cut) else keep).append(line if line.endswith('\n') else line + '\n')
    if not old: return 0
    d, stem = archive_dir(path); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"{stem}_{now.strftime('%Y-%m-%dT%H%M')}.jsonl.gz")
    with gzip.open(out, 'wt') as g: g.writelines(old)
    tmp = path + '.tmp'
    with open(tmp, 'w') as f: f.writelines(keep)
    os.replace(tmp, path)
    print(f"[log_rotate] {path}: {len(old)} rows older than {keep_days}d -> {out}; {len(keep)} rows stay live")
    return len(old)


def rows(path):
    """Every line of the log, archives first (oldest first), then the live file."""
    d, stem = archive_dir(path)
    for a in sorted(glob.glob(os.path.join(d, stem + '_*.jsonl.gz'))):
        with gzip.open(a, 'rt') as g:
            yield from g
    if os.path.exists(path):
        with open(path) as f:
            yield from f


# ---- gz append logs (12/9: data/oddsapi/compact/soccer.jsonl.gz 92 MB, tennis kalshi/poly trades 80 MB per shard) ----------------------
# Layout: <dir>/<stem>.jsonl.gz is the live file (appends go here); closed parts live in <dir>/<stem>_parts/<stem>.pNNN.jsonl.gz.
# Write order = parts p001, p002, ... then the live file. A gz file can't be trimmed in place, so rotation renames the full live file
# into the next part (no rewrite, nothing re-compressed) and the next append starts a fresh live file. Readers use parts(path) /
# gz_lines(path) instead of opening the live file alone.

def parts_dir(path):
    stem = os.path.basename(path).rsplit('.jsonl', 1)[0]
    return os.path.join(os.path.dirname(path), stem + '_parts'), stem


def _part_no(p):
    try: return int(os.path.basename(p).rsplit('.p', 1)[1].split('.', 1)[0])
    except Exception: return 10 ** 9


def parts(path):
    """The files of a gz log in write order: closed parts (oldest first), then the live file if it exists."""
    d, stem = parts_dir(path)
    out = sorted(glob.glob(os.path.join(d, stem + '.p*.jsonl.gz')), key=_part_no)
    if os.path.exists(path): out.append(path)
    return out


iter_parts = parts


def gz_lines(path):
    """Drop-in for gzip.open(path, 'rt') over every part then the live file. A truncated gz part (a job killed mid-write) ends that part
    only, as it ended the whole file before."""
    for p in parts(path):
        try:
            with gzip.open(p, 'rt') as fh:
                yield from fh
        except (EOFError, OSError):
            continue


def live_paths(pattern):
    """glob(pattern) for live gz logs, plus logs that currently exist only as parts (rotated, nothing appended since). Sorted."""
    found = set(glob.glob(pattern))
    for d in glob.glob(os.path.join(os.path.dirname(pattern), '*_parts')):
        stem = os.path.basename(d)[:-len('_parts')]
        live = os.path.join(os.path.dirname(d), stem + '.jsonl.gz')
        if fnmatch.fnmatch(os.path.basename(live), os.path.basename(pattern)) and parts(live): found.add(live)
    return sorted(found)


def rotate_gz(path, max_bytes=None):
    """Call before appending to a gz log. Past max_bytes (default PART_MAX), the live file becomes the next part. Returns the new part path or None."""
    max_bytes = PART_MAX if max_bytes is None else max_bytes
    if not os.path.exists(path) or os.path.getsize(path) <= max_bytes: return None
    d, stem = parts_dir(path); os.makedirs(d, exist_ok=True)
    have = [_part_no(p) for p in parts(path) if p != path]
    dst = os.path.join(d, f"{stem}.p{(max(have) if have else 0) + 1:03d}.jsonl.gz")
    os.replace(path, dst)
    print(f"[log_rotate] {path}: {os.path.getsize(dst)} bytes -> {dst}")
    return dst


def split_gz(path, sources=None, max_bytes=None):
    """One-time re-chunk: the decompressed lines of `sources` (default parts(path)) in order, rewritten as parts of at most ~max_bytes
    compressed each, the last chunk as the live file. Line bytes and order are unchanged; the source files that aren't reused are removed.
    Returns (lines, [files])."""
    import shutil, tempfile
    max_bytes = PART_MAX if max_bytes is None else max_bytes
    sources = list(sources or parts(path)); d, stem = parts_dir(path)
    tmpd = tempfile.mkdtemp(prefix=stem + '_split_', dir=os.path.dirname(path) or '.')
    chunks, n = [], 0
    raw = gz = None

    def start():
        nonlocal raw, gz
        raw = open(os.path.join(tmpd, f'c{len(chunks) + 1:03d}'), 'wb'); chunks.append(raw.name)
        gz = gzip.GzipFile(filename='', mode='wb', fileobj=raw, compresslevel=9, mtime=0)

    margin = min(1_000_000, max_bytes // 10)       # zlib holds output back: sync-flush every `margin` input bytes so raw.tell() is exact,
    pending = 0                                    # and close the chunk once it is within `margin` of the cap
    start()
    for s in sources:
        with gzip.open(s, 'rb') as fh:
            for line in fh:
                if pending >= margin:
                    gz.flush(); pending = 0
                    if raw.tell() >= max_bytes - margin:
                        gz.close(); raw.close(); start()
                gz.write(line); n += 1; pending += len(line)
    gz.close(); raw.close()
    for s in sources: os.remove(s)
    if len(chunks) > 1: os.makedirs(d, exist_ok=True)
    out = []
    for i, c in enumerate(chunks[:-1], 1):
        dst = os.path.join(d, f'{stem}.p{i:03d}.jsonl.gz'); os.replace(c, dst); out.append(dst)
    os.replace(chunks[-1], path); out.append(path)
    shutil.rmtree(tmpd, ignore_errors=True)
    if os.path.isdir(d) and not os.listdir(d): os.rmdir(d)
    return n, out


def dated_target(path, max_bytes=None):
    """Write target for a dated append file read by a sorted glob of its directory (data/novig/catalog/<name>.jsonl.gz, 12/9:
    history-2026-10-29.jsonl.gz reached 57 MB in one backfill day). Returns path while it is under max_bytes, else the first sibling
    <name>.p2 .. <name>.p9 .jsonl.gz under it (sorted() puts <name>.jsonl.gz before <name>.pN.jsonl.gz, so later rows still win);
    past p9 it keeps appending to p9 (8 x 45 MB of one day is far past any day seen)."""
    max_bytes = PART_MAX if max_bytes is None else max_bytes
    base = path[:-len('.jsonl.gz')]
    for p in [path] + [f'{base}.p{i}.jsonl.gz' for i in range(2, 10)]:
        if not os.path.exists(p) or os.path.getsize(p) <= max_bytes: return p
    return f'{base}.p9.jsonl.gz'
