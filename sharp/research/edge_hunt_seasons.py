#!/usr/bin/env python3
"""Multi-season re-audit of every derivative and prop slice already backtested from the Odds API history (Sean via Kirk, 12/9).

The November backtests (sharp/props_test.py, props_binary.py, deriv_share.py, deriv_curve.py, curve_early.py, deriv_split.py) priced every
prop market and every derivative curve rule over 2022-2026 and saved one result cell per slice in data/research, each with its record by
season. Those files ARE the odds-history hunt; what was never done is counting every cell and holding one season out. This script does that.

Input: RESEARCH_DIR with data/research/props_<sport>.json, deriv_share_<sport>.json, deriv_split.json, curve_early_*.json, deriv_curve_*.json
Usage: python3 sharp/research/edge_hunt_seasons.py RESEARCH_DIR OUT.json OUT.md

A cell = one slice (market x rule x side ...) with wins, losses and ROI per season, at the prices in the history (book prices; no exchange
fees apply). Per-bet spread is rebuilt from the record: mean decimal price d = (1 + ROI) x n / wins, sd = d x sqrt(p (1 - p)), t = ROI / (sd / sqrt n).

PASS BAR (written before any result was read; the same shape as sharp/research/edge_hunt.py)
  TRAIN = every season but the cell's latest; TEST = its latest season. Cells with under 2 seasons or under 30 train bets are not tested.
  Benjamini-Hochberg across every tested cell (one-sided p from the train t).
  SURVIVOR  train n >= 100 and BH q <= 0.10; TEST n >= 50, ROI > 0 and one-sided p <= 0.10; plateau: every train season but at most one > 0.
  NEAR MISS train t >= 2 (n >= 100) and TEST ROI > 0 on n >= 50, but not a survivor.
Caveat stated up front: the latest season was visible when the live rules were picked in November, so TEST here is a consistency check,
not a clean holdout. The clean holdout is the forward record in bet_log.json, which the report sets beside each survivor."""
import collections, glob, gzip, json, math, os, re, sys


def parse_rec(s):
    """'2453-2198 +7.9%' -> (w, l, roi)"""
    m = re.match(r'^\s*(\d+)-(\d+)\s+([-+]?\d+(?:\.\d+)?)%', str(s))
    return (int(m.group(1)), int(m.group(2)), float(m.group(3)) / 100) if m else None


def tval(w, l, roi):
    n = w + l
    if n < 2 or w == 0 or w == n: return None
    d = (1 + roi) * n / w; p = w / n; sd = d * math.sqrt(p * (1 - p))
    return roi / (sd / math.sqrt(n)) if sd > 0 else None


def pool(S):
    w = sum(x[0] for x in S); l = sum(x[1] for x in S); n = w + l
    roi = sum(x[2] * (x[0] + x[1]) for x in S) / n if n else 0.0
    return w, l, roi


def cells(rdir):
    out = []
    def add(src, name, seasons):
        S = {str(k): v for k, v in seasons.items() if v and (v[0] + v[1]) > 0}
        if len(S) >= 2: out.append(dict(src=src, name=name, seasons=S))
    for f in sorted(glob.glob(os.path.join(rdir, '*.json'))):
        b = os.path.basename(f)
        try: X = json.load(open(f))
        except Exception: continue
        if b.startswith('props_') and isinstance(X, dict):
            for k, v in X.items():
                if isinstance(v, dict) and isinstance(v.get('seasons'), dict): add(b, k, {y: parse_rec(s) for y, s in v['seasons'].items()})
        elif b.startswith('deriv_share_'):
            for mk, v in X.items():
                for k, c in (v.get('results') or {}).items():
                    if isinstance(c.get('seasons'), dict): add(b, f'{mk} | {k}', {y: parse_rec(s) for y, s in c['seasons'].items()})
        elif b == 'deriv_split.json':
            for rule, v in X.items():
                for k, c in (v.get('splits') or {}).items():
                    if isinstance(c.get('seasons'), dict): add(b, f'{rule} | {k}', {y: (s['w'], s['l'], s['roi'] / 100) for y, s in c['seasons'].items() if isinstance(s, dict)})
        elif (b.startswith('curve_early_') or b.startswith('deriv_curve_')) and isinstance(X.get('bets'), dict):
            G = collections.defaultdict(dict)
            for k, c in X['bets'].items():
                m = re.match(r'^(.*) \| (20\d\d)$', k)
                if m and isinstance(c, dict) and 'w' in c: G[m.group(1)][m.group(2)] = (c['w'], c['l'], c['roi'] / 100)
            for base, S in G.items(): add(b, base, S)
    return out


def p1(t): return 0.5 * math.erfc(t / math.sqrt(2)) if t is not None else 1.0


def main():
    rdir, outj, outm = sys.argv[1:4]
    C = cells(rdir); tests = []
    for c in C:
        ys = sorted(c['seasons']); last = ys[-1]; tr = pool([c['seasons'][y] for y in ys[:-1]]); te = c['seasons'][last]
        c.update(train=dict(n=tr[0] + tr[1], record=f'{tr[0]}-{tr[1]}', roi=round(100 * tr[2], 1), t=tval(*tr), seasons={y: round(100 * c['seasons'][y][2], 1) for y in ys[:-1]}),
                 test=dict(season=last, n=te[0] + te[1], record=f'{te[0]}-{te[1]}', roi=round(100 * te[2], 1), t=tval(*te)))
        if c['train']['n'] >= 30 and c['train']['t'] is not None: tests.append(c)
    m = len(tests); order = sorted(range(m), key=lambda i: p1(tests[i]['train']['t'])); run = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]; run = min(run, p1(tests[i]['train']['t']) * m / rank); tests[i]['train']['bh_q'] = round(run, 4)
    surv, near = [], []
    for c in tests:
        tr, te = c['train'], c['test']; pos = sum(1 for v in tr['seasons'].values() if v > 0)
        c['plateau'] = pos >= max(1, len(tr['seasons']) - 1)
        ok = te['n'] >= 50 and te['roi'] > 0 and p1(te['t']) <= 0.10
        for d in (tr, te): d['t'] = round(d['t'], 2) if d['t'] is not None else None
        if tr['n'] >= 100 and tr['bh_q'] <= 0.10 and ok and c['plateau']: surv.append(c)
        elif tr['n'] >= 100 and (tr['t'] or 0) >= 2 and te['n'] >= 50 and te['roi'] > 0: near.append(c)
    key = lambda c: -(c['test']['t'] or 0)
    slim = lambda c: {k: c[k] for k in ('src', 'name', 'train', 'test', 'plateau')}
    out = dict(cells_found=len(C), tests=m, by_file=dict(collections.Counter(c['src'] for c in tests)), pass_bh=sum(1 for c in tests if c['train']['bh_q'] <= 0.10),
               survivors=[slim(c) for c in sorted(surv, key=key)], near_misses=[slim(c) for c in sorted(near, key=key)])
    json.dump(out, open(outj, 'w'), indent=1, sort_keys=True)
    hdr = ['| Source file | Slice | TRAIN seasons: n, W-L, ROI (t, BH q) | ROI by train season | TEST season: n, W-L, ROI (t) |', '|---|---|---|---|---|']
    row = lambda c: (f"| {c['src']} | {c['name']} | {c['train']['n']}, {c['train']['record']}, {c['train']['roi']:+.1f}% (t {c['train']['t']}, q {c['train']['bh_q']}) | "
                     + ' / '.join(f'{y} {v:+.0f}%' for y, v in c['train']['seasons'].items()) + f" | {c['test']['season']}: {c['test']['n']}, {c['test']['record']}, {c['test']['roi']:+.1f}% (t {c['test']['t']}) |")
    L = [f"Cells with a by-season record: {len(C)}; tested (2+ seasons, 30+ train bets): {m}; passing BH at 10% on TRAIN: {out['pass_bh']}.", '', f"### Survivors ({len(surv)})", ''] + (hdr + [row(c) for c in out['survivors']] if surv else ['None.'])
    L += ['', f"### Near misses ({len(near)})", ''] + (hdr + [row(c) for c in out['near_misses'][:20]] if near else ['None.'])
    open(outm, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()
