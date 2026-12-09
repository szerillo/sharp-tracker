#!/usr/bin/env python3
"""Keep an append-only row log under GitHub's 100 MB per-file limit (12/9: data/cfb/weather/msw.jsonl reached 100.00 MB and GitHub
rejected every prices push from 16:43 UTC; the snap job failed at its commit step until this rotation landed).

rotate(path): when the log is over MAX_BYTES, rows older than KEEP_DAYS (by their 'ts') move to <dir>/<stem>_archive/<stem>_<date>.jsonl.gz
and only the recent rows stay in the live file. Readers that need the live window (systems.py: the latest forecast for an upcoming game)
keep reading the live file; readers that need the full history (wx_accuracy.py) use rows(path), which reads the archives then the live file.
Every row ends up in exactly one place, so nothing is double-counted."""
import datetime as dt
import glob
import gzip
import json
import os

MAX_BYTES = 50 * 1024 * 1024     # GitHub warns at 50 MB and refuses at 100 MB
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
