#!/usr/bin/env python3
"""Should board.yml commit this build? (12/26, repo size: GitHub refuses pushes near 100 GiB.)

On Dec 25, 578 of 771 board commits changed nothing but the 'built' time, and each one rewrites a 15.7 MB file. This prints:
  skip    every file equals main's apart from 'built', and main's build is less than BOARD_HEARTBEAT_MIN (default 10) minutes older
  commit  anything else: a real change, the heartbeat is due, or anything at all could not be read or compared

usage: worth_commit.py <dir with this build> <dir with main's files> <file name> [...]     (the first name carries the build time)
Undo without a revert: BOARD_HEARTBEAT_MIN=0 commits every build, as before.
Readers of bet_log.json 'built' allow 30 min (sharp/pages_watch.py), 45 min (Kirk's bet pings) and 60 min (sharp/audit.py).
"""
import datetime as dt, json, os, sys


def body(path):
    with open(path) as f: d = json.load(f)
    built = d.pop('built', None) if isinstance(d, dict) else None
    return d, built


def decide(mine, main, names, heartbeat_min):
    try:
        for i, n in enumerate(names):
            a, b = os.path.join(mine, n), os.path.join(main, n)
            if os.path.exists(a) != os.path.exists(b): return 'commit', f'{n} exists on one side only'
            if not os.path.exists(a): continue
            (da, ta), (db, tb) = body(a), body(b)
            if da != db: return 'commit', f'{n} changed'
            if i == 0:
                age = (dt.datetime.fromisoformat(ta.replace('Z', '+00:00')) - dt.datetime.fromisoformat(tb.replace('Z', '+00:00'))).total_seconds() / 60
        if not 0 <= age < heartbeat_min: return 'commit', f'heartbeat: main was built {age:.1f} min earlier'
        return 'skip', f'only the build time changed; main was built {age:.1f} min earlier'
    except Exception as e:
        return 'commit', f'could not compare ({type(e).__name__}: {e})'


if __name__ == '__main__':
    try: hb = float(os.environ.get('BOARD_HEARTBEAT_MIN') or 10)
    except ValueError: hb = 0
    if len(sys.argv) < 4: print('commit'); sys.exit(0)
    v, why = decide(sys.argv[1], sys.argv[2], sys.argv[3:], hb)
    print(v); print(why, file=sys.stderr)
