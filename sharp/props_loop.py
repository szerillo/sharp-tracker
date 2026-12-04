#!/usr/bin/env python3
"""Props fast path (12/4, Sean's target: late prop lines reach the auto-bettor in minutes, not 35-47).

Runs the unchanged sharp/props_live.py every PROPS_EVERY seconds for up to PROPS_LOOP_MIN minutes in a tiny job (.github/workflows/props.yml),
and pushes data/state/props_live.json + props_paper.jsonl to main as soon as they change. Before: the props step sat inside the 22-minute
signals run (about 8 minutes in), and the auto-bettor read the published Pages copy (published every 20 minutes): flag to Pages p50 35 min,
p95 47 (12/1-12/4). The auto-bettor should read main directly (GitHub contents API, conditional request), not Pages.

Gating: when nothing starts soon the job makes one idle pass (grades finished props, refreshes 'built'; no odds calls) and exits.
Otherwise an iteration runs props_live when an NBA / NHL / NFL game in data/<sport>/schedule.json starts within PROPS_LOOKAHEAD_MIN
(default 65; props_live itself prices a game only 9-60 minutes out). The loop exits early once nothing starts within that horizon, so a
run fired outside the slate costs seconds and no Odds API credits.
Pushes when the open rows change (new or gone), else every 10 minutes as a heartbeat. Each iteration appends a timing line to data/state/props_cycle.jsonl (start, end, push, rows new / open) for the latency read.
Usage: python3 sharp/props_loop.py  (env: ODDS_API_KEY; optional PROPS_EVERY, PROPS_LOOP_MIN, PROPS_LOOKAHEAD_MIN, PROPS_NO_PUSH)"""
import datetime as dt, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
SD = os.path.join(ROOT, 'data', 'state')
FILES = ['data/state/props_live.json', 'data/state/props_paper.jsonl']
CYCLE = os.path.join(SD, 'props_cycle.jsonl')
SPORTS = ('nba', 'nhl', 'nfl')


def utc(): return dt.datetime.now(dt.timezone.utc)


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def parse(s):
    s = s.replace('Z', '+00:00')
    if len(s) == 16 + 6: s = s[:16] + ':00' + s[16:]      # 2026-12-04T00:10+00:00
    return dt.datetime.fromisoformat(s)


def games_soon(now, horizon_min, root=ROOT):
    """Starts within (now, now + horizon] across the props sports (data/<sport>/schedule.json)."""
    n = 0
    for sp in SPORTS:
        try: S = json.load(open(os.path.join(root, 'data', sp, 'schedule.json')))
        except Exception: continue
        for e in S.values():
            try: st = parse(e['start'])
            except Exception: continue
            if now < st <= now + dt.timedelta(minutes=horizon_min): n += 1
    return n


def open_rows(root=ROOT):
    try: d = json.load(open(os.path.join(root, 'data', 'state', 'props_live.json')))
    except Exception: return set()
    return {r.get('key') or json.dumps(r, sort_keys=True) for r in d.get('rows') or []}


def git(*a, check=False): return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=check)


def push(msg):
    """Commit the props files and push to main (row logs merge row by row; props_live.json is ours alone). True when pushed."""
    git('add', *FILES, CYCLE.replace(ROOT + '/', ''))
    if git('diff', '--cached', '--quiet').returncode == 0: return False
    git('commit', '-q', '-m', msg)
    for i in range(5):
        if git('pull', '-q', '--rebase', '-X', 'theirs', '--no-tags', 'origin', 'main').returncode == 0 and git('push', '-q').returncode == 0:
            return True
        git('rebase', '--abort'); time.sleep(3 + 2 * i)
    print('[props_loop] push failed after 5 tries'); return False


def loop(run_props, push_fn, now_fn=utc, sleep_fn=time.sleep, every=120, minutes=55, lookahead=65, root=ROOT, heartbeat=600):
    end = now_fn() + dt.timedelta(minutes=minutes); cycles = []; last_push = None
    while now_fn() < end:
        t0 = now_fn()
        soon = games_soon(t0, lookahead, root)
        if not soon:
            # idle: one pass to grade finished props and refresh 'built' (no game in props_live's window, so no Odds API credits)
            if not cycles:
                ok = run_props(); push_fn(f'props {iso(now_fn())} (idle pass)'); cycles.append(dict(start=iso(t0), idle=True, ok=bool(ok)))
            print(f'[props_loop] {iso(t0)} no NBA/NHL/NFL start within {lookahead} min: done'); break
        before = open_rows(root)
        ok = run_props()
        after = open_rows(root); t1 = now_fn()
        new, gone = len(after - before), len(before - after)
        rec = dict(start=iso(t0), end=iso(t1), games_soon=soon, ok=bool(ok), new_rows=new, gone_rows=gone, open_rows=len(after))
        with open(os.path.join(root, 'data', 'state', 'props_cycle.jsonl'), 'a') as f: f.write(json.dumps(rec) + '\n')
        due = new or gone or last_push is None or (t1 - last_push).total_seconds() >= heartbeat   # rows changed, or a 10-minute heartbeat
        pushed = push_fn(f'props {iso(t1)}') if due else False
        if pushed: last_push = now_fn()
        rec['pushed'] = iso(last_push) if pushed else None
        cycles.append(rec)
        print(f"[props_loop] {rec}")
        left = every - (now_fn() - t0).total_seconds()
        if left > 0 and now_fn() + dt.timedelta(seconds=left) < end: sleep_fn(left)
        elif now_fn() + dt.timedelta(seconds=max(left, 0)) >= end: break
    return cycles


def run_props_live():
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'sharp', 'props_live.py')], cwd=ROOT)
    return r.returncode == 0


def main():
    e = os.environ
    push_fn = (lambda m: False) if e.get('PROPS_NO_PUSH') else push
    loop(run_props_live, push_fn, every=int(e.get('PROPS_EVERY', 120)), minutes=float(e.get('PROPS_LOOP_MIN', 55)),
         lookahead=float(e.get('PROPS_LOOKAHEAD_MIN', 65)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
