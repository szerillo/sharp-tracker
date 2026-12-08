#!/usr/bin/env python3
"""Shadow report for the proposed CLV demotion rule (12/8 review round; branch fable-apply-1208). Report only: no tier file is read or
written, and nothing on the board changes. Sean decides whether the rule is adopted.

Rule as proposed (docs/research/FABLE_REVIEW_2026-12-08.md): a price-taking lane is recommended for paper when, on its real-money bets
(board_status 'bet', graded), at least 50 have a Pinnacle no-vig close, CLV t <= -3 (clustered by game) and flat 1u ROI <= 0.
Price-taking lanes: sharp flags (by grade x sport), tennis, props, curve and MMA steam rules, and the exchange rules (xch_*). System lanes
(Bet Labs screens and the tracker's other rules) stay on the ROI rule (FAIL = 100+ bets and ROI <= 0).
Also listed: units that reach 30+ closes with CLV t <= -2 ('approaching'), and the same read with every close (--all-closes) for contrast.
Usage: python3 sharp/research/demotion_shadow.py BET_LOG.json OUT.json OUT.md [--all-closes]"""
import collections, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp.research.closes import all_closes, scrub

MIN_CLOSE, T_CUT, NEAR_N, NEAR_T = 50, -3.0, 30, -2.0


def unit(r):
    s, rule = r.get('src'), r.get('rule') or ''
    if s == 'sharp': return f"sharp {r.get('cat', '').replace('sharp ', '')} / {r.get('sport')}"
    if s == 'tennis': return 'tennis'
    if s in ('props', 'curve', 'mma') or rule.startswith('xch_'): return f'{s} / {rule}'
    return None                      # system lanes: ROI rule


def ct(v, g):
    n = len(v)
    if n < 10: return (sum(v) / n if n else None), None
    m = sum(v) / n; G = collections.defaultdict(float)
    for x, k in zip(v, g): G[k] += x - m
    k = len(G); se = math.sqrt(sum(x * x for x in G.values()) * k / (k - 1)) / n if k > 1 else 0
    return m, (m / se if se else None)


def roi1(r): return (1 - r['price']) / r['price'] if r['won'] == 1 else -1.0


def read(rows):
    U = collections.defaultdict(list)
    for r in rows:
        if r.get('board_status') != 'bet' or r.get('won') not in (0, 1) or not isinstance(r.get('price'), (int, float)) or not 0.02 < r['price'] < 0.98: continue
        u = unit(r)
        if u: U[u].append(r)
    out = {}
    for u, L in sorted(U.items()):
        C = [r for r in L if isinstance(r.get('clv_nv'), (int, float))]
        m, t = ct([roi1(r) for r in L], [r.get('event_id') for r in L]); cm, ctt = ct([r['clv_nv'] for r in C], [r.get('event_id') for r in C])
        roi = 100 * m if m is not None else None
        v = 'DEMOTE (shadow)' if len(C) >= MIN_CLOSE and ctt is not None and ctt <= T_CUT and roi is not None and roi <= 0 else \
            'approaching' if len(C) >= NEAR_N and ctt is not None and ctt <= NEAR_T else 'keep'
        out[u] = dict(n=len(L), record=f"{sum(r['won'] for r in L)}-{sum(1 - r['won'] for r in L)}", roi=round(roi, 1) if roi is not None else None, roi_t=round(t, 2) if t is not None else None,
                      n_close=len(C), clv=round(cm, 2) if cm is not None else None, clv_t=round(ctt, 2) if ctt is not None else None, verdict=v)
    return out


def main():
    use_all = all_closes()
    blp, outj, outm = sys.argv[1:4]
    D = json.load(open(blp)); res = dict(bet_log_built=D['built'], closes='all' if use_all else 'pinnacle only', rule=dict(min_close=MIN_CLOSE, clv_t=T_CUT, roi='<= 0'),
                                         units=read(scrub(D['rows'], use_all)), contrast_other_closes=read(scrub(D['rows'], not use_all)))
    json.dump(res, open(outj, 'w'), indent=1, sort_keys=True)
    L = [f"bet_log built {D['built']}; closes: {res['closes']}. Rule: {MIN_CLOSE}+ real-money bets with a close, CLV t <= {T_CUT}, flat ROI <= 0.", '',
         '| Lane / rule | n | Record | Flat ROI | n with close | CLV pts (t) | Shadow verdict | Same read, other close set |', '|---|---|---|---|---|---|---|---|']
    for u, s in sorted(res['units'].items(), key=lambda x: (x[1]['verdict'] != 'DEMOTE (shadow)', x[1]['verdict'] != 'approaching', -x[1]['n'])):
        o = res['contrast_other_closes'].get(u, {})
        L.append(f"| {u} | {s['n']} | {s['record']} | {s['roi']:+.1f}% | {s['n_close']} | " + (f"{s['clv']:+.2f} ({s['clv_t']})" if s['clv'] is not None else '') + f" | {s['verdict']} | "
                 + (f"{o.get('n_close')} closes, CLV t {o.get('clv_t')}: {o.get('verdict')}" if o else '') + ' |')
    open(outm, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()
