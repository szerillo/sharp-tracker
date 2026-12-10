#!/usr/bin/env python3
"""12/9 lane reset: replay diff before pushing. Takes a bet_log.json built by the code on main BEFORE the reset, applies the reset
(sharp/lane_tiers.py, the same call bet_log.py now makes) to every row, recomputes size, units and the board call for the rows the reset
touches, and diffs row by row over the last DAYS days plus every upcoming game. Pass = every changed row is in an intended lane (12/9 correction):
  a PROMOTED lane (only rows starting from LANE_RESET_FROM), a PAPER_ALWAYS lane (any row), or a RETIRED lane. Every pre-reset live lane and
  every paper lane must come through unchanged; the NHL props split only names a lane (b['lane']) and changes no call.
Fields compared: cat, size, units, board_status. Writes the diff (json) and a markdown summary.
Usage: python3 sharp/research/lane_reset_replay.py BET_LOG_BEFORE SYSTEM_FIRES NOW_ISO OUT.json OUT.md [--tennis-events EVENTS.json]"""
import os, sys, json, copy, collections, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp import lane_tiers as LT
from sharp import bet_log as BL

DAYS = 30
FIELDS = ('cat', 'size', 'units', 'board_status')


def after(b0, TE):
    b = copy.deepcopy(b0)
    LT.apply(b, TE)
    if not b.get('lane_tier'): return b
    sz = BL.size_units(b['cat'], b.get('rule'), b.get('sport'), b.get('flagged'), b.get('start'), b.get('against'), b.get('money_with'))
    b['size'] = LT.size(b, sz)
    if b.get('lapsed'): b['size'] = 0
    # units as bet_log computes them: units(price, won, size); rows bet_log blanked (lapsed, bad price, conflicted) stay blank
    b['units'] = None if b0.get('units') is None else BL.units(b.get('price'), b.get('won'), b['size'])
    # the board call, in bet_log.board_status order: excluded / lapsed / conflicted -> dropped (unchanged); paper category or no size -> paper;
    # a row turned live -> bet (held when it carries a hold)
    if b.get('excluded') or b.get('lapsed') or b.get('counted') is False: b['board_status'] = b0.get('board_status')
    elif b['cat'].startswith('paper') or not b.get('size'): b['board_status'] = 'paper'
    elif b.get('lane_tier') == 'live' and b0.get('board_status') == 'paper': b['board_status'] = 'held' if b.get('held') else 'bet'
    return b


def main(argv):
    blp, sfp, now_iso, oj, om = argv[:5]
    TE = json.load(open(argv[argv.index('--tennis-events') + 1])) if '--tennis-events' in argv else {}
    D = json.load(open(blp)); now = dt.datetime.fromisoformat(now_iso.replace('Z', '+00:00'))
    since = (now - dt.timedelta(days=DAYS)).strftime('%Y-%m-%dT%H:%M:%SZ')
    rows = [r for r in D['rows'] if (r.get('start') or '') >= since]
    ch, unintended, by_lane = [], [], collections.Counter()
    for b0 in rows:
        b = after(b0, TE)
        d = {f: (b0.get(f), b.get(f)) for f in FIELDS if b0.get(f) != b.get(f)}
        if not d: continue
        lane = b.get('lane'); intended = (lane in LT.PAPER_ALWAYS or lane in LT.RETIRED or ((b.get('start') or '') >= LT.LANE_RESET_FROM and lane in LT.PROMOTED))
        rec = dict(id=b0['id'], lane=lane, start=b0.get('start'), tier=b.get('lane_tier'), change={f: list(v) for f, v in d.items()}, intended=intended)
        ch.append(rec); by_lane[(lane, b.get('lane_tier'), tuple(sorted(d)))] += 1
        if not intended: unintended.append(rec)
    # P&L moved out of real money (part 6): rows whose board call leaves 'bet'
    gone = [c for c in ch if c['change'].get('board_status', [None])[0] == 'bet']
    real_before = sum((r.get('units') or 0) for r in rows if r.get('board_status') == 'bet' and r.get('won') is not None)
    moved = sum((next(x for x in rows if x['id'] == c['id']).get('units') or 0) for c in gone if next(x for x in rows if x['id'] == c['id']).get('won') is not None)
    out = dict(before_built=D.get('built'), window_from=since, reset_from=LT.LANE_RESET_FROM, rows_compared=len(rows), changed=len(ch), unintended=len(unintended),
               by_lane=[dict(lane=k[0], tier=k[1], fields=list(k[2]), rows=v) for k, v in sorted(by_lane.items(), key=lambda x: (str(x[0][0]), str(x[0][1])))],
               real_money_units_window_before=round(real_before, 2), real_money_units_moved_to_paper=round(moved, 2), unintended_rows=unintended, rows=ch)
    json.dump(out, open(oj, 'w'), indent=1)
    md = ['## Replay diff (before pushing)', '', f"bet_log built {D.get('built')} by the code on main before the reset; rows starting from {since} "
          f"(last {DAYS} days) plus every upcoming game: {len(rows)} rows compared, {len(ch)} changed, **{len(unintended)} unintended**.", '',
          '| Lane | After | Fields changed | Rows |', '|---|---|---|---|']
    for x in out['by_lane']: md.append(f"| {x['lane']} | {x['tier']} | {', '.join(x['fields'])} | {x['rows']} |")
    md += ['', f"Real-money units in the window before: {out['real_money_units_window_before']:+.2f}u; graded units on rows that leave real money: {out['real_money_units_moved_to_paper']:+.2f}u.", '']
    open(om, 'w').write('\n'.join(md) + '\n'); print('\n'.join(md))
    return out


if __name__ == '__main__':
    main(sys.argv[1:])
