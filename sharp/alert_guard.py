#!/usr/bin/env python3
"""Alert-secret guard (12/8 review round, branch fable-apply-1208).

12/5-12/8: props_live.json sat 74 hours stale. pages_watch saw it on every signals run and printed ALERT, but NTFY_TOPIC was empty in the
job, so no phone alert went out and nothing said so. Every job that sends phone alerts now ends with a guard step (if: always()) that
fails the run red when NTFY_TOPIC is empty. The guard is inline bash, so it needs no checkout. This module lists those jobs and is what
the unit tests use to prove every one of them carries the guard.
Usage: python3 sharp/alert_guard.py list"""
import glob, os, sys
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
GUARD_NAME = 'alert secret guard'


def guard_run(where):
    return ('[ -n "$NTFY_TOPIC" ] || { echo "::error::NTFY_TOPIC is empty in ' + where +
            ': this job\'s phone alerts are NOT being sent (secret missing or empty)"; exit 1; }')


def alert_jobs(root=ROOT):
    """(workflow file, job id, [names of steps that use NTFY_TOPIC], steps) for every job that sends phone alerts."""
    out = []
    for f in sorted(glob.glob(os.path.join(root, '.github', 'workflows', '*.yml'))):
        with open(f) as fh: y = yaml.safe_load(fh)
        for jn, j in ((y or {}).get('jobs') or {}).items():
            steps = j.get('steps') or []
            uses = [s.get('name', '?') for s in steps if 'NTFY_TOPIC' in yaml.safe_dump(s) and GUARD_NAME not in (s.get('name') or '')]
            if uses or 'NTFY_TOPIC' in yaml.safe_dump(j.get('env') or {}): out.append((os.path.basename(f), jn, uses, steps))
    return out


def missing_guards(root=ROOT):
    bad = []
    for wf, jn, uses, steps in alert_jobs(root):
        last = steps[-1] if steps else {}
        ok = (GUARD_NAME in (last.get('name') or '') and str(last.get('if')) == 'always()' and 'NTFY_TOPIC' in str(last.get('env'))
              and (last.get('run') or '').strip() == guard_run(f'{wf}/{jn}'))
        if not ok: bad.append(f'{wf}/{jn}')
    return bad


if __name__ == '__main__':
    if sys.argv[1:] == ['list']:
        for wf, jn, uses, _ in alert_jobs(): print(f'{wf}/{jn}: {len(uses)} step(s) send phone alerts: ' + '; '.join(u[:60] for u in uses))
        m = missing_guards(); print('missing guard:', m or 'none'); sys.exit(1 if m else 0)
    print(__doc__); sys.exit(2)
