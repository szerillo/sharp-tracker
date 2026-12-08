#!/usr/bin/env python3
"""Replay diff (12/8, branch fable-apply-1208): run the board's row logic from two git refs on the same bet_log snapshots and diff the rows.

For each snapshot commit: data/state/bet_log.json and data/state/sharp_accounts.json from that commit. Each ref's sharp/ package is
exported with `git archive` and run in its own process: the computed fields are stripped (tags, caution, held, kalshi_warn, board_status,
board_why and the 12/8 fields), then bet_log's own tag_bets -> held flags -> board_status run with NOW = the snapshot's build time and
the snapshot as the previous build (start-time freezing). The ref's close_source() runs when it has one, as bet_log.main does.
Compared: every field of every row, except the fields the newer ref adds (ADDED), which are listed and counted separately.
Usage: python3 sharp/research/replay_diff.py REF_OLD REF_NEW OUT.json COMMIT [COMMIT ...]   (run from the repo root)"""
import json, os, subprocess, sys, tempfile

ADDED = ('close_source', 'sharp_against_src')
STRIP = ('tags', 'caution', 'held', 'kalshi_warn', 'board_status', 'board_why') + ADDED
LIVE = lambda r: r.get('board_status') == 'bet'

RUNNER = r'''
import copy, datetime as dt, json, os, sys
root, snap, sa, out = sys.argv[1:5]
sys.path.insert(0, root)
from sharp import bet_log as B
D = json.load(open(snap)); d = os.path.dirname(out)
B.NOW = dt.datetime.fromisoformat(D['built'].replace('Z', '+00:00')); B.SD = d; B.OUT = snap
if sa: os.replace(sa, os.path.join(d, 'sharp_accounts.json'))
STRIP = %r
bets = [{k: v for k, v in r.items() if k not in STRIP} for r in D['rows']]
if hasattr(B, 'close_source'):
    for b in bets:
        cs = B.close_source(b.get('nv_src')) if b.get('nv_close') is not None else None
        if cs: b['close_source'] = cs
B.tag_bets(bets)
for b in bets:                                   # the held flags, exactly as bet_log.main sets them before board_status
    tg = set(b.get('tags') or [])
    if 'Kalshi move against' in tg: b['kalshi_warn'] = True
    if b['cat'] in ('system A', 'system B', 'lean C', 'tennis') and ('system against' in tg or ('Kalshi move against' in tg and B.kalshi_blocks(b.get('start')))): b['held'] = True
B.board_status(bets)
json.dump(bets, open(out, 'w'), sort_keys=True, default=str)
''' % (STRIP,)


def sh(*a, **k): return subprocess.run(a, check=True, capture_output=True, **k).stdout


def export(ref, d):
    """The ref's sharp/ package: the committed HEAD tree (git ls-files), with every file that differs between HEAD and the ref taken from
    the ref (git show). Same result as `git archive ref sharp`, without fetching every blob in a blob-less clone."""
    os.makedirs(d, exist_ok=True)
    head = sh('git', 'ls-files', '-z', 'sharp').decode().split('\0')
    for f in head:
        if f: os.makedirs(os.path.join(d, os.path.dirname(f)), exist_ok=True); open(os.path.join(d, f), 'wb').write(sh('git', 'show', f'HEAD:{f}'))
    for line in sh('git', 'diff', '--name-status', 'HEAD', ref, '--', 'sharp').decode().splitlines():
        st, f = line.split('\t')[0], line.split('\t')[-1]
        if st.startswith('D'): os.remove(os.path.join(d, f)); continue
        os.makedirs(os.path.join(d, os.path.dirname(f)), exist_ok=True); open(os.path.join(d, f), 'wb').write(sh('git', 'show', f'{ref}:{f}'))


def run(ref_dir, commit, work):
    snap = os.path.join(work, 'bet_log.json'); open(snap, 'wb').write(sh('git', 'show', f'{commit}:data/state/bet_log.json'))
    sa = os.path.join(work, 'sa.json')
    try: open(sa, 'wb').write(sh('git', 'show', f'{commit}:data/state/sharp_accounts.json'))
    except subprocess.CalledProcessError: sa = ''
    out = os.path.join(work, 'rows.json'); rn = os.path.join(work, 'runner.py'); open(rn, 'w').write(RUNNER)
    subprocess.run([sys.executable, '-I', rn, ref_dir, snap, sa, out], check=True, capture_output=True)
    return json.load(open(snap))['built'], json.load(open(out))


def main():
    old, new, outp, *commits = sys.argv[1:]
    T = tempfile.mkdtemp(); export(old, os.path.join(T, 'old')); export(new, os.path.join(T, 'new'))
    res = dict(ref_old=sh('git', 'rev-parse', '--short=10', old).decode().strip(), ref_new=sh('git', 'rev-parse', '--short=10', new).decode().strip(), added_fields=list(ADDED), snapshots=[])
    for c in commits:
        wa, wb = os.path.join(T, c, 'a'), os.path.join(T, c, 'b'); os.makedirs(wa); os.makedirs(wb)
        built, A = run(os.path.join(T, 'old'), c, wa); _, Bn = run(os.path.join(T, 'new'), c, wb)
        ia, ib = {r['id']: r for r in A}, {r['id']: r for r in Bn}
        diffs = []
        for i in sorted(set(ia) | set(ib)):
            a, b = ia.get(i), ib.get(i)
            if a is None or b is None: diffs.append(dict(id=i, field='row', old=a is not None, new=b is not None)); continue
            for k in sorted(set(a) | set(b)):
                if k in ADDED: continue
                if a.get(k) != b.get(k): diffs.append(dict(id=i, field=k, old=a.get(k), new=b.get(k)))
        live = [i for i in ia if LIVE(ia[i])]
        live_diff = [d for d in diffs if d['id'] in live or (ib.get(d['id']) and LIVE(ib[d['id']]))]
        snap_rows = {r['id']: r for r in json.loads(sh('git', 'show', f'{c}:data/state/bet_log.json'))['rows']}
        disp = ('board_status', 'board_why', 'tags', 'caution', 'size', 'units', 'cat')
        res['snapshots'].append(dict(commit=c, built=built, rows=len(ia), live_money_rows=len(live), diffs=len(diffs), live_money_diffs=len(live_diff), diff_sample=diffs[:10],
                                     added={k: sum(1 for r in ib.values() if k in r) for k in ADDED},
                                     added_values={k: dict(sorted(__import__('collections').Counter(json.dumps(r[k]) for r in ib.values() if k in r).items())) for k in ADDED},
                                     sanity_vs_published=dict(rows=len(snap_rows), display_fields_equal=sum(1 for i, r in ia.items() if i in snap_rows and all(snap_rows[i].get(k) == r.get(k) for k in disp)))))
    json.dump(res, open(outp, 'w'), indent=1, sort_keys=True, default=str)
    for s in res['snapshots']:
        print(f"{s['commit']} built {s['built']}: {s['rows']} rows, {s['live_money_rows']} live-money, diffs {s['diffs']} (live-money {s['live_money_diffs']}); added {s['added']}; "
              f"replay vs published display fields equal on {s['sanity_vs_published']['display_fields_equal']}/{s['sanity_vs_published']['rows']}")
    sys.exit(1 if any(s['diffs'] for s in res['snapshots']) else 0)


if __name__ == '__main__':
    main()
