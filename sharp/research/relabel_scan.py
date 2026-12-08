#!/usr/bin/env python3
"""Rows the board showed as a bet in one bet_log snapshot and as something else in a later one (12/8 review). Research only.
Usage: python3 sharp/research/relabel_scan.py OUT.json BET_LOG_SNAPSHOT.json [more snapshots ...]   (any order; sorted by 'built')"""
import json, sys


def scan(paths):
    S = []
    for f in paths:
        D = json.load(open(f))
        S.append((D['built'], {r['id']: r for r in D['rows'] if 'board_status' in r}))
    S.sort(key=lambda x: x[0]); seen, ev = {}, []
    for built, m in S:
        for i, r in m.items():
            st = r.get('board_status')
            if i in seen and seen[i][1] == 'bet' and st != 'bet':
                ev.append(dict(id=i, last_seen_bet=seen[i][0], first_seen_not_bet=built, now=st, why=r.get('board_why'), cat_was=seen[i][2], cat=r.get('cat'), size_was=seen[i][3],
                               rule=r.get('rule'), sport=r.get('sport'), game=r.get('game'), start=r.get('start'), won=r.get('won'), after_start=(r.get('start') or '') < seen[i][0]))
                seen[i] = (built, st, r.get('cat'), r.get('size'))
            elif st == 'bet' or i not in seen: seen[i] = (built, st, r.get('cat'), r.get('size'))
    return dict(snapshots=[b for b, _ in S if _], events=ev)


if __name__ == '__main__':
    out = scan(sys.argv[2:]); json.dump(out, open(sys.argv[1], 'w'), indent=1, sort_keys=True)
    print(len(out['snapshots']), 'snapshots with board_status;', len(out['events']), 'bet -> not-bet flips')
