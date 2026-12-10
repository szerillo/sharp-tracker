#!/usr/bin/env python3
"""Props search 12/10, step 2: score every cell against docs/research/PROPS_SEARCH_PREREG_1210.md. The constants below ARE the bar.

Input: <rows_dir>/rows_<sport>.pkl from props_search_build.py.
  python3 sharp/research/props_search_score.py <rows_dir> --count              cell count m only (reads no result)
  python3 sharp/research/props_search_score.py <rows_dir> --out <dir>          real run -> <dir>/props_search_1210.json
  python3 sharp/research/props_search_score.py <rows_dir> --control N1 50      negative control (N1 no-edge null, N2 shuffle, N3 Pinnacle; N2b = exploratory price-banded shuffle)
Deterministic: controls use seed 1210 + run number."""
import os, sys, json, math, pickle
import numpy as np

SPORTS = ('nba', 'nhl', 'nfl', 'mlb', 'wnba')
THR = (1, 2, 3, 4, 5, 6, 8, 10)
BOOKSETS = ('best3', 'FD', 'DK', 'CZR')
SIDES = ('over', 'under', 'both')
TIMINGS = ('T10', 'T60', 'T180', 'T360')
FAIRS = ('PIN', 'CONS')
GAPB = ('0.5-1', '1.5-4', '4.5+')
NOVIG = 0.03
TRAIN_FRAC = 0.6
MIN_N = 100
BH_Q = 0.10
HOLM_A = 0.05
FRESH_FROM = {'nba': '2026-06-15', 'nhl': '2026-06-15', 'mlb': '2026-06-15', 'wnba': '2026-06-15', 'nfl': '2026-11-09'}
CONFIRM = (('nba', 'T10', 'PIN', 'player_threes', 'under', 'best3', 2), ('nhl', 'T10', 'PIN', 'player_assists', 'both', 'best3', 4),
           ('nba', 'T10', 'PIN', 'player_points', 'under', 'best3', 2), ('nfl', 'T10', 'PIN', 'player_pass_tds', 'both', 'best3', 2))
SEED = 1210
HALVES = ('train', 'test', 'fresh')


def net_dec(d):
    p = 1 / d; return 1 / (p + NOVIG * p * (1 - p))


def load(rows_dir, sports=SPORTS):
    out = {}
    for sp in sports:
        f = os.path.join(rows_dir, f'rows_{sp}.pkl')
        if os.path.exists(f): out[sp] = pickle.load(open(f, 'rb'))
    return out


def game_half(D):
    """-> (half per game index: 0 train, 1 test, 2 fresh, -1 unseen), train/test cut day"""
    sp = D['sport']; NG = len(D['gids']); day = np.full(NG, '', dtype='U10')
    for T in list(D['tables'].values()) + ([D['lg']] if D['lg'] else []):
        day[T['g']] = T['day']
    seen = day != ''
    old = sorted(set(day[seen & (day <= FRESH_FROM[sp])]))
    cut = old[int(len(old) * TRAIN_FRAC)] if old else '9999'
    half = np.where(~seen, -1, np.where(day > FRESH_FROM[sp], 2, np.where(day < cut, 0, 1)))
    return half, cut, day


def pick(T, bs):
    """price, fair, EV for a book set on a GAP table -> (dec, fair, ev) with nan where no bet exists"""
    P = np.stack([T['p_fd'], T['p_dk'], T['p_cz']]); F = np.stack([T['f_fd'], T['f_dk'], T['f_cz']])
    if bs != 'best3':
        i = BOOKSETS.index(bs) - 1; d, f = P[i], F[i]
    else:
        ev = np.where(np.isnan(P) | np.isnan(F), -np.inf, F * P - 1); j = ev.argmax(0); k = np.arange(P.shape[1])
        d, f = P[j, k], F[j, k]; bad = ~np.isfinite(ev.max(0)); d = np.where(bad, np.nan, d); f = np.where(bad, np.nan, f)
    return d, f, f * d - 1


def profit(res, d): return np.where(res == 1, d - 1, np.where(res == 0, -1.0, 0.0))


def agg(idx, size, w): return np.bincount(idx, weights=w, minlength=size)


def cell_stats(S, N, Sraw, half, clvS=None, clvN=None, clvB=None):
    """S, N, Sraw: (..., NG) per-game sums. -> dict of arrays (..., 3 halves): n, roi, roi_raw, se, t, p (+clv on test)."""
    out = {}
    for h, name in enumerate(HALVES):
        m = half == h
        s, n, r = S[..., m], N[..., m], Sraw[..., m]
        nn = n.sum(-1); P = s.sum(-1)
        with np.errstate(divide='ignore', invalid='ignore'):
            R = np.where(nn > 0, P / nn, np.nan)
            G = (n > 0).sum(-1)
            v = ((s - n * R[..., None]) ** 2).sum(-1) / nn ** 2 * np.where(G > 1, G / (G - 1), 1)
            se = np.sqrt(v); t = np.where(se > 0, R / se, 0.0)
        out[name] = dict(n=nn, roi=R, roi_raw=np.where(nn > 0, r.sum(-1) / np.maximum(nn, 1), np.nan), se=se, t=t, games=G)
    if clvS is not None:
        m = half == 1
        cn = clvN[..., m].sum(-1)
        with np.errstate(divide='ignore', invalid='ignore'):
            out['clv'] = dict(n=cn, mean=np.where(cn > 0, clvS[..., m].sum(-1) / cn, np.nan), beat=np.where(cn > 0, clvB[..., m].sum(-1) / cn, np.nan))
    return out


def unions(A, nmk):
    """A: (K, nmk, 2, NG) -> (K, nmk+1, 3, NG): market ALL appended, side both appended"""
    A = np.concatenate([A, A.sum(1, keepdims=True)], 1)
    return np.concatenate([A, A.sum(2, keepdims=True)], 2)


def no_edge_over(T):
    """N1 null: P(over) per row = no-vig of the BEST FD / DK / Caesars prices on each side of that prop at that line (one side only:
    1/price/1.05; best prices summing under 100%: the gap is split). No bet then has a positive expectation at the price it pays."""
    best = np.nanmax(np.stack([T['p_fd'], T['p_dk'], T['p_cz']]), 0)
    key = np.stack([T['pid'].astype(np.float64), T['ln']], 1); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    n = inv.max() + 1; a = np.full(n, np.nan); b = np.full(n, np.nan)
    o = T['side'] == 0; a[inv[o]] = 1 / best[o]; b[inv[~o]] = 1 / best[~o]
    tot = a + b
    q = np.where(np.isnan(a), 1 - b / 1.05, np.where(np.isnan(b), a / 1.05, np.where(tot >= 1, a / tot, a + (1 - tot) / 2)))
    return q[inv]


def sim_results(D, mode, rng):
    """Control results per table. N1: no-edge null (no_edge_over); N3: Pinnacle's no-vig; N2: shuffle within timing x market x side."""
    out = {}
    npid = int(max([T['pid'].max() for T in D['tables'].values()] + ([D['lg']['pid'].max()] if D['lg'] else [0]))) + 1
    u = rng.random(npid)
    for name, T in list(D['tables'].items()) + ([('lg', D['lg'])] if D['lg'] else []):
        res = T['res']
        if mode in ('N2', 'N2b'):
            grp = T['mk'].astype(np.int64) * 2 + T['side']
            if mode == 'N2b':          # added 12/10 AFTER N2 failed (exploratory, not pre-registered): also within 2-point bands of 1/price
                pr = T['price'] if name == 'lg' else np.nanmax(np.stack([T['p_fd'], T['p_dk'], T['p_cz']]), 0)
                grp = grp * 64 + np.clip((1 / pr * 50).astype(np.int64), 0, 63)
            o = np.lexsort((rng.random(len(res)), grp)); s = np.argsort(grp, kind='stable')
            new = np.empty_like(res); new[s] = res[o]; out[name] = new; continue
        if name == 'lg': po = T['null_over']                 # the book's own no-vig at its own line: no edge at that book's price
        else:
            if '_ne' not in T: T['_ne'] = no_edge_over(T)
            po = T['_ne']
            if mode == 'N3': po = np.where(np.isnan(T['pin_over']), po, T['pin_over'])
        ow = u[T['pid']] < po
        out[name] = np.where(res == 0.5, 0.5, np.where(T['side'] == 0, ow, ~ow).astype(float))
    return out


def score_sport(D, sim=None):
    """-> list of slice dicts: dict(family, sport, timing, fair, bookset, markets, stats). stats arrays are (K, nmk+1, 3) per half."""
    sp = D['sport']; half, cut, _ = game_half(D); NG = len(D['gids']); nmk = len(D['markets']); out = []
    for timing in TIMINGS:
        T = D['tables'].get(timing)
        if T is None: continue
        res = T['res'] if sim is None else sim[timing]
        base = (T['main'] == 1) & (T['extra'] == 0)
        for fi, fair in enumerate(FAIRS):
            sel0 = base & (T['fair_src'] == fi)
            if not sel0.any(): continue
            for bs in BOOKSETS:
                d, f, ev = pick(T, bs)
                sel = sel0 & (ev >= THR[0] / 100 - 1e-12)
                if not sel.any(): continue
                e = ev[sel] * 100; L = np.clip(np.searchsorted(np.array(THR) - 1e-9, e, side='right') - 1, 0, None)        # highest threshold index passed
                g = T['g'][sel]; grp = T['mk'][sel] * 2 + T['side'][sel]; dd = d[sel]; r = res[sel]
                idx = (L.astype(np.int64) * nmk * 2 + grp) * NG + g; size = len(THR) * nmk * 2 * NG
                shp = (len(THR), nmk, 2, NG)
                cum = lambda w: unions(np.flip(np.cumsum(np.flip(agg(idx, size, w).reshape(shp), 0), 0), 0), nmk)
                S = cum(profit(r, net_dec(dd))); Sraw = cum(profit(r, dd)); N = cum((r != 0.5).astype(float))
                kw = {}
                if timing != 'T10':
                    clv = T['close'][sel] - 1 / dd; ok = ~np.isnan(clv)
                    kw = dict(clvS=cum(np.where(ok, clv, 0.0)), clvN=cum(ok.astype(float)), clvB=cum((ok & (clv > 0)).astype(float)))
                out.append(dict(family='gap', sport=sp, timing=timing, fair=fair, bookset=bs, levels=THR, stats=cell_stats(S, N, Sraw, half, **kw)))
    X = D['lg']
    if X is not None:
        res = X['res'] if sim is None else sim['lg']
        b = np.where(X['gap'] <= 1, 0, np.where(X['gap'] <= 4, 1, 2))
        for bi, bs in enumerate(BOOKSETS):
            if bs == 'best3':                       # one bet per prop x side x bucket: the best price among the three books
                k = ((X['pid'].astype(np.int64) * 2 + X['side']) * 3 + b); o = np.lexsort((-X['price'], k)); first = np.ones(len(o), bool); first[1:] = k[o][1:] != k[o][:-1]
                sel = np.zeros(len(k), bool); sel[o[first]] = True
            else: sel = X['book'] == bi - 1
            if not sel.any(): continue
            g = X['g'][sel]; grp = X['mk'][sel] * 2 + X['side'][sel]; dd = X['price'][sel]; r = res[sel]
            idx = (b[sel].astype(np.int64) * nmk * 2 + grp) * NG + g; size = 3 * nmk * 2 * NG; shp = (3, nmk, 2, NG)
            A = lambda w: unions(agg(idx, size, w).reshape(shp), nmk)
            out.append(dict(family='linegap', sport=sp, timing='T10', fair='PIN', bookset=bs, levels=GAPB,
                            stats=cell_stats(A(profit(r, net_dec(dd))), A((r != 0.5).astype(float)), A(profit(r, dd)), half)))
    return out


def universe_count(DATA):
    """m: every cell of the pre-registered grid for the files held, whether or not a bet exists. Reads no result."""
    m = 0; detail = {}
    for sp, D in DATA.items():
        for timing, mk in D['mkts_in'].items():
            n = (len(mk) + 1) * len(SIDES) * len(BOOKSETS) * len(THR) * len(FAIRS); m += n; detail[f'{sp} gap {timing}'] = n
        n = (len(D['mkts_in'].get('T10', [])) + 1) * len(SIDES) * len(BOOKSETS) * len(GAPB); m += n; detail[f'{sp} linegap'] = n
    return m, detail


def flatten(DATA, sims=None):
    """-> list of cell dicts for every cell with a bet (key, per-half stats, clv)."""
    cells = []
    for sp, D in DATA.items():
        mk_names = D['markets'] + ['ALL']
        for sl in score_sport(D, None if sims is None else sims[sp]):
            st = sl['stats']; K = len(sl['levels'])
            ntot = st['train']['n'] + st['test']['n'] + st['fresh']['n']
            for k, m, s in zip(*np.nonzero(ntot > 0)):
                c = dict(key=(sl['family'], sp, sl['timing'], sl['fair'], mk_names[m], SIDES[s], sl['bookset'], sl['levels'][k]))
                for h in HALVES:
                    x = st[h]; c[h] = dict(n=int(x['n'][k, m, s]), roi=float(x['roi'][k, m, s]), roi_raw=float(x['roi_raw'][k, m, s]),
                                           se=float(x['se'][k, m, s]), t=float(x['t'][k, m, s]), games=int(x['games'][k, m, s]))
                if 'clv' in st and st['clv']['n'][k, m, s] > 0:
                    c['clv'] = dict(n=int(st['clv']['n'][k, m, s]), mean=float(st['clv']['mean'][k, m, s]), beat=float(st['clv']['beat'][k, m, s]))
                cells.append(c)
    return cells


def norm_sf(t): return 0.5 * math.erfc(t / math.sqrt(2))


def bh_q(ps, m):
    """BH q-values for the listed p's when the family has m cells (the unlisted ones carry p = 1)"""
    o = np.argsort(ps); p = np.asarray(ps)[o]; q = p * m / (np.arange(len(p)) + 1); q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(len(p)); out[o] = np.minimum(q, 1); return out


def judge(cells, m):
    """Adds bars 1-4, p, q, Holm, family to every cell. m = discover family size incl. empty cells."""
    by = {c['key']: c for c in cells}; conf = {('gap',) + k for k in CONFIRM}
    for c in cells:
        tr, te = c['train'], c['test']
        c['family'] = 'confirm' if c['key'] in conf else 'discover'
        c['bar1'] = tr['n'] >= MIN_N and tr['roi'] > 0; c['bar2'] = te['n'] >= MIN_N and te['roi'] > 0
        c['p'] = norm_sf(te['t']) if te['n'] >= MIN_N else 1.0
        fam, sp, tm, fair, mk, side, bs, lv = c['key']; lv_all = THR if fam == 'gap' else GAPB; i = lv_all.index(lv)
        nb = [by.get((fam, sp, tm, fair, mk, side, bs, lv_all[j])) for j in (i - 1, i + 1) if 0 <= j < len(lv_all)]
        c['plateau'] = all(x is not None and x['test']['n'] > 0 and x['test']['roi'] > 0 for x in nb)
    disc = [c for c in cells if c['family'] == 'discover']; md = m - len(CONFIRM)
    q = bh_q([c['p'] for c in disc], md)
    for c, qq in zip(disc, q):
        c['q'] = float(qq); c['bh'] = bool(qq <= BH_Q)
    ps = sorted(c['p'] for c in disc); step = [HOLM_A / (md - i) for i in range(len(ps))]
    kmax = 0
    for i, pv in enumerate(ps):
        if pv <= step[i]: kmax = i + 1
        else: break
    thr = ps[kmax - 1] if kmax else -1
    for c in disc: c['holm'] = bool(c['p'] <= thr)
    cf = sorted([c for c in cells if c['family'] == 'confirm'], key=lambda c: c['p']); alive = True
    for i, c in enumerate(cf):
        alive = alive and c['p'] <= HOLM_A / (len(CONFIRM) - i); c['holm'] = bool(alive); c['bh'] = None; c['q'] = None
    for c in cells: c['survivor'] = bool(c['bar1'] and c['bar2'] and (c['bh'] if c['family'] == 'discover' else c['holm']))
    return cells


def control(DATA, mode, runs, m):
    counts = []; best = []
    for i in range(runs):
        rng = np.random.default_rng(SEED + i)
        sims = {sp: sim_results(D, mode, rng) for sp, D in DATA.items()}
        cells = judge(flatten(DATA, sims), m)
        counts.append(sum(1 for c in cells if c['family'] == 'discover' and c['survivor']))
        best.append(max((c['test']['t'] for c in cells if c['test']['n'] >= MIN_N), default=0.0))
        print(f'  {mode} run {i + 1}/{runs}: discover survivors {counts[-1]}, best test t {best[-1]:.2f}', flush=True)
    return dict(mode=mode, runs=runs, survivors=counts, mean=float(np.mean(counts)), p95=float(np.percentile(counts, 95)), max=int(max(counts)),
                best_t_mean=float(np.mean(best)), best_t_p95=float(np.percentile(best, 95)))


def main():
    a = sys.argv[1:]; rows_dir = a[0]; DATA = load(rows_dir)
    m, detail = universe_count(DATA)
    print(f'cells in the pre-registered universe m = {m} (confirm 4 + discover {m - 4})')
    if '--count' in a:
        for k, v in sorted(detail.items()): print(f'  {k}: {v}')
        return
    if '--control' in a:
        i = a.index('--control'); mode = a[i + 1]; runs = int(a[i + 2])
        r = control(DATA, mode, runs, m)
        print(json.dumps(r))
        if '--out' in a: json.dump(r, open(os.path.join(a[a.index('--out') + 1], f'props_search_control_{mode}.json'), 'w'))
        return
    cells = judge(flatten(DATA), m)
    out = a[a.index('--out') + 1] if '--out' in a else rows_dir
    cuts = {sp: game_half(D)[1] for sp, D in DATA.items()}
    keep = [c for c in cells if c['test']['n'] >= MIN_N or c['family'] == 'confirm']
    json.dump(dict(m=m, universe=detail, cuts=cuts, fresh_from=FRESH_FROM, cells_with_bets=len(cells), cells=keep),
              open(os.path.join(out, 'props_search_cells.json'), 'w'), separators=(',', ':'), default=float)
    surv = [c for c in cells if c['survivor']]
    print(f'cells with a bet {len(cells)}, test n >= {MIN_N}: {len(keep)}, discover survivors {sum(1 for c in surv if c["family"] == "discover")}, confirm passes {sum(1 for c in surv if c["family"] == "confirm")}')
    print('best test t (n >= 100):', round(max(c['test']['t'] for c in keep), 2))


if __name__ == '__main__':
    main()
