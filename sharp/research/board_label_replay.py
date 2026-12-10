#!/usr/bin/env python3
"""12/9 board-label-1209 replay: Dec 7-8 soccer rows, the board call main produced vs the fixed board_status().

Inputs (pinned): the bet_log.json and sharp_accounts.json main had at one commit, data/state/placed.jsonl at that commit, and the two Dec 8
fills Kirk reported (tests/fixtures/placed_1208_held.jsonl), appended to placed.jsonl as the auto-bettor's fills would be.
'before' = each row's board_status / size exactly as main wrote it. 'after' = sharp.bet_log.board_status() re-run on the same rows with
NOW = that bet_log's build time and main's file as the previous build (so every started game takes the frozen-call path, as on main).
Control: the same re-run WITHOUT the two fills must reproduce main's board_status / size on every Dec 7-8 soccer row (0 changes).
Output: one JSON (sorted keys) with the changed rows and counts; its sha256 is the outside check.
Usage: python3 sharp/research/board_label_replay.py BET_LOG SHARP_ACCOUNTS PLACED FILLS_FIXTURE OUT.json"""
import os, sys, json, copy, shutil, tempfile, hashlib, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp import bet_log as BL

DAYS = ('2026-12-07', '2026-12-08')


def rerun(rows, bl_path, sa_path, placed_lines, now):
    d = tempfile.mkdtemp()
    try:
        shutil.copy(bl_path, os.path.join(d, 'bet_log.json')); shutil.copy(sa_path, os.path.join(d, 'sharp_accounts.json'))
        open(os.path.join(d, 'placed.jsonl'), 'w').write(''.join(l if l.endswith('\n') else l + '\n' for l in placed_lines))
        old = (BL.SD, BL.OUT, BL.NOW)
        try:
            BL.SD, BL.OUT, BL.NOW = d, os.path.join(d, 'bet_log.json'), now
            R = copy.deepcopy(rows); BL.board_status(R); return R
        finally: BL.SD, BL.OUT, BL.NOW = old
    finally: shutil.rmtree(d)


def main(argv):
    blp, sap, plp, fxp, oj = argv[:5]
    D = json.load(open(blp)); now = dt.datetime.fromisoformat(D['built'].replace('Z', '+00:00'))
    rows = [r for r in D['rows'] if r.get('sport') == 'soccer' and (r.get('start') or '')[:10] in DAYS]
    base = [l for l in open(plp) if l.strip()]; fx = [l for l in open(fxp) if l.strip()]
    ctrl = rerun(rows, blp, sap, base, now); fixed = rerun(rows, blp, sap, base + fx, now)
    def diff(A):
        out = []
        for b0, b1 in zip(rows, A):
            if (b0.get('board_status'), b0.get('size')) != (b1.get('board_status'), b1.get('size')):
                out.append(dict(id=b0['id'], game=b0.get('game'), bet=b0.get('bet'), start=b0.get('start'), before=[b0.get('board_status'), b0.get('size')],
                                after=[b1.get('board_status'), b1.get('size')], why_before=b0.get('board_why'), why_after=b1.get('board_why')))
        return out
    out = dict(bet_log_built=D['built'], rows_dec7_8_soccer=len(rows), control_changed=len(diff(ctrl)), changed=len(diff(fixed)), changed_rows=diff(fixed))
    s = json.dumps(out, indent=1, sort_keys=True) + '\n'
    open(oj, 'w').write(s)
    print(s); print('sha256', hashlib.sha256(s.encode()).hexdigest())


if __name__ == '__main__':
    main(sys.argv[1:])
