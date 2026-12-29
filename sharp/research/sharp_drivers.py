#!/usr/bin/env python3
"""12/9 lane reset, part 4 (Sean via Kirk): what drives the sharp-flag record, by sport.

Rows: data/state/bet_log.json Polymarket sharp flags (ids 'p:'), grades A, B and watch, graded W/L/P, not excluded. Price = our cost at the
flag (Polymarket price plus fee, as bet_log logs it). Return per bet = flat 1u profit / risk (favourite to win 1u, plus money risk 1u).
Drivers (each a split of the sport's rows into levels):
  tier (A / B / watch), sharps agreeing (1 vs 2+, from the flag's reason), time before start (under 3 h / 3-12 h / 12 h+), line move at the
  flag (toward the side / flat / away, from move_at_flag), market (ml / spread / total), price band (under 0.40 / 0.40-0.60 / over 0.60),
  home / away (sides only), favourite / dog (price over / under 0.50).
Time-ordered split, fixed before looking: rows sorted by flag time, the first 60% = fit, the last 40% = test. A cell is a CANDIDATE when its
fit ROI is positive on 15+ fit bets. Every candidate is tested once on the test rows: one-sided t on the mean per-bet return (> 0). Trial
count = every candidate tested, across all sports; Holm correction at family-wise 0.05. Only survivors are reported as drivers.
Usage: python3 sharp/research/sharp_drivers.py BET_LOG OUT.json OUT.md"""
import os, sys, re, json, math, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp.research.lane_stats import flat1, record, fmt

FIT = 0.60; MIN_FIT = 15; ALPHA = 0.05


def n_sharps(why):
    m = re.match(r'(\d+) top-200', why or '')
    return int(m.group(1)) if m else 1


def levels(b):
    p = b['price']; lh = b.get('lead_h'); mv = (b.get('move_at_flag') or {}).get('dir')
    out = dict(tier=b['cat'].replace('sharp ', ''), sharps='2+' if n_sharps(b.get('rule')) >= 2 else '1',
               lead=None if lh is None else ('<3h' if lh < 3 else '3-12h' if lh < 12 else '12h+'),
               move={'with': 'toward', 'toward': 'toward', 'flat': 'flat', 'against': 'away', 'away': 'away'}.get(mv, mv) if mv else None,
               market=b.get('market'), price='<0.40' if p < 0.40 else '0.40-0.60' if p <= 0.60 else '>0.60',
               homeaway=b.get('side') if b.get('side') in ('home', 'away') else None, favdog='fav' if p > 0.5 else 'dog')
    return out


def tstat(x):
    n = len(x)
    if n < 2: return None
    m = sum(x) / n; sd = (sum((v - m) ** 2 for v in x) / (n - 1)) ** 0.5
    return m / (sd / n ** 0.5) if sd else None


def p_one(t): return 0.5 * math.erfc(t / 2 ** 0.5) if t is not None else 1.0


def main(argv):
    blp, oj, om = argv[:3]
    B = [b for b in json.load(open(blp))['rows'] if b.get('src') == 'sharp' and str(b.get('id', '')).startswith('p:') and b.get('won') in (0, 1, 0.5)
         and not b.get('excluded') and b.get('price') and 0 < b['price'] < 1 and b.get('sport')]
    for b in B:
        pr = flat1(b['price'], b['won']); b['_r'] = pr[0] / pr[1] if pr and pr[1] else 0.0
    sports = collections.Counter(b['sport'] for b in B)
    cand, overall = [], {}
    for sp in sorted(sports):
        L = sorted([b for b in B if b['sport'] == sp], key=lambda b: b.get('flagged') or '')
        k = int(len(L) * FIT); F_, T_ = L[:k], L[k:]
        overall[sp] = dict(all=record(L, cluster='event_id'), fit=record(F_, cluster='event_id'), test=record(T_, cluster='event_id'),
                           fit_span=[F_[0]['flagged'][:10], F_[-1]['flagged'][:10]] if F_ else None, test_span=[T_[0]['flagged'][:10], T_[-1]['flagged'][:10]] if T_ else None)
        for drv in ('tier', 'sharps', 'lead', 'move', 'market', 'price', 'homeaway', 'favdog'):
            lv = collections.defaultdict(lambda: ([], []))
            for b in F_:
                v = levels(b)[drv]
                if v is not None: lv[v][0].append(b)
            for b in T_:
                v = levels(b)[drv]
                if v is not None: lv[v][1].append(b)
            for v, (fb, tb) in lv.items():
                fr = record(fb)
                if len(fb) < MIN_FIT or not fr.get('roi') or fr['roi'] <= 0: continue
                t = tstat([b['_r'] for b in tb])
                cand.append(dict(sport=sp, driver=drv, level=v, fit=fr, test=record(tb, cluster='event_id'), test_t=None if t is None else round(t, 2), p=p_one(t)))
    m = len(cand)
    order = sorted(range(m), key=lambda i: cand[i]['p']); surv = set()
    for j, i in enumerate(order):
        if cand[i]['p'] <= ALPHA / (m - j): surv.add(i)
        else: break
    for i, c in enumerate(cand): c['holm_survives'] = i in surv; c['holm_bar_p'] = round(ALPHA / m, 5) if m else None
    out = dict(rows=len(B), by_sport=overall, trials=m, alpha=ALPHA, survivors=[c for c in cand if c['holm_survives']], candidates=cand)
    json.dump(out, open(oj, 'w'), indent=1, default=str)
    md = ['## Part 4: what drives the sharp-flag record', '',
          f"{len(B)} graded Polymarket sharp flags (A, B and watch), ROI at our price (Polymarket plus fee), flat 1u. Fit on the first 60% by flag time, "
          f"test on the last 40%. {m} candidate cells (fit ROI > 0 on 15+ fit bets) tested once each; Holm at 0.05 (smallest bar p {ALPHA / m:.5f}).", '',
          '| Sport | All flags | Fit (earlier) | Test (later) |', '|---|---|---|---|']
    for sp, o in overall.items(): md.append(f"| {sp} | {fmt(o['all'])} | {fmt(o['fit'])} | {fmt(o['test'])} |")
    md += ['', f"**Survivors after Holm: {len(out['survivors'])}.**" + (' None of the splits survives; the sport-level records above are all there is.' if not out['survivors'] else ''), '']
    md += ['Best test-window candidates (not drivers unless marked):', '', '| Sport | Driver | Level | Fit | Test | t | Survives |', '|---|---|---|---|---|---|---|']
    for c in sorted(cand, key=lambda c: c['p'])[:15]:
        md.append(f"| {c['sport']} | {c['driver']} | {c['level']} | {fmt(c['fit'])} | {fmt(c['test'])} | {c['test_t']} | {'yes' if c['holm_survives'] else 'no'} |")
    open(om, 'w').write('\n'.join(md) + '\n'); print('\n'.join(md))


if __name__ == '__main__':
    main(sys.argv[1:])
