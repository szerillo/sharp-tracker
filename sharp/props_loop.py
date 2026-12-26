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
Usage: python3 sharp/props_loop.py  (env: ODDS_API_KEY; optional PROPS_EVERY, PROPS_FAST_EVERY, PROPS_FAST=0, PROPS_LOOP_MIN, PROPS_LOOKAHEAD_MIN, PROPS_NO_PUSH)"""
import datetime as dt, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
# 12/25 (review r1): the job starts this file as `python3 sharp/props_loop.py`, so only sharp/ is on the path and `from sharp import ...`
# inside this process failed every time (caught and printed, exit 0). That is why the prop news log has never written a record since
# Dec 19, and it would have kept the Kalshi reference stamp from ever running. props_live.py runs as its own process and was never hit.
if ROOT not in sys.path: sys.path.insert(0, ROOT)
SD = os.path.join(ROOT, 'data', 'state')
FILES = ['data/state/props_live.json', 'data/state/props_paper.jsonl', 'data/state/props_paper_lanes.jsonl',   # 12/9: + paper lanes log
         'data/state/props_threes_3h.jsonl',   # 12/16 (Sean): NBA threes 3-hour window, paper only (sharp/props_threes_3h.py)
         'data/state/props_paper_1217.jsonl', 'data/state/props_threes_tags_1217.jsonl',   # 12/17 (Sean): nine paper lanes (sharp/props_paper_1217.py)
         'data/state/prop_news_log.jsonl',   # 12/19 (Sean): news at each NBA / NHL prop flag, logging only (sharp/prop_news_log.py)
         'data/state/props_precheck.json',   # 12/20 (Sean): prop queue + T-90 pre-check, page only (sharp/props_precheck.py)
         'data/state/props_recheck.jsonl',   # 12/23 (Sean): every edge recheck, research log only (sharp/props_recheck.py)
         'data/state/props_kalshi_ref.jsonl']   # 12/25: Kalshi midpoint + both quote times at each prop flag, paper only (sharp/props_kalshi_ref.py)
CYCLE = os.path.join(SD, 'props_cycle.jsonl')
SPORTS = ('nba', 'nhl', 'nfl', 'mlb')      # 12/17: + mlb for the paper strikeouts lane (skipped while data/mlb/schedule.json is absent)
# 12/19 (Sean): check every PROPS_FAST_EVERY (120 s) instead of PROPS_EVERY while a live-props game (props_live PLAN: NBA / NHL / NFL)
# starts 45-61 minutes from now, i.e. its first ~15 minutes inside props_live's 1-hour window. Read from data/<sport>/schedule.json only
# (no extra Odds API calls). PROPS_FAST=0 disables; never fast when the Odds API credits left are known and below FAST_MIN_CREDITS.
FAST_SPORTS = ('nba', 'nhl', 'nfl')
FAST_WINDOW = (45, 61)
FAST_MIN_CREDITS = 200_000


def utc(): return dt.datetime.now(dt.timezone.utc)


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def parse(s):
    s = s.replace('Z', '+00:00')
    if len(s) == 16 + 6: s = s[:16] + ':00' + s[16:]      # 2026-12-04T00:10+00:00
    return dt.datetime.fromisoformat(s)


def games_soon(now, horizon_min, root=ROOT, sports=SPORTS, lo_min=0):
    """Starts within (now + lo_min, now + horizon] across the props sports (data/<sport>/schedule.json)."""
    n = 0
    for sp in sports:
        try: S = json.load(open(os.path.join(root, 'data', sp, 'schedule.json')))
        except Exception: continue
        for e in S.values():
            try: st = parse(e['start'])
            except Exception: continue
            if now + dt.timedelta(minutes=lo_min) < st <= now + dt.timedelta(minutes=horizon_min): n += 1
    return n


def open_rows(root=ROOT):
    try: d = json.load(open(os.path.join(root, 'data', 'state', 'props_live.json')))
    except Exception: return set()
    return {r.get('key') or json.dumps(r, sort_keys=True) for r in d.get('rows') or []}


def verdicts(root=ROOT):
    """12/23 (Sean, edge recheck): key -> (ok, state, t) of the row's latest recheck on the board. ANY change (a new recheck time, a
    flip, a state change such as 'Pinnacle pulled the line') pushes at once: the placers read the pushed board and refuse a verdict more
    than 12 min old (tools/betting/autobet_scope.RECHECK_MAX_AGE_MIN), so a row rechecked this pass must reach main this pass."""
    try: d = json.load(open(os.path.join(root, 'data', 'state', 'props_live.json')))
    except Exception: return {}
    out = {}
    for r in d.get('rows') or []:
        v = r.get('recheck') if isinstance(r.get('recheck'), dict) else {}
        out[r.get('key')] = (v.get('ok'), v.get('state'), v.get('t'))
    return out


def paper_keys(root=ROOT):
    """12/17: keys of the nine paper lanes' log (sharp/props_paper_1217.py); a new key pushes at once so the local fill-reality check
    (tools/betting/paper_fill_reality.py) sees the row minutes after its flag, not at the 10-minute heartbeat."""
    try: return {json.loads(l).get('key') for l in open(os.path.join(root, 'data', 'state', 'props_paper_1217.jsonl')) if l.strip()}
    except Exception: return set()


def precheck_keys(root=ROOT):
    """12/20: games with a T-90 pre-check (sharp/props_precheck.py); a new one pushes at once so the board's COMING UP shows it."""
    try: return set((json.load(open(os.path.join(root, 'data', 'state', 'props_precheck.json'))).get('checks') or {}).keys())
    except Exception: return set()


def git(*a, check=False): return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=check)


def push(msg):
    """Commit the props files and push to main (row logs merge row by row; props_live.json is ours alone). True when pushed."""
    # 12/9: add only files that exist (git add fails whole on a missing pathspec, which would block the live board's push)
    git('add', *[f for f in FILES if os.path.exists(os.path.join(ROOT, f))], CYCLE.replace(ROOT + '/', ''))
    if git('diff', '--cached', '--quiet').returncode == 0: return False
    git('commit', '-q', '-m', msg)
    for i in range(5):
        if git('pull', '-q', '--rebase', '-X', 'theirs', '--no-tags', 'origin', 'main').returncode == 0 and git('push', '-q').returncode == 0:
            return True
        git('rebase', '--abort'); time.sleep(3 + 2 * i)
    print('[props_loop] push failed after 5 tries'); return False


def fast_due(now, root=ROOT, window=FAST_WINDOW):
    """12/19: an NBA / NHL / NFL game starts 45-61 minutes from now (its first ~15 minutes in props_live's 1-hour window)."""
    return games_soon(now, window[1], root, sports=FAST_SPORTS, lo_min=window[0]) > 0


def fast_allowed(env, credits):
    """12/19: fast interval on unless PROPS_FAST=0, or the credits left are known and below FAST_MIN_CREDITS."""
    if env.get('PROPS_FAST', '1') == '0': return False
    return not (credits is not None and credits < FAST_MIN_CREDITS)


NEWS_MIN_S = 15      # 12/19 review: run the news pass only when at least this many seconds remain before the next check


def after_push(after_fn, left_s=None):
    """12/19: run the logging-only step that follows a push (the prop news log) inside the time left before the next check, so it can
    never make the next check late: skipped when under NEWS_MIN_S remain, else budget min(30, left - 10) s. Never raises; returns records
    written (0 on any failure or skip)."""
    if not after_fn: return 0
    budget = 30 if left_s is None else min(30, left_s - 10)
    if left_s is not None and left_s < NEWS_MIN_S: return 0
    try: return int(after_fn(budget) or 0)
    except BaseException as ex:
        print(f'[props_loop] prop news log failed (nothing else affected): {ex!r}'); return 0


def loop(run_props, push_fn, now_fn=utc, sleep_fn=time.sleep, every=120, minutes=55, lookahead=65, root=ROOT, heartbeat=600, fast_every=None,
         after_fn=None):
    """after_fn (12/19, logging only): called AFTER each check's push, so it never delays the board reaching main; its records ride the
    next push, and one last push at the end of the loop."""
    end = now_fn() + dt.timedelta(minutes=minutes); cycles = []; last_push = None; news = 0
    while now_fn() < end:
        t0 = now_fn()
        soon = games_soon(t0, lookahead, root)
        if not soon:
            # idle: one pass to grade finished props and refresh 'built' (no game in props_live's window, so no Odds API credits)
            if not cycles:
                ok = run_props(); push_fn(f'props {iso(now_fn())} (idle pass)'); cycles.append(dict(start=iso(t0), idle=True, ok=bool(ok)))
                news += after_push(after_fn)
            print(f'[props_loop] {iso(t0)} no NBA/NHL/NFL start within {lookahead} min: done'); break
        before = open_rows(root); before_p = paper_keys(root); before_c = precheck_keys(root); before_v = verdicts(root)
        ok = run_props()
        after = open_rows(root); t1 = now_fn()
        new, gone = len(after - before), len(before - after); new_p = len(paper_keys(root) - before_p); new_c = len(precheck_keys(root) - before_c)
        after_v = verdicts(root)
        flips = sum(1 for k, v in after_v.items() if k in before_v and before_v[k][0] != v[0])
        rechecked = sum(1 for k, v in after_v.items() if k in before_v and before_v[k] != v)
        rec = dict(start=iso(t0), end=iso(t1), games_soon=soon, ok=bool(ok), new_rows=new, gone_rows=gone, open_rows=len(after), new_paper_1217=new_p,
                   verdict_flips=flips, rechecked=rechecked)
        with open(os.path.join(root, 'data', 'state', 'props_cycle.jsonl'), 'a') as f: f.write(json.dumps(rec) + '\n')
        due = new or gone or new_p or new_c or rechecked or last_push is None or (t1 - last_push).total_seconds() >= heartbeat   # rows changed, or a 10-minute heartbeat
        pushed = push_fn(f'props {iso(t1)}') if due else False
        if pushed: last_push = now_fn()
        rec['pushed'] = iso(last_push) if pushed else None
        news += after_push(after_fn, (fast_every if (fast_every and fast_every < every and fast_due(now_fn(), root)) else every)
                           - (now_fn() - t0).total_seconds())      # 12/19: prop news log, after the push, inside this check's spare time
        cycles.append(rec)
        print(f"[props_loop] {rec}")
        step = fast_every if (fast_every and fast_every < every and fast_due(now_fn(), root)) else every   # 12/19: 2-min checks in a game's first 15 min
        rec['every'] = step
        left = step - (now_fn() - t0).total_seconds()
        if left > 0 and now_fn() + dt.timedelta(seconds=left) < end: sleep_fn(left)
        elif now_fn() + dt.timedelta(seconds=max(left, 0)) >= end: break
    if news:
        try: push_fn(f'props news {iso(now_fn())}')
        except Exception as ex: print(f'[props_loop] news push failed: {ex!r}')
    return cycles


def run_news_log(budget_s=30):
    """12/19 (Sean; workspace research/process/INJURY_NEWS_PROPS_2026-12-19.md section 3): NBA injury-report status / ESPN notes and NHL
    goalie status at each NBA / NHL prop flag, to data/state/prop_news_log.jsonl (sharp/prop_news_log.py). LOGGING ONLY: never gates, holds
    or resizes anything; no Odds API calls; 30-second budget; never raises."""
    from sharp import prop_news_log
    return prop_news_log.run(budget_s=max(1.0, min(float(budget_s), float(os.environ.get('PROP_NEWS_BUDGET_S', 30)))))


KALSHI_REF_MAX_S = 8      # 12/25: the Kalshi stamp's share of the spare time after a push; the news log gets what is left


def run_after_push(budget_s=30):
    """12/25: the logging-only steps that follow a push: the Kalshi reference stamp first (sharp/props_kalshi_ref.py: Kalshi's midpoint and
    both quote times on each new prop flag, PAPER ONLY, writes one research log and nothing else), then the prop news log with the time
    that is left. Each is skipped by its own switch (PROP_KALSHI_REF_OFF / PROP_NEWS_OFF). Never raises; returns records written."""
    n = 0; t0 = time.time(); e = os.environ
    if not e.get('PROP_KALSHI_REF_OFF'):
        try:
            from sharp import props_kalshi_ref
            n += int(props_kalshi_ref.run(budget_s=max(1.0, min(float(budget_s) - 2, KALSHI_REF_MAX_S))) or 0)
        except BaseException as ex:
            print(f'[props_loop] Kalshi reference stamp failed (nothing else affected): {ex!r}')
    if not e.get('PROP_NEWS_OFF'):
        left = float(budget_s) - (time.time() - t0)
        if left >= 5:
            try: n += int(run_news_log(left) or 0)
            except BaseException as ex: print(f'[props_loop] prop news log failed (nothing else affected): {ex!r}')
    return n


def run_props_live():
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'sharp', 'props_live.py')], cwd=ROOT)
    return r.returncode == 0


def credits_left():
    """Odds API credits remaining, from the free /v4/sports endpoint (costs 0 credits; Kirk 12/4 for the per-night burn read)."""
    k = os.environ.get('ODDS_API_KEY')
    if not k: return None
    try:
        import urllib.request
        with urllib.request.urlopen(urllib.request.Request('https://api.the-odds-api.com/v4/sports/?apiKey=' + k, headers={'User-Agent': 'sharp-tracker'}), timeout=15) as r:
            v = r.headers.get('x-requests-remaining')
            return int(float(v)) if v not in (None, '') else None
    except Exception: return None


def main():
    e = os.environ
    push_fn = (lambda m: False) if e.get('PROPS_NO_PUSH') else push
    c0, t0 = credits_left(), utc()
    fast = int(e.get('PROPS_FAST_EVERY', 120)) if fast_allowed(e, c0) else None
    cycles = loop(run_props_live, push_fn, every=int(e.get('PROPS_EVERY', 240)), minutes=float(e.get('PROPS_LOOP_MIN', 55)),
                  lookahead=float(e.get('PROPS_LOOKAHEAD_MIN', 65)), fast_every=fast,
                  after_fn=None if (e.get('PROP_NEWS_OFF') and e.get('PROP_KALSHI_REF_OFF')) else run_after_push)
    if any(not c.get('idle') for c in cycles or []):     # a slate loop ran: log the credits it used (one line per job run)
        c1 = credits_left()
        rec = dict(kind='credits', start=iso(t0), end=iso(utc()), every=int(e.get('PROPS_EVERY', 240)), fast_every=fast,
                   fast_checks=sum(1 for c in cycles if c.get('every') == fast and fast), checks=len(cycles),
                   remaining_before=c0, remaining_after=c1, used=(c0 - c1) if (c0 is not None and c1 is not None) else None)
        with open(CYCLE, 'a') as f: f.write(json.dumps(rec) + '\n')
        print(f'[props_loop] {rec}')
        push_fn(f'props credits {iso(utc())}')
    return exit_code(cycles)


def exit_code(cycles):
    """12/8: props_live crashed on every check from 12/5 to 12/8 (ModuleNotFoundError: loggers, missing from the job's sparse checkout) and the
    job still ended green, so nothing alerted and the lane logged no flag for three days. A run where every props_live pass failed is a
    failed run: exit 1 so the workflow's failure branch sends the phone alert and the run shows red."""
    ran = [c for c in cycles or [] if 'ok' in c]
    return 1 if ran and not any(c['ok'] for c in ran) else 0


if __name__ == '__main__':
    sys.exit(main())
