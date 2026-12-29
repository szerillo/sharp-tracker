#!/usr/bin/env python3
"""12/26, run once by hand: UFC fights that started at 7 PM ET or later had no row in data/state/results.jsonl (results_espn.pull_fight asked
ESPN for the UTC date; ESPN files a card under its US date). results.py only retries events priced in the last 4 days, so older fights
need this. It only ADDS rows for fights in data/mma/schedule.json that have none; it never edits or removes a row.
Usage: python3 sharp/research/mma_results_backfill.py           (dry run: prints what it would add)
       python3 sharp/research/mma_results_backfill.py --write   (appends to data/state/results.jsonl)"""
import datetime as dt, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); sys.path.insert(0, ROOT)
from sharp import results_espn as RE


def missing(sched, have, now):
    """Fight ids that started 6+ hours ago and have no results row, oldest first."""
    t = lambda e: dt.datetime.fromisoformat(e['start'].replace('Z', '+00:00'))
    return sorted((k for k, e in sched.items() if k not in have and t(e) < now - dt.timedelta(hours=6)), key=lambda k: (sched[k]['start'], k))


def main(write=False, root=ROOT, pull=RE.pull_fight, now=None):
    p = os.path.join(root, 'data', 'state', 'results.jsonl'); raw = open(p).read()      # a missing or broken file stops here
    have = {json.loads(l)['event_id'] for l in raw.split('\n') if l.strip()}
    sched = json.load(open(os.path.join(root, 'data', 'mma', 'schedule.json'))); new = []
    for k in missing(sched, have, now or dt.datetime.now(dt.timezone.utc)):
        r = pull(k); e = sched[k]; new += [r] if r else []
        print(f"{e['start']} {k} {e['away']} @ {e['home']}: " + ('nothing on ESPN (called off?), skipped' if not r else r['status'] + (f" home {r['home_score']} away {r['away_score']}, {r['players']['_rounds']:.2f} rounds" if r['status'] == 'final' else f" ({r.get('detail')})")))
    if write and new:
        with open(p, 'a') as f: f.write(('' if raw.endswith('\n') or not raw else '\n') + ''.join(json.dumps(r) + '\n' for r in new))
    print(f"[mma_backfill] {len(new)} rows {'added' if write else 'to add (dry run)'}; {len(have)} events already on file, untouched")
    return new


if __name__ == '__main__': main('--write' in sys.argv[1:])
