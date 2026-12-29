#!/usr/bin/env python3
"""Alert when a played wind fill has no Bet Labs verdict more than N days (default 3) after the game (12/17 review r4 #2, process rule 1).

A wind fill (sharp/wind_verdict.py WIND_TAGS, game market, not void) whose start is more than N days ago and that has no entry in
data/state/betlabs_wind_verdicts.json is STALE: its record follows the live call instead of Bet Labs' saved results.
Prints one line per stale fill and exits 1 when there are any (exit 0 = none). Used by tools/betting/wind_verdicts_job.sh, whose
failure alert goes to Sean's Telegram.
Usage (repo root): python3 sharp/research/wind_verdict_stale.py [--days 3] [--json]"""
import datetime as dt, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); sys.path.insert(0, ROOT)
from sharp import wind_verdict as WV

FILLS = os.path.join(ROOT, 'data', 'state', 'fills.jsonl')


def stale(days=3, now=None, fills_path=None, verdicts=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    V = WV.load() if verdicts is None else verdicts
    cut = (now - dt.timedelta(days=days)).strftime('%Y-%m-%dT%H:%M:%SZ'); out = []
    for l in open(fills_path or FILLS):
        try: f = json.loads(l)
        except Exception: continue
        tag = str(f.get('rule_tag', '')).replace('paper:', '')
        if tag not in WV.WIND_TAGS or f.get('result') == 'void' or f.get('mclass', 'game') != 'game': continue
        st = str(f.get('start_utc') or '')
        if not st or st > cut or f.get('fill_id') in V: continue
        out.append(dict(fill_id=f.get('fill_id'), rule=tag, start=st, event_id=str(f.get('event_id')), result=f.get('result')))
    return out


if __name__ == '__main__':
    d = int(sys.argv[sys.argv.index('--days') + 1]) if '--days' in sys.argv else 3
    S = stale(d)
    if '--json' in sys.argv: print(json.dumps(S))
    else:
        for s in S: print(f"[wind stale] no Bet Labs verdict {d}+ days after the game: {s['rule']} fill {s['fill_id']} event {s['event_id']} start {s['start']} result {s['result']}")
        print(f'[wind stale] {len(S)} stale wind fill(s)')
    sys.exit(1 if S else 0)
