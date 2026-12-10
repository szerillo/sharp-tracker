#!/usr/bin/env python3
"""Reconcile data/state/lane_cards.json to data/state/bet_log.json rows (12/9). Written separately from sharp/lane_card.py (no shared grading
code): it rebuilds every published number from the bet_log rows with its own arithmetic (decimal odds, explicit loops) and counts
differences. Lane membership uses sharp/lane_tiers.py, the board's own source of truth for which lane a row is in.
The baseline block is checked against data/state/lane_baseline_bets.json (every bet listed) and every lane-at-source bet must be one of the
lane's out-of-sample bet_log rows. Usage: python3 sharp/research/lane_card_reconcile.py [ROOT]   (exit 1 on any difference)"""
import os, sys, json, math, collections, datetime as dt
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT

C = json.load(open(os.path.join(ROOT, 'data', 'state', 'lane_cards.json')))
BB = json.load(open(os.path.join(ROOT, 'data', 'state', 'lane_baseline_bets.json')))['lanes']
ROWS = json.load(open(os.path.join(ROOT, 'data', 'state', 'bet_log.json')))['rows']
diffs = []; checked = collections.Counter()


def T(s):
    if not s: return None
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def same(what, got, want, tol):
    checked[what.split(':')[0]] += 1
    if got is None and want is None: return
    if got is None or want is None or abs(got - want) > tol: diffs.append((what, got, want))


def leg(dec, won):
    """units won and units risked for 1 flat unit at decimal odds dec (favorite: to win 1; even or plus money: risk 1)."""
    risk = 1 / (dec - 1) if dec < 2 else 1.0
    win = 1.0 if dec < 2 else dec - 1
    return (win if won == 1 else -risk if won == 0 else 0.0), risk


def sd2(dec, won):
    if won not in (0, 1): return 0.0
    p = 1 / dec
    a, _ = leg(dec, 1); b, _ = leg(dec, 0)
    return p * a * a + (1 - p) * b * b          # mean is p*a + (1-p)*b = 0 by construction


def rec(L, tag):
    """L: list of (dec, won, clv or None)."""
    U = Rk = V = 0.0; w = l = p = 0; cl = []
    for dec, won, c in L:
        u, r = leg(dec, won); U += u; Rk += r; V += sd2(dec, won)
        w += won == 1; l += won == 0; p += won == 0.5
        if c is not None: cl.append(c)
    return dict(n=len(L), w=w, l=l, p=p, units=U, roi=100 * U / Rk if Rk else None, win_pct=100 * w / (w + l) if w + l else None,
                z=U / math.sqrt(V) if V > 0 else None, clv=sum(cl) / len(cl) if cl else None, clv_n=len(cl))


def cmp_rec(where, got, want):
    for k, tol in (('n', 0), ('w', 0), ('l', 0), ('p', 0), ('clv_n', 0), ('units', 6e-5), ('roi', 6e-3), ('win_pct', 6e-3), ('z', 6e-4), ('clv', 6e-4)):
        if k in got: same(f'{k}: {where}', got.get(k), want.get(k), tol)


def ok_row(b):
    p = b.get('price')
    return b.get('won') in (0, 1, 0.5) and b.get('counted') is not False and not b.get('excluded') and type(p) in (int, float) and 0 < p < 1


def lane(b): return b.get('lane') or LT.lane_of(b)
def leg_of(b): return (1 / b['price'], b['won'], b['clv_nv'] if type(b.get('clv_nv')) in (int, float) else None)


by = collections.defaultdict(list)
for b in ROWS:
    if lane(b) in LT.LIVE_LANES and ok_row(b): by[lane(b)].append(b)
ix = {b['id']: b for b in ROWS}
assert {c['lane'] for c in C['lanes']} == set(LT.LIVE_LANES), 'card lanes != LIVE_LANES'
for c in C['lanes']:
    L = sorted(by[c['lane']], key=lambda b: (T(b['start']), T(b.get('flagged')) or T(b['start']), b['id']))
    same(f"ids: {c['lane']}", 0, 0 if [b['id'] for b in L] == c['ids'] else 1, 0)
    cmp_rec(f"{c['lane']} all", c['all'], rec([leg_of(b) for b in L], 'all'))
    o = T(c['oos_from'])
    cmp_rec(f"{c['lane']} oos", c['oos'], rec([leg_of(b) for b in L if T(b['start']) >= o], 'oos'))
    cmp_rec(f"{c['lane']} in-sample", c['in_sample'], rec([leg_of(b) for b in L if T(b['start']) < o], 'ins'))
    run = 0.0; peak = 0.0; dd = 0.0
    for i, b in enumerate(L):
        run += leg(1 / b['price'], b['won'])[0]; peak = max(peak, run); dd = max(dd, peak - run)
        same(f"running: {c['lane']} #{i}", c['running'][i][1], run, 6e-5)
    same(f"running: {c['lane']} length", len(c['running']), len(L), 0)
    same(f"max_dd: {c['lane']}", c['max_dd'], dd, 6e-5)
    # tear sheet: underwater series, open drawdown, rolling ROI, months, edge deciles (bootstrap CI is checked by rerun, not here)
    tsd = c['tear']; run = peak = 0.0; under = []; legs = []
    for b in L:
        x, rk = leg(1 / b['price'], b['won']); legs.append((x, rk)); run += x; peak = max(peak, run); under.append(peak - run)
    same(f"tear: {c['lane']} underwater length", len(tsd['drawdown']['series']), len(under), 0)
    for i, v in enumerate(under): same(f"tear: {c['lane']} underwater #{i}", tsd['drawdown']['series'][i], v, 6e-5)
    same(f"tear: {c['lane']} open drawdown", tsd['drawdown']['open'], under[-1] if under else 0.0, 6e-5)
    same(f"tear: {c['lane']} max drawdown = card", tsd['drawdown']['max'], c['max_dd'], 6e-5)
    w = tsd['roll_window']; roll = [100 * sum(x for x, _ in legs[i - w + 1:i + 1]) / sum(r for _, r in legs[i - w + 1:i + 1]) for i in range(w - 1, len(legs))]
    same(f"tear: {c['lane']} rolling length", len(tsd['rolling']), len(roll), 0)
    for i, v in enumerate(roll): same(f"tear: {c['lane']} rolling #{i}", tsd['rolling'][i], v, 6e-3)
    import zoneinfo
    mo = collections.defaultdict(list)
    for b in L: mo[T(b['start']).astimezone(zoneinfo.ZoneInfo('America/New_York')).strftime('%Y-%m')].append(leg_of(b))
    same(f"tear: {c['lane']} months", len(tsd['monthly']), len(mo), 0)
    for m in tsd['monthly']: cmp_rec(f"tear month {c['lane']} {m['month']}", m, rec(mo[m['month']], 'm'))
    same(f"tear: {c['lane']} months sum to all", sum(m['n'] for m in tsd['monthly']), c['all']['n'], 0)
    fc = tsd['factor']; E = sorted([(100 * (b['fair_at_flag'] - b['price']), b) for b in L if type(b.get('fair_at_flag')) in (int, float) and 0 < b['fair_at_flag'] < 1], key=lambda x: x[0])
    same(f"tear: {c['lane']} factor n", fc['n'], len(E), 0)
    same(f"tear: {c['lane']} factor computed", int(fc['computed']), int(len(E) >= 100), 0)
    if fc['computed']:
        n = len(E); dr = []
        for d in range(10):
            G = E[d * n // 10:(d + 1) * n // 10]; U = sum(leg(1 / b['price'], b['won'])[0] for _, b in G); Rk = sum(leg(1 / b['price'], b['won'])[1] for _, b in G)
            same(f"tear: {c['lane']} decile {d + 1} n", fc['deciles'][d]['n'], len(G), 0)
            same(f"tear: {c['lane']} decile {d + 1} units", fc['deciles'][d]['units'], U, 6e-5)
            same(f"tear: {c['lane']} decile {d + 1} roi", fc['deciles'][d]['roi'], 100 * U / Rk, 6e-3); dr.append(100 * U / Rk)
        # Spearman of decile rank (1..10, no ties) vs decile ROI, by the textbook formula 1 - 6 sum d^2 / (n (n^2 - 1)) (ROI ties averaged)
        od = sorted(range(10), key=lambda i: dr[i]); rr = [0.0] * 10; i = 0
        while i < 10:
            j = i
            while j + 1 < 10 and dr[od[j + 1]] == dr[od[i]]: j += 1
            for k in range(i, j + 1): rr[od[k]] = (i + j) / 2 + 1
            i = j + 1
        rho = 1 - 6 * sum((k + 1 - rr[k]) ** 2 for k in range(10)) / (10 * 99)
        same(f"tear: {c['lane']} spearman", fc['spearman'], rho, 6e-4)
        same(f"tear: {c['lane']} spearman inside its CI", int(fc['ci'][0] <= fc['spearman'] <= fc['ci'][1]), 1, 0)
    bk = collections.defaultdict(list)
    for b in L:
        if b['won'] in (0, 1): bk[min(int(math.floor(b['price'] * 20)) * 5, 95)].append(b)
    same(f"calibration: {c['lane']} buckets", len(c['calibration']), len(bk), 0)
    for x in c['calibration']:
        G = bk.get(x['lo'], [])
        same(f"calibration: {c['lane']} {x['lo']} n", x['n'], len(G), 0)
        if G:
            same(f"calibration: {c['lane']} {x['lo']} hit", x['hit'], 100 * sum(b['won'] for b in G) / len(G), 6e-3)
            same(f"calibration: {c['lane']} {x['lo']} implied", x['implied'], 100 * sum(b['price'] for b in G) / len(G), 6e-3)
            same(f"calibration: {c['lane']} {x['lo']} called", int(x['called']), int(len(G) >= 30), 0)
    # baseline: totals rebuilt from the listed bets; every lane-at-source bet is one of this lane's out-of-sample rows
    bl = c['baseline']
    if bl.get('available'):
        oos_ids = {b['id'] for b in L if T(b['start']) >= o}
        for part in ('lane_at_source', 'baseline'):
            E = BB[c['lane']][part]
            cmp_rec(f"baseline {part}: {c['lane']}", bl[part], rec([(e['dec'], e['won'], None) for e in E], part))
        same(f"baseline ids: {c['lane']}", sum(1 for e in BB[c['lane']]['lane_at_source'] if e['id'] not in oos_ids), 0, 0)
        same(f"baseline flag: {c['lane']}", int(bool(bl['no_edge_over_baseline'])), int(bl['lane_at_source']['roi'] <= bl['baseline']['roi']) if bl['lane_at_source']['n'] and bl['baseline']['n'] else 0, 0)

# frozen-tag split, all live lanes together, rebuilt from the row fields
allL = [b for k in by for b in by[k]]
def tags(b):
    st = T(b['start'])
    n = 1 + sum(1 for a in (b.get('also') or []) if a.get('flagged') and T(a['flagged']) < st)
    w, o = b.get('with') or {}, b.get('opp') or {}
    if w.get('first') and T(w['first']) < st: n += 1
    uw = (w.get('usd') or 0) if w.get('first') and T(w['first']) < st else 0
    uo = (o.get('usd') or 0) if o.get('first') and T(o['first']) < st else 0
    if b.get('src') == 'sharp': sh = 'sharp flag (the source is sharp money)'
    elif uw + uo <= 0: sh = 'no sharp money either side'
    elif uw / (uw + uo) >= 1: sh = 'all with us'
    elif uw / (uw + uo) > 0.5: sh = 'mostly with us (over half)'
    elif uw / (uw + uo) <= 0: sh = 'all against us'
    else: sh = 'mostly against us (half or more)'
    return dict(tier=b.get('cat'), sources='1 (the lane alone)' if n == 1 else '2' if n == 2 else '3 or more', share=sh)
for key, tab in C['frozen']['tables'].items():
    G = collections.defaultdict(list)
    for b in allL: G[tags(b)[key]].append(b)
    same(f"frozen: {key} groups", len(tab), len(G), 0)
    for x in tab: cmp_rec(f"frozen {key} {x['tag']}", x, rec([leg_of(b) for b in G[x['tag']]], key))
same('frozen: rows', C['frozen']['n'], len(allL), 0)
late = sorted(b['id'] for b in allL if not b.get('flagged') or T(b['flagged']) >= T(b['start']))
same('frozen: flag after listed start', 0, 0 if late == sorted(C['frozen']['flag_after_listed_start']) else 1, 0)

# source vs market (Polymarket sharp flags)
G = collections.defaultdict(list)
for b in ROWS:
    if b.get('src') == 'sharp' and ok_row(b) and type(b.get('fair_at_flag')) in (int, float):
        g = abs(b['fair_at_flag'] - b['price']) * 100
        G['under 5 pts' if g < 5 else '5 to 10 pts' if g < 10 else '10 to 15 pts' if g < 15 else '15 pts or more'].append(b)
for x in C['source_vs_market']: cmp_rec(f"source {x['bucket']}", x, rec([leg_of(b) for b in G[x['bucket']]], 'src'))
same('source: buckets', len(C['source_vs_market']), len(G), 0)

print(f"lane_cards.json built {C['built']} vs bet_log rows ({len(ROWS)} rows)")
for k, v in sorted(checked.items()): print(f"  {k:24s} {v:6d} checked")
print(f"TOTAL {sum(checked.values())} numbers checked, {len(diffs)} diffs")
for d in diffs[:40]: print('  DIFF', d)
sys.exit(1 if diffs else 0)
