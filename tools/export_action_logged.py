#!/usr/bin/env python3
"""Export the Action-logged orders from the local queue (tools/betting/action_queue.jsonl, not in this repo) to
data/state/action_logged.jsonl, which the board reads to put a check mark on rows Sean logged in Action (12/16).

A queue row counts only if ALL hold:
  - logged is exactly true (not "skip_expert_tail", "skip_sean", "sean_manual" or any other value),
  - action_pick_id is set,
  - it is not an expert tail (no "expert" and no "tail_pick_id" value), even if it says logged true,
  - it has an order id (the join key to data/state/placed.jsonl).
Only order, action_pick_id and action_logged_at are written: no stakes, notes or anything else from the queue.
The output is sorted by order and rewritten whole, so a re-run on the same queue gives the same bytes.
Stdlib only.  Usage: python3 tools/export_action_logged.py <action_queue.jsonl> [<out path>]"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, '..', 'data', 'state', 'action_logged.jsonl')


def counts(r):
    if r.get('logged') is not True: return False
    if r.get('action_pick_id') in (None, ''): return False
    if r.get('expert') or r.get('tail_pick_id'): return False
    return bool(r.get('order'))


def export(queue_path, out_path=DEFAULT_OUT):
    rows = {}
    with open(queue_path) as fh:
        for line in fh:
            line = line.strip()
            if not line: continue
            try: r = json.loads(line)
            except ValueError: continue
            if counts(r):
                rows[str(r['order'])] = dict(order=str(r['order']), action_pick_id=r['action_pick_id'], action_logged_at=r.get('action_logged_at'))
    tmp = out_path + '.tmp'
    with open(tmp, 'w') as fh:
        for k in sorted(rows): fh.write(json.dumps(rows[k], sort_keys=True, separators=(',', ':')) + '\n')
    os.replace(tmp, out_path)
    return len(rows)


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    n = export(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUT)
    print(f'[export_action_logged] {n} logged orders written')
