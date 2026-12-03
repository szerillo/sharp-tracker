#!/usr/bin/env python3
"""Feed health for the outside data the board depends on (12/3, Sean approved from Kirk's ESPN risk audit).

ESPN reportedly started blocking datacenter IPs (GitHub Actions). Every ESPN fetcher here treats a blocked or failed response as "no
data", so a block would be silent: runs green, new games missing, bets ungraded. This module makes it loud, without touching each fetcher:

  record   tools/fetch_health/sitecustomize.py wraps urllib.request.urlopen in every Python step of a job (PYTHONPATH + FETCH_HEALTH_LOG),
           and appends one line per request to a watched host: source, status, outcome (ok / blocked / http_error / error / not_json / empty).
  gate     after the job's fetchers ran: summarize the run, update data/state/fetch_health_<job>.json (last good time per source, "stale since"),
           print. `--exit` returns 1 when a source is failing, so the job goes red (the job's last step, after its commit).
  The board audit (sharp/audit.py) reads those files: a failing source becomes a red banner on every board page ("ESPN data stale since
  <time>") and the existing phone alert (ntfy) on the first failing run.

What counts as failing. A blocked request (401 / 403 / 429 / 451), any other HTTP error, a network error, a 200 that is not JSON (a
challenge page) or a 200 with an empty body. An empty slate is NOT a failure: ESPN answers an off-day scoreboard with 200 and valid JSON
holding no events, so off-days never trip it. A source is failing when, in one run, it made at least MIN_REQ requests and at least
FAIL_SHARE of them failed, or it made at least 2 and every one failed. Normal runs see a handful of timeouts at most (retries are recorded
too, so a request that failed once then succeeded counts one failure and one success).
Usage: python3 -m sharp.fetch_health gate [--job NAME] [--exit]   |   python3 -m sharp.fetch_health check --job NAME"""
import collections, datetime as dt, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
SD = os.path.join(ROOT, 'data', 'state')
MIN_REQ, FAIL_SHARE = 5, 0.5
BLOCKED = (401, 403, 429, 451)
# host suffix -> source name shown on the board
WATCH = {'espn.com': 'ESPN', 'espn.go.com': 'ESPN', 'pinnacle.com': 'Pinnacle', 'actionnetwork.com': 'Action Network'}
FIX = {'ESPN': 'new games, schedules and final scores (grading) stop', 'Pinnacle': 'fair prices and the sharp/stale signals stop',
       'Action Network': 'book prices and links stop'}


def watch():
    W = dict(WATCH)                       # tests add a local host: FETCH_HEALTH_EXTRA_HOSTS='127.0.0.1=ESPN'
    for kv in (os.environ.get('FETCH_HEALTH_EXTRA_HOSTS') or '').split(','):
        if '=' in kv: k, v = kv.split('=', 1); W[k.strip()] = v.strip()
    return W


def source(url):
    try: host = (url.split('://', 1)[1].split('/', 1)[0].split(':')[0]).lower()
    except Exception: return None
    for suf, name in watch().items():
        if host == suf or host.endswith('.' + suf): return name
    return None


def outcome(status=None, ctype=None, length=None, exc=None):
    if exc is not None: return 'error'
    if status in BLOCKED: return 'blocked'
    if status is None or status >= 400: return 'http_error'
    if length == 0: return 'empty'
    if ctype and 'json' not in ctype.lower() and 'javascript' not in ctype.lower(): return 'not_json'
    return 'ok'


def log_path(): return os.environ.get('FETCH_HEALTH_LOG')


def write(rec, path=None):
    path = path or log_path()
    if not path: return
    try:
        with open(path, 'a') as f: f.write(json.dumps(rec) + '\n')
    except Exception: pass


def install(path=None):
    """Wrap urllib.request.urlopen so every request to a watched host is recorded. Safe to call twice; never changes what the caller sees."""
    import urllib.request, urllib.error
    if getattr(urllib.request.urlopen, '_fetch_health', False): return
    orig = urllib.request.urlopen

    def urlopen(url, *a, **k):
        u = url if isinstance(url, str) else getattr(url, 'full_url', '')
        src = source(u)
        if not src: return orig(url, *a, **k)
        t = time.time()
        try:
            r = orig(url, *a, **k)
        except urllib.error.HTTPError as e:
            write(dict(t=round(t), src=src, status=e.code, out=outcome(status=e.code), path=u.split('?')[0][:120]), path); raise
        except Exception as e:
            write(dict(t=round(t), src=src, status=None, out='error', err=type(e).__name__, path=u.split('?')[0][:120]), path); raise
        try:
            st = getattr(r, 'status', None) or r.getcode(); ct = r.headers.get('Content-Type'); ln = r.headers.get('Content-Length')
            ln = int(ln) if ln not in (None, '') else None
        except Exception: st, ct, ln = 200, None, None
        write(dict(t=round(t), src=src, status=st, out=outcome(status=st, ctype=ct, length=ln), path=u.split('?')[0][:120]), path)
        return r
    urlopen._fetch_health = True
    urllib.request.urlopen = urlopen


def summarize(recs):
    S = collections.defaultdict(lambda: collections.Counter())
    for r in recs: S[r['src']][r['out']] += 1
    out = {}
    for src, c in S.items():
        n = sum(c.values()); bad = n - c['ok']
        failing = (n >= MIN_REQ and bad / n >= FAIL_SHARE) or (n >= 2 and bad == n)
        out[src] = dict(requests=n, failed=bad, share=round(bad / n, 3) if n else 0.0, failing=failing, outcomes=dict(c))
    return out


def read_log(path):
    try: return [json.loads(l) for l in open(path) if l.strip()]
    except Exception: return []


def gate(job, path=None, now=None, out_dir=SD):
    now = now or dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    run = summarize(read_log(path or log_path() or ''))
    fp = os.path.join(out_dir, f'fetch_health_{job}.json')
    try: prev = json.load(open(fp))
    except Exception: prev = {}
    srcs = dict(prev.get('sources') or {})
    for src, s in run.items():
        p = srcs.get(src) or {}
        s['last_ok'] = now if not s['failing'] else p.get('last_ok')
        s['stale_since'] = None if not s['failing'] else (p.get('stale_since') or now)
        srcs[src] = s
    for src, p in srcs.items():          # a source this run never touched keeps its last state, marked as not seen this run
        if src not in run: p['seen_this_run'] = False
    doc = dict(job=job, built=now, sources=srcs, failing=sorted(k for k, v in srcs.items() if v.get('failing') and v.get('seen_this_run', True)))
    os.makedirs(out_dir, exist_ok=True)
    json.dump(doc, open(fp, 'w'), indent=1)
    return doc


def audit_lines(state_dir=SD):
    """For sharp/audit.py: one line per failing source across every job's file (newest stale_since wins per source)."""
    import glob
    worst = {}
    for fp in sorted(glob.glob(os.path.join(state_dir, 'fetch_health_*.json'))):
        try: d = json.load(open(fp))
        except Exception: continue
        for src, s in (d.get('sources') or {}).items():
            if not s.get('failing') or s.get('seen_this_run') is False: continue
            w = worst.get(src)
            if not w or (s.get('stale_since') or '') < (w['since'] or ''):
                worst[src] = dict(since=s.get('stale_since'), job=d.get('job'), failed=s.get('failed'), requests=s.get('requests'), outcomes=s.get('outcomes'))
    return [f"{src} data stale since {(w['since'] or '?').replace('T', ' ')[:16]} UTC ({w['failed']} of {w['requests']} requests failed in the "
            f"{w['job']} job: {', '.join(f'{k} {v}' for k, v in sorted((w['outcomes'] or {}).items()) if k != 'ok')}); {FIX.get(src, '')}"
            for src, w in sorted(worst.items())]


def main():
    a = sys.argv[1:]
    if a and a[0] == 'check':            # the job's last step: red if this job's file says a source is failing
        job = a[a.index('--job') + 1] if '--job' in a else 'local'
        try: d = json.load(open(os.path.join(SD, f'fetch_health_{job}.json')))
        except Exception: return 0
        if d.get('failing'): print(f"::error::Feed blocked or failing in this run: {', '.join(d['failing'])}"); return 1
        return 0
    if not a or a[0] != 'gate': print(__doc__); return 2
    job = a[a.index('--job') + 1] if '--job' in a else (os.environ.get('GITHUB_WORKFLOW') or 'local').split(' ')[0]
    doc = gate(job)
    for src, s in sorted(doc['sources'].items()):
        print(f"[fetch_health] {job} {src}: {s.get('requests')} requests, {s.get('failed')} failed {s.get('outcomes')}" + (' FAILING' if s.get('failing') else ''))
    if doc['failing']:
        print(f"::error::Feed blocked or failing: {', '.join(doc['failing'])} (see data/state/fetch_health_{job}.json)")
        if '--exit' in a: return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
