"""12/16 (rule-20 review): decide whether a failed or timed-out board run should ping the phone. One ping per outage.
Reads the board workflow's recent finished runs (GitHub API JSON on stdin) and the current run id (argv[1]). Walks back from the newest
finished run that is not this one:
  - cancelled within 7 minutes of starting = replaced in the queue or stopped by hand: ignored (not part of an outage)
  - cancelled after 7+ minutes = hit the 8-minute limit: counts as a failure
  - failure = the outage already pinged -> prints 'skip'
  - success (or anything else) = this is the first failure -> prints 'ping'
Any error reading the API -> 'ping' (fail loud)."""
import datetime as dt
import json
import sys


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def decide(data, me):
    for r in data.get('workflow_runs') or []:
        if str(r.get('id')) == str(me): continue
        c = r.get('conclusion')
        if c == 'timed_out': c = 'failure'
        if c == 'cancelled':
            try: dur = (ts(r['updated_at']) - ts(r.get('run_started_at') or r['created_at'])).total_seconds()
            except Exception: dur = 0
            if dur < 420: continue
            c = 'failure'
        return 'skip' if c == 'failure' else 'ping'
    return 'ping'


if __name__ == '__main__':
    try: print(decide(json.load(sys.stdin), sys.argv[1] if len(sys.argv) > 1 else ''))
    except Exception: print('ping')
