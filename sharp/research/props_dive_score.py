#!/usr/bin/env python3
"""Props deep dive 12/9, step 2: score every cell against the pre-registered bar (docs/research/PROPS_DIVE_PREREG_1209.md).

Input: <data_root>/rows_<sport>.pkl from props_dive_build.py. Output: data/research/props_dive_1209.json (+ printed summary).
Pure python (no numpy). Usage: python3 sharp/research/props_dive_score.py [data_root] [n_scrambles]"""
import os, sys, json, math, pickle, random, collections, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))

SPORTS = ('nba', 'nhl', 'nfl', 'mlb')
THR = (1, 2, 3, 4, 5, 6, 8, 10)
BOOKSETS = {'best3': ('fanduel', 'draftkings', 'williamhill_us'), 'FD': ('fanduel',), 'DK': ('draftkings',), 'CZR': ('williamhill_us',)}
GAPB = ('0.5-1', '1.5-4', '4.5+')
NOVIG = 0.03
TRAIN_FRAC = 0.6


def net_dec(d):
    p = 1 / d; return 1 / (p + NOVIG * p * (1 - p))


def profit(res, d):
    return 0.0 if res == 0.5 else (d - 1) if res == 1 else -1.0


def split_date(dates):
    u = sorted(set(dates)); return u[int(len(u) * TRAIN_FRAC)] if u else None


class Acc:
    """running ROI with a cluster-robust (by game) standard error"""
    __slots__ = ('n', 'P', 'raw', 'G', 'clv', 'clvn', 'beat', 'months')

    def __init__(self): self.n = 0; self.P = 0.0; self.raw = 0.0; self.G = {}; self.clv = 0.0; self.clvn = 0; self.beat = 0; self.months = set()

    def add(self, g, pn, pr, clv=None, month=None):
        self.n += 1; self.P += pn; self.raw += pr
        x = self.G.get(g)
        if x is None: self.G[g] = [1, pn]
        else: x[0] += 1; x[1] += pn
        if clv is not None: self.clv += clv; self.clvn += 1; self.beat += clv > 0
        if month: self.months.add(month)

    def stats(self):
        if self.n == 0: return dict(n=0)
        R = self.P / self.n; G = len(self.G)
        v = sum((pg - ng * R) ** 2 for ng, pg in self.G.values()) / self.n ** 2 * (G / (G - 1) if G > 1 else 1)
        se = math.sqrt(v) if v > 0 else float('nan'); t = R / se if se and se == se else 0.0
        out = dict(n=self.n, games=G, roi=round(100 * R, 2), roi_raw=round(100 * self.raw / self.n, 2), se=round(100 * se, 2) if se == se else None,
                   t=round(t, 2), p=0.5 * math.erfc(t / math.sqrt(2)), ci=[round(100 * (R - 1.96 * se), 1), round(100 * (R + 1.96 * se), 1)] if se == se else None)
        if self.clvn: out.update(clv=round(100 * self.clv / self.clvn, 2), clv_n=self.clvn, beat=round(100 * self.beat / self.clvn, 1))
        if self.months: out['months'] = len(self.months)
        return out


def cells_for(sp, D, rng=None):
    """-> {cell_key: {'train': Acc, 'test': Acc}}"""
    rows, lg, early = D['rows'], D['lg'], D['early']
    cut = split_date([r['start'][:10] for r in rows] + [e['start'][:10] for e in early])
    if rng is not None:                                   # negative control: results scrambled within sport, prices kept
        for L in (rows, lg, early):
            rs = [r['res'] for r in L]; rng.shuffle(rs)
            for r, x in zip(L, rs): r['_res'] = x
    key_res = '_res' if rng is not None else 'res'
    C = collections.defaultdict(lambda: {'train': Acc(), 'test': Acc()})

    def put(keys, r, d, clv=None):
        half = 'train' if r['start'][:10] < cut else 'test'
        pn = profit(r[key_res], net_dec(d)); pr = profit(r[key_res], d)
        for k in keys: C[k][half].add(r['gid'], pn, pr, clv, r['start'][:7])
    # A. same-line price gap, T-15, Pinnacle main line
    for r in rows:
        if not r['main']: continue
        for bs, books in BOOKSETS.items():
            ps = [r['pr'][b] for b in books if b in r['pr']]
            if not ps: continue
            d = max(ps); ev = 100 * (r['fair'] * d - 1)
            if ev < THR[0]: continue
            ks = []
            for th in THR:
                if ev < th: break
                for mk in (r['mk'], 'ALL'):
                    for side in (r['side'], 'both'):
                        ks.append(('gap', sp, 'T15', mk, side, bs, th))
            put(ks, r, d)
    # B. same rule bet earlier (T-60/T-180/T-360), CLV vs the T-15 Pinnacle no-vig at the same line
    for e in early:
        for bs, books in BOOKSETS.items():
            ps = [e['pr'][b] for b in books if b in e['pr']]
            if not ps: continue
            d = max(ps); ev = 100 * (e['fair'] * d - 1)
            if ev < THR[0]: continue
            clv = None if e['close'] is None else e['close'] * d - 1
            ks = []
            for th in THR:
                if ev < th: break
                for mk in (e['mk'], 'ALL'):
                    for side in (e['side'], 'both'):
                        ks.append(('gap', sp, e['tag'], mk, side, bs, th))
            put(ks, e, d, clv)
    # C. line gaps: a book's single main line differs from Pinnacle's single main line; bet the side the gap favours at that book
    best = {}
    for x in lg:
        b = '0.5-1' if x['gap'] <= 1 else '1.5-4' if x['gap'] <= 4 else '4.5+'
        nick = {'fanduel': 'FD', 'draftkings': 'DK', 'williamhill_us': 'CZR'}.get(x['bk'])
        if nick is None: continue
        ks = [('linegap', sp, 'T15', mk, side, nick, b) for mk in (x['mk'], 'ALL') for side in (x['side'], 'both')]
        put(ks, x, x['price'])
        k = (x['gid'], x['pl'], x['mk'], x['side'], b)
        if k not in best or x['price'] > best[k]['price']: best[k] = x
    for (g, pl, mk, side, b), x in best.items():
        put([('linegap', sp, 'T15', m, s, 'best3', b) for m in (mk, 'ALL') for s in (side, 'both')], x, x['price'])
    return C, cut


def bh(ps):
    m = len(ps); order = sorted(range(m), key=lambda i: ps[i]); q = [1.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]; prev = min(prev, ps[i] * m / rank); q[i] = prev
    return q


def holm(ps, alpha=0.05):
    m = len(ps); order = sorted(range(m), key=lambda i: ps[i]); ok = [False] * m
    for j, i in enumerate(order):
        if ps[i] <= alpha / (m - j): ok[i] = True
        else: break
    return ok


def neighbours(k):
    kind, sp, tag, mk, side, bs, th = k
    L = list(THR) if kind == 'gap' else list(GAPB); i = L.index(th)
    return [(kind, sp, tag, mk, side, bs, L[j]) for j in (i - 1, i + 1) if 0 <= j < len(L)]


def judge(C):
    """apply bars 1-4 (+5 reported) to a full universe; returns list of cell dicts"""
    keys = sorted(C, key=str); S = {k: (C[k]['train'].stats(), C[k]['test'].stats()) for k in keys}
    ps = []
    for k in keys:
        tr, te = S[k]
        ok_n = tr.get('n', 0) >= 100 and tr['roi'] > 0 and te.get('n', 0) >= 100
        ps.append(te['p'] if ok_n and te.get('p') is not None else 1.0)
    q = bh(ps); hl = holm(ps); out = []
    for i, k in enumerate(keys):
        tr, te = S[k]
        b12 = tr.get('n', 0) >= 100 and tr['roi'] > 0 and te.get('n', 0) >= 100 and te['roi'] > 0
        nb = [S[j][1] for j in neighbours(k) if j in S]
        plateau = bool(nb) and all(x.get('n', 0) >= 30 and x['roi'] > 0 for x in nb) and len(nb) == len(neighbours(k))
        out.append(dict(key=list(k), train=tr, test=te, q=round(q[i], 4), holm=hl[i], b12=b12, plateau=plateau,
                        bh=b12 and q[i] <= 0.10, cand=b12 and q[i] <= 0.10 and plateau))
    return out


def run(seed):
    rng = random.Random(seed) if seed is not None else None; C = {}
    for sp in SPORTS:
        p = os.path.join(DATA, f'rows_{sp}.pkl')
        if not os.path.exists(p): continue
        D = pickle.load(open(p, 'rb')); c, cut = cells_for(sp, D, rng); C.update(c); CUTS[sp] = cut
    J = judge(C)
    return J if seed is None else (sum(1 for x in J if x['cand']), sum(1 for x in J if x['bh']))


DATA = '/tmp/propsdive/data'; CUTS = {}


def main():
    global DATA
    DATA = sys.argv[1] if len(sys.argv) > 1 else DATA; nscr = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    J = run(None)
    with mp.Pool(2) as pool: scr = pool.map(run, list(range(1, nscr + 1))) if nscr else []
    out = dict(cuts=CUTS, cells=len(J), scrambles=[list(x) for x in scr], results=J)
    os.makedirs(os.path.join(ROOT, 'data', 'research'), exist_ok=True)
    json.dump(out, open(os.path.join(DATA, 'props_dive_full.json'), 'w'))
    real = sum(1 for x in J if x['cand']); realbh = sum(1 for x in J if x['bh'])
    sc = sorted(s[0] for s in scr); sb = sorted(s[1] for s in scr)
    print('cells', len(J), 'cuts', CUTS, 'candidates (bars 1-4)', real, 'BH survivors', realbh)
    print('scrambled candidates', sc, 'mean', (sum(sc) / len(sc) if sc else None), '| scrambled BH', sb)


if __name__ == '__main__':
    main()
