#!/usr/bin/env python3
"""NBA calibration layer (Dec 23): T-60 row table with Fable's features. Implements NBA_CALIBRATION_PREREG_1223.md (commit f17e624).
Usage: python3 -I build.py <rows2_nba.jsonl.gz> <data_boxscores_nba.jsonl.gz> <reports_parsed.json.gz> <out table.jsonl.gz>
Prints drop counts and the threes reconciliation (must be 21,336 / 7,698 / 2,715)."""
import sys, os, gzip, json, math, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

ROWS, BOXF, REP, OUT = sys.argv[1:5]


def etday(s, plus=0): return (C.ts(s) - dt.timedelta(hours=5) + dt.timedelta(days=plus)).strftime('%Y-%m-%d')
def season(day): y, m = int(day[:4]), int(day[5:7]); return y if m >= 7 else y - 1
def mins(p):
    try: return float(p.get('minutes'))
    except (TypeError, ValueError): return None


# ---------- box: minutes per (day, team), team minutes, rotation as of each date ----------
BM = collections.defaultdict(dict); TEAMMIN = collections.Counter(); GAMES = collections.defaultdict(list)
for l in gzip.open(BOXF, 'rt'):
    try: b = json.loads(l)
    except Exception: continue
    day = etday(b['start']); GAMES[day].append(b)
    for pn, p in b['players'].items():
        t = p.get('team'); m = mins(p)
        if t is None: continue
        BM[(day, t)][C.nm(pn)] = m
        if m: TEAMMIN[(day, t)] += m

ROT = {}            # (team, day) -> set of nm, built from games strictly before day in the same season
tot = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0]))       # (team, season) -> nm -> [min, games]
for day in sorted(GAMES):
    se = season(day)
    for b in GAMES[day]:
        for t in (b.get('home'), b.get('away')):
            d = tot[(t, se)]
            ROT[(t, day)] = {n for n, _ in sorted(((n, v[0] / v[1]) for n, v in d.items() if v[1]), key=lambda x: -x[1])[:8]}
    for b in GAMES[day]:
        for pn, p in b['players'].items():
            m = mins(p); t = p.get('team')
            if t and m: x = tot[(t, se)][C.nm(pn)]; x[0] += m; x[1] += 1

R = C.load_reports(REP)
drops = collections.Counter(); recon = collections.Counter(); cover = collections.Counter(); n = 0
out = gzip.open(OUT, 'wt')
for r in C.main_rows(ROWS):
    sp = C.split(r['season'])
    q = r['q']; pin = q['pinnacle']
    # threes reconciliation, same filters as threes_spread_1217 (before our DNP/push drops)
    if r['stat'] == 'player_threes' and r['team'] is not None and r['hsp'] is not None and any(b in q and q[b][1] for b in C.US3):
        recon[sp] += 1
    if r['team'] is None: drops[(sp, 'team unknown')] += 1; continue
    m = BM.get((r['day'], r['team']), {}).get(C.nm(r['player']))
    if not m: drops[(sp, 'DNP (0 or no minutes)')] += 1; continue
    if r['v'] == r['line']: drops[(sp, 'push')] += 1; continue
    y = int(r['v'] > r['line'])
    pf = C.power_fair(pin[0], pin[1]); pf = min(0.995, max(0.005, pf))
    yday = (dt.date.fromisoformat(r['day']) - dt.timedelta(days=1)).isoformat()
    assert yday < r['day']
    b2b = int(r['b2b'] or 0); ot = int(b2b and TEAMMIN.get((yday, r['team']), 0) >= 255)
    s = 0.0 if r['hsp'] is None else (r['hsp'] if r['home'] == 1 else -r['hsp'])
    s = max(-15.0, min(15.0, s))
    gt = 0.0 if r['tot'] is None else r['tot'] - 225
    rep = C.report_asof(R, r['day'], r['snap']); sq = sl = mo = 0; has = rep is not None
    if has:
        assert rep[0] <= r['snap'], 'injury report after snapshot'
        stx = rep[1]; me = C.nm(r['player'])
        st = stx.get((r['day'], r['team'], me))
        sq = int(st == 'Questionable'); sl = int(st in ('Probable', 'Available'))
        rot = ROT.get((r['team'], r['day']), set()) - {me}
        mo = min(3, sum(1 for x in rot if stx.get((r['day'], r['team'], x)) in ('Out', 'Doubtful')))
    cover[(sp, has)] += 1
    us = [1 - C.mult_fair(q[b][0], q[b][1]) for b in C.US3 if b in q and q[b][0] and q[b][1]]
    pu = 1 - C.mult_fair(pin[0], pin[1])
    rmu = 100 * (pu - sum(us) / len(us)) if us else 0.0
    bo = max([q[b][0] for b in C.BET if b in q and q[b][0]] or [None], key=lambda x: x or 0)
    bu = max([q[b][1] for b in C.BET if b in q and q[b][1]] or [None], key=lambda x: x or 0)
    out.write(json.dumps(dict(sp=sp, gid=r['gid'], day=r['day'], stat=r['stat'], player=r['player'], team=r['team'], line=r['line'], y=y,
                              v=r['v'], pf=round(pf, 6), x0=round(math.log(pf / (1 - pf)), 6), log_line=round(math.log(r['line']), 6),
                              b2b=b2b, ot_last=ot, team_spread=s, game_total=gt, status_q=sq, status_listed=sl, mates_out=mo,
                              ref_minus_us=round(rmu, 3), us_missing=int(not us), inj_report=int(has), bo=bo, bu=bu),
                         separators=(',', ':')) + '\n'); n += 1
out.close()
print('rows', n)
print('threes reconcile', {k: recon[k] for k in ('train', 'hold', 'cur')})
print('drops', {f'{a}|{b}': v for (a, b), v in sorted(drops.items())})
print('injury coverage', {f'{a}|{b}': v for (a, b), v in sorted(cover.items())})
