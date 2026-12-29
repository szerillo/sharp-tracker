#!/usr/bin/env python3
"""Props outage detector (12/8 audit; branch props-audit-1208, not deployed).

12/5-12/8: props_live crashed on every pass for 3.5 days (ModuleNotFoundError: loggers) while the job stayed green and NTFY_TOPIC was
empty, so nothing alerted. This watchdog runs OUTSIDE the props job, reads only public files on main, and exits 1 when the lane is down.

Signals
  R1 heartbeat   data/state/props_live.json 'built' is rewritten by every props_live pass (slate loop: pushed at least every 10 minutes;
                 idle pass: every 5 minutes 11 AM - 1 AM ET, hourly overnight). DOWN when it is older than 30 minutes inside the 5-minute
                 hours, or 75 minutes otherwise. Catches a crash, a job that is not dispatched, and a push that fails.
  R2 failing     data/state/props_cycle.jsonl: 3 or more slate checks in the last 30 minutes and none ok. DOWN.
  R3 no data     the latest credits line (one per slate loop) shows 5+ checks and 0 or unknown Odds API credits used. DOWN (key / quota).
  R5 hand grade  WARN only: prop rows with no clear player match are waiting ungraded (12/24, sharp/player_match.py); the workflow opens one
                 GitHub issue so a person settles them in data/state/prop_player_fix.json.
  R4 drought     WARN only: no new flag for 48 hours while 100+ healthy slate checks ran (11/6-12/5: 30 of 30 days had a flag).
Exit code: 0 ok, 1 DOWN, 3 warn. One line on stdout says why. --json PATH also writes the full result.
Alert path that works with NTFY_TOPIC empty: whoever runs this gets exit 1 and the line. Kirk's Mac session runs it with --remote every
10 minutes and messages Sean; a scheduled workflow can run it too (red run + GitHub issue; draft in docs/drafts/props_watch.yml).
Usage: python3 sharp/props_watchdog.py [--remote] [--json OUT.json]      (default: reads the files in this checkout)"""
import datetime as dt, json, os, sys, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
RAW = 'https://raw.githubusercontent.com/szerillo/sharp-tracker/main/'
ET = ZoneInfo('America/New_York')
DENSE_MIN, SPARSE_MIN = 30, 75


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def dense(t):
    """True in the hours pulse.yml fires the props job on every tick: 11 AM through 12:59 AM ET."""
    h = t.astimezone(ET).hour
    return h >= 11 or h == 0


def heartbeat_limit(now):
    """30 minutes when the whole look-back sits inside the 5-minute hours, else 75 (hourly idle passes overnight)."""
    return DENSE_MIN if dense(now) and dense(now - dt.timedelta(minutes=DENSE_MIN + 5)) else SPARSE_MIN


GRADED_LOGS = ('props_paper', 'props_paper_lanes', 'props_paper_1217', 'props_threes_3h')


def held(rows): return [r for r in rows if r.get('grade_hold') and r.get('won') is None]


def evaluate(now, live_built, cycles, flag_times=None, holds=None):
    """now: aware datetime. live_built: ISO string or None (skip R1). cycles: props_cycle.jsonl records. flag_times: ISO strings."""
    down, warn = [], []
    if live_built:
        age = (now - ts(live_built)).total_seconds() / 60; lim = heartbeat_limit(now)
        if age > lim: down.append(f'R1 heartbeat: props_live.json last built {int(age)} min ago (limit {lim})')
    rec = [c for c in cycles if not c.get('kind') and 'ok' in c and c.get('start') and 0 <= (now - ts(c['start'])).total_seconds() <= 1800 and c.get('games_soon')]
    if len(rec) >= 3 and not any(c['ok'] for c in rec):
        down.append(f"R2 failing: {len(rec)} of {len(rec)} slate checks failed since {rec[0]['start']}")
    cred = [c for c in cycles if c.get('kind') == 'credits' and c.get('end') and 0 <= (now - ts(c['end'])).total_seconds() <= 5400]
    if cred and (cred[-1].get('checks') or 0) >= 5 and not cred[-1].get('used'):
        down.append(f"R3 no data: the last slate loop ran {cred[-1]['checks']} checks and used {cred[-1].get('used')} Odds API credits (key or quota)")
    if flag_times:
        last = max(ts(f) for f in flag_times); hrs = (now - last).total_seconds() / 3600
        good = sum(1 for c in cycles if not c.get('kind') and c.get('ok') and c.get('games_soon') and c.get('start') and ts(c['start']) > last and ts(c['start']) <= now)
        if hrs >= 48 and good >= 100: warn.append(f'R4 drought: no new flag for {int(hrs)} h across {good} healthy slate checks')
    if holds: warn.append(f"R5 hand grade: {len(holds)} prop rows ungraded, no clear player match: " + ' | '.join(f"{h.get('player')} {h.get('market')} {h.get('line')} ({h.get('game')})" for h in holds[:5]))
    return dict(now=now.strftime('%Y-%m-%dT%H:%M:%SZ'), status='down' if down else 'warn' if warn else 'ok', reasons=down + warn)


def read(path, remote):
    if remote:
        with urllib.request.urlopen(urllib.request.Request(RAW + path, headers={'User-Agent': 'sharp-tracker', 'Cache-Control': 'no-cache'}), timeout=30) as r: return r.read().decode()
    with open(os.path.join(ROOT, path)) as f: return f.read()


def main(argv):
    remote = '--remote' in argv; now = dt.datetime.now(dt.timezone.utc)
    try:
        built = json.loads(read('data/state/props_live.json', remote)).get('built')
        cycles = [json.loads(l) for l in read('data/state/props_cycle.jsonl', remote).splitlines() if l.strip()]
        rows = [json.loads(l) for l in read('data/state/props_paper.jsonl', remote).splitlines() if l.strip()]
        flags = [r.get('flagged') for r in rows]; unread = []
        for n in GRADED_LOGS[1:]:      # the paper logs only feed R5: one that can't be read is a warning, never DOWN
            try: rows += [json.loads(l) for l in read(f'data/state/{n}.jsonl', remote).splitlines() if l.strip()]
            except Exception as e: unread.append(f'{n} ({type(e).__name__})')
        res = evaluate(now, built, cycles, [f for f in flags if f], held(rows))
        if unread:
            res['reasons'].append('paper logs not read, hand-grade check incomplete: ' + ', '.join(unread))
            if res['status'] == 'ok': res['status'] = 'warn'
    except Exception as e:
        res = dict(now=now.strftime('%Y-%m-%dT%H:%M:%SZ'), status='down', reasons=[f'watchdog could not read the props files: {type(e).__name__}: {e}'])
    if '--json' in argv:
        with open(argv[argv.index('--json') + 1], 'w') as f: json.dump(res, f, indent=1)
    print(f"PROPS {res['status'].upper()} {res['now']}" + (': ' + '; '.join(res['reasons']) if res['reasons'] else ''))
    return {'ok': 0, 'down': 1, 'warn': 3}[res['status']]


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
