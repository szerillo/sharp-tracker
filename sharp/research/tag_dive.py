#!/usr/bin/env python3
"""Tag deep dive (Sean 12/2): do the board's signal tags, alone, in pairs, or by their absence, carry profit signal on system/lean rows and
sharp-flag rows? Paper research only.

Universe: graded rows of data/state/bet_log.json with tags, status bet / held / paper / pass (dropped rows are void, lapsed or bad prices).
  system = src not 'sharp' and cat not 'watch' (systems, leans, curve, props, tennis, MMA, paper rules); sharp = cat sharp A / B / C.
Units: flat 0.25u, fee-inclusive (sharp/research/weekly_rerank.py). ROI = net units / units risked.
One row per position: (source, event_id, market, side), earliest flag kept, so a game flagged by three rules counts once per source.
95% interval: bootstrap over positions. p (two-sided) vs break-even: 20,000 simulations, each bet won with probability = its price, same fees.
Split: train = start before 2026-11-18T00:00Z, holdout = from then on.
Usage: python3 sharp/research/tag_dive.py BET_LOG.json OUT.json [train|full]"""
import collections, itertools, json, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import weekly_rerank as W

SPLIT = '2026-11-18T00:00:00Z'
TAGS = ['sharp accts with', 'sharp accts against', 'big money with', 'big money against', 'Kalshi move with', 'Kalshi move against',
        'sharp move with', 'sharp move against', 'bet back with', 'bet back against', 'sharp flag also', 'sharp flag against',
        'system also', 'system against', 'middle', 'any signal against', 'no signal against']
CLEAN = 'clean (no tag)'
rng = np.random.default_rng(1202)


def load(path):
    D = json.load(open(path)); out = {'system': {}, 'sharp': {}}
    for r in sorted(D['rows'], key=lambda r: r.get('flagged') or ''):
        if r.get('won') not in (0, 1, 0.5) or r.get('tags') is None or r.get('board_status') == 'dropped': continue
        if not isinstance(r.get('price'), (int, float)) or not 0 < r['price'] < 1: continue
        if r['src'] == 'sharp': src = 'sharp' if r['cat'] in ('sharp A', 'sharp B', 'sharp C') else None
        else: src = 'system' if r['cat'] != 'watch' else None
        if not src: continue
        k = (str(r.get('event_id')), r.get('market'), r.get('side'), str(r.get('line')) if r.get('market') == 'total' else '')
        if k in out[src]: continue
        tg = set(r['tags']); r = dict(r, _tags=tg | ({CLEAN} if not (tg - {'no signal against'}) else set()))
        out[src][k] = r
    return D['built'], {s: list(v.values()) for s, v in out.items()}


def arr(rows):
    P = np.array([float(r['price']) for r in rows]); won = [r['won'] for r in rows]
    U = np.array([W.units(p, w) for p, w in zip(P, won)]); F = np.array([W.fee(r, p, w) for r, p, w in zip(rows, P, won)])
    RK = np.array([0.0 if w == 0.5 else W.risk(p) for p, w in zip(P, won)])
    return P, won, U - F, RK


def summ(rows, sims=True):
    n = len(rows)
    if n == 0: return dict(n=0)
    P, won, net, RK = arr(rows)
    w = sum(1 for x in won if x == 1); l = sum(1 for x in won if x == 0)
    s = dict(n=n, rec=f'{w}-{l}', units=round(float(net.sum()), 2), roi=round(100 * float(net.sum() / RK.sum()), 1) if RK.sum() else None)
    clv = [r['clv'] for r in rows if isinstance(r.get('clv'), (int, float))]; s['clv'] = round(sum(clv) / len(clv), 2) if clv else None
    if n >= 10 and sims:
        bs = rng.integers(0, n, (4000, n)); rr = net[bs].sum(1) / np.maximum(RK[bs].sum(1), 1e-9)
        s['ci95'] = [round(100 * float(np.percentile(rr, 2.5)), 1), round(100 * float(np.percentile(rr, 97.5)), 1)]
        push = np.array([x == 0.5 for x in won]); Wsim = (rng.random((20000, n)) < P[None, :]).astype(float)
        Us = np.where(Wsim == 1, np.where(P > 0.5, W.STAKE, W.STAKE * (1 - P) / P), -np.minimum(np.where(P > 0.5, W.STAKE * P / (1 - P), W.STAKE), W.LOSS_CAP * W.STAKE))
        Us[:, push] = 0.0; tot = (Us - W.sim_fee_vec(rows, P, Wsim)).sum(1); o = float(net.sum())
        s['p_low'] = round(float((tot <= o + 1e-9).mean()), 4); s['p_high'] = round(float((tot >= o - 1e-9).mean()), 4)
        s['p2'] = round(min(1.0, 2 * min(s['p_low'], s['p_high'])), 4)
    return s


def tables(R, sims=True):
    out = {}
    for src, rows in R.items():
        T = {'all': summ(rows, sims)}
        for t in TAGS + [CLEAN]:
            sub = [r for r in rows if t in r['_tags']]
            if sub: T[t] = summ(sub, sims)
        T['any tag'] = summ([r for r in rows if CLEAN not in r['_tags']], sims)
        C = {}
        for a, b in itertools.combinations([t for t in TAGS if t not in ('any signal against', 'no signal against')], 2):
            sub = [r for r in rows if a in r['_tags'] and b in r['_tags']]
            if len(sub) >= 25: C[f'{a} + {b}'] = summ(sub, sims)
        out[src] = dict(single=T, combos=C)
    return out


def split(R, lo=None, hi=None):
    return {s: [r for r in v if (lo is None or r['start'] >= lo) and (hi is None or r['start'] < hi)] for s, v in R.items()}


def main():
    built, R = load(sys.argv[1]); mode = sys.argv[3] if len(sys.argv) > 3 else 'train'
    out = dict(built=built, split=SPLIT, mode=mode, train=tables(split(R, hi=SPLIT)))
    if mode == 'full':
        out['all'] = tables(R); out['holdout'] = tables(split(R, lo=SPLIT))
    json.dump(out, open(sys.argv[2], 'w'), indent=1)


if __name__ == '__main__':
    main()
