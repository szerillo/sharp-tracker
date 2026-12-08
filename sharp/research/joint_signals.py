#!/usr/bin/env python3
"""Joint signal test (Sean 12/5, "alpha combo"): every board tag at once, so each tag's edge is read controlling for the others.
Paper research only.

Unit: one board position = (event, market, side, line for spreads/totals), graded, with a Pinnacle no-vig close (nv_close = price +
clv_nv/100; every row of a position carries the same close). Dropped rows are left out. A position's features are the union over all
its rows:
  - tags on system / sharp / paper rows ("sharp accts with", "Kalshi move against", ...), and
  - watch rows, which are themselves a signal on their side: a "big money" watch row on this side = "big money with".
  - row kinds present: system (system / curve / props / tennis / MMA row), sharp flag (sharp A/B/C row), stale book (paper stale_book row).
Outcome y = won - nv_close (win-probability points over the no-vig close; > 0 beats the close). OLS with standard errors clustered by
event (both sides of a game can appear), controls = no-vig close (linear) + sport. A second model uses flat-1u ROI at the row price.
Usage: python3 sharp/research/joint_signals.py BET_LOG.json OUT.json [--all-closes]
12/8: Pinnacle closes only by default (sharp/research/closes.py). The 12/5 report used every close: re-run it with --all-closes."""
import collections, json, sys
import numpy as np

TAGS = ['sharp accts with', 'sharp accts against', 'big money with', 'big money against', 'Kalshi move with', 'Kalshi move against',
        'bet back with', 'bet back against', 'sharp move with', 'sharp move against', 'sharp flag against', 'system against', 'middle']
KINDS = ['system row', 'sharp flag row', 'stale book row']
WATCH = {'Kalshi move': 'Kalshi move with', 'big money': 'big money with', 'bet back': 'bet back with', 'sharp move': 'sharp move with'}
FEATS = TAGS + KINDS


def positions(rows):
    P = collections.defaultdict(list)
    for r in rows:
        if r.get('won') not in (0, 1) or r.get('board_status') == 'dropped': continue
        if not isinstance(r.get('clv_nv'), (int, float)) or not isinstance(r.get('price'), (int, float)): continue
        P[(str(r.get('event_id')), r.get('market'), r.get('side'), str(r.get('line')) if r.get('market') != 'ml' else '')].append(r)
    out = []
    for k, L in P.items():
        f = set()
        for r in L:
            f |= set(r.get('tags') or [])
            if r['src'] == 'watch' and r.get('rule') in WATCH: f.add(WATCH[r['rule']])
            if r['src'] in ('system', 'curve', 'props', 'tennis', 'mma'): f.add('system row')
            if r['src'] == 'sharp' and r.get('cat') in ('sharp A', 'sharp B', 'sharp C'): f.add('sharp flag row')
            if r['src'] == 'paper' and (r.get('rule') or '').startswith('stale_book'): f.add('stale book row')
        if 'sharp flag also' in f: f.add('sharp flag row')
        if 'system also' in f: f.add('system row')
        r0 = L[0]; nv = r0['price'] + r0['clv_nv'] / 100
        if not 0.02 < nv < 0.98: continue
        p = min(r['price'] for r in L)          # the best (lowest) price any row on this position logged
        out.append(dict(key=k, event=k[0], sport=r0.get('sport') or '?', won=r0['won'], nv=nv, price=p, f=f,
                        roi=((1 - p) / p) if r0['won'] == 1 else -1.0, start=r0.get('start')))
    return out


def ols_cluster(X, y, groups):
    XtX = np.linalg.pinv(X.T @ X); b = XtX @ X.T @ y; e = y - X @ b
    meat = np.zeros((X.shape[1], X.shape[1]))
    G = collections.defaultdict(list)
    for i, g in enumerate(groups): G[g].append(i)
    for idx in G.values():
        s = X[idx].T @ e[idx]; meat += np.outer(s, s)
    n, k, m = X.shape[0], X.shape[1], len(G)
    V = XtX @ meat @ XtX * (m / (m - 1)) * ((n - 1) / (n - k))
    return b, np.sqrt(np.diag(V))


def fit(P, yname):
    sports = sorted({p['sport'] for p in P}); sp_d = sports[1:]
    names = ['const'] + FEATS + ['nv close'] + [f'sport={s}' for s in sp_d]
    X = np.array([[1.0] + [1.0 if t in p['f'] else 0.0 for t in FEATS] + [p['nv']] + [1.0 if p['sport'] == s else 0.0 for s in sp_d] for p in P])
    y = np.array([p['won'] - p['nv'] if yname == 'lift' else p['roi'] for p in P])
    b, se = ols_cluster(X, y, [p['event'] for p in P])
    out = {}
    for i, nm in enumerate(names):
        if nm in FEATS or nm == 'nv close' or nm == 'const':
            n = int(X[:, i].sum()) if nm in FEATS else len(P)
            out[nm] = dict(n=n, coef=round(float(b[i]) * 100, 2), se=round(float(se[i]) * 100, 2), t=round(float(b[i] / se[i]), 2) if se[i] else None,
                           ci95=[round(float(b[i] - 1.96 * se[i]) * 100, 2), round(float(b[i] + 1.96 * se[i]) * 100, 2)])
    return out


def marginal(P):
    out = {}
    for t in FEATS:
        S = [p for p in P if t in p['f']]
        if not S: continue
        y = np.array([p['won'] - p['nv'] for p in S]); r = np.array([p['roi'] for p in S])
        out[t] = dict(n=len(S), lift=round(100 * float(y.mean()), 2), lift_se=round(100 * float(y.std(ddof=1) / np.sqrt(len(S))), 2) if len(S) > 1 else None,
                      roi=round(100 * float(r.mean()), 1))
    return out


def phi_table(P):
    M = np.array([[1.0 if t in p['f'] else 0.0 for t in FEATS] for p in P])
    out = {}
    for i, a in enumerate(FEATS):
        for j, b in enumerate(FEATS):
            if j <= i: continue
            x, y = M[:, i], M[:, j]
            if x.std() == 0 or y.std() == 0: continue
            phi = float(np.corrcoef(x, y)[0, 1]); both = int((x * y).sum())
            if abs(phi) >= 0.15 and both >= 20: out[f'{a} | {b}'] = dict(phi=round(phi, 2), both=both)
    return out


def main():
    from sharp.research.closes import all_closes, scrub
    use_all = all_closes()
    D = json.load(open(sys.argv[1])); P = positions(scrub(D['rows'], use_all))
    res = dict(built=D['built'], closes='all' if use_all else 'pinnacle only', positions=len(P), events=len({p['event'] for p in P}),
               baseline_lift=round(100 * float(np.mean([p['won'] - p['nv'] for p in P])), 2),
               marginal=marginal(P), joint_lift=fit(P, 'lift'), joint_roi=fit(P, 'roi'), overlap=phi_table(P),
               by_sport={s: n for s, n in collections.Counter(p['sport'] for p in P).most_common()})
    json.dump(res, open(sys.argv[2], 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('positions', 'events', 'baseline_lift', 'by_sport')}))
    for t in FEATS:
        m, j = res['marginal'].get(t, {}), res['joint_lift'][t]
        print(f"{t:22} n {j['n']:5} | alone {m.get('lift')} pts, ROI {m.get('roi')}% | joint {j['coef']:+.2f} pts (CI {j['ci95'][0]:+.1f} to {j['ci95'][1]:+.1f}, t {j['t']}) | ROI coef {res['joint_roi'][t]['coef']:+.1f}")
    print('overlaps (|phi| >= 0.15):', res['overlap'])


if __name__ == '__main__':
    main()
