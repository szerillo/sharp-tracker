#!/usr/bin/env python3
"""td_corr_backtest part 3 (11/29): are totals in different games on the same night correlated? As pre-registered in
docs/validation/correlation_ml_totals.md (Part 3, 9516c1b75b; corrected before running, af8f545705). Paper research only.
Usage: python3 sharp/research/corr_same_night.py [ROOT_WITH_ODDS_DB]  -> data/research/corr_same_night.json"""
import collections
import datetime as dt
import json
import math
import os
import random
import sys

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); sys.path.insert(0, HERE)
from sharp import rule_replay as RR
from sharp.research.corr_ml_totals import SPORTS, LO, HI

ET = __import__('zoneinfo').ZoneInfo('America/New_York')
# 11/29: Part 3 was pre-registered on Part 1's games (closing ML and spread required too); the first run (default) kept every game with a
# closing total. --part1-filter is the pre-registered set; its output goes to corr_same_night_part1.json.
PART1_FILTER = '--part1-filter' in sys.argv


def nights(sport):
    N = collections.defaultdict(list)
    for g in RR.load(sport):
        if not (LO <= g['start'] < HI) or not g.get('regular', True): continue
        t = g['tot_close']
        if None in (t, g['hs'], g['as_']) or g['hs'] + g['as_'] == t: continue
        if PART1_FILTER and (g['p_close'] is None or g['sp_close'] is None or g['p_close'] == 0.5): continue   # 11/29: the pre-registered filter
        N[g['start'].astimezone(ET).date()].append((g['start'], int(g['hs'] + g['as_'] > t)))
    return N


def phi_from(oo, ou, uu):
    """Symmetric 2x2 of unordered pairs: oo both Over, ou one each, uu both Under."""
    P = oo + ou + uu
    if not P: return None
    p11, p00, p10 = oo / P, uu / P, ou / (2 * P)
    a = p11 + p10
    den = a * (1 - a)
    return (p11 - a * a) / den if den else None


def night_counts(G):
    n = len(G); k = sum(o for _, o in G)
    return k * (k - 1) / 2, k * (n - k), (n - k) * (n - k - 1) / 2


def window_counts(G, minutes=60):
    G = sorted(G); oo = ou = uu = 0
    for i in range(len(G)):
        for j in range(i + 1, len(G)):
            if (G[j][0] - G[i][0]).total_seconds() > minutes * 60: break
            s = G[i][1] + G[j][1]
            if s == 2: oo += 1
            elif s == 1: ou += 1
            else: uu += 1
    return oo, ou, uu


def boot(per_night, reps=1000, seed=1128):
    rnd = random.Random(seed); keys = list(per_night); out = []
    for _ in range(reps):
        oo = ou = uu = 0
        for k in (rnd.choice(keys) for _ in keys):
            a, b, c = per_night[k]; oo += a; ou += b; uu += c
        v = phi_from(oo, ou, uu)
        if v is not None: out.append(v)
    out.sort()
    return round(out[int(0.025 * len(out))], 4), round(out[int(0.975 * len(out)) - 1], 4)


def summarize(per_night):
    oo = sum(v[0] for v in per_night.values()); ou = sum(v[1] for v in per_night.values()); uu = sum(v[2] for v in per_night.values())
    phi = phi_from(oo, ou, uu); lo, hi = boot(per_night)
    return dict(nights=len(per_night), pairs=int(oo + ou + uu), phi=round(phi, 4) if phi is not None else None, lo=lo, hi=hi)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if args:
        RR.ROOT = os.path.abspath(args[0]); RR.DB = os.path.join(RR.ROOT, 'data', 'oddsapi', 'odds.sqlite')
    out = dict(built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), prereg='9516c1b75b', correction='af8f545705', sports={})
    for sp in SPORTS:
        N = nights(sp)
        games = sum(len(v) for v in N.values()); p = sum(o for v in N.values() for _, o in v) / games
        same = summarize({d: night_counts(G) for d, G in N.items() if len(G) >= 2})
        win = summarize({d: window_counts(G) for d, G in N.items() if len(G) >= 2})
        ctrl = {}
        for d, G in N.items():
            H = N.get(d + dt.timedelta(days=7))
            if not H: continue
            k1, n1 = sum(o for _, o in G), len(G); k2, n2 = sum(o for _, o in H), len(H)
            ctrl[d] = (k1 * k2, k1 * (n2 - k2) + k2 * (n1 - k1), (n1 - k1) * (n2 - k2))
        control = summarize(ctrl)
        big = [(len(G), sum(o for _, o in G)) for G in N.values() if len(G) >= 5]
        num = sum((k - n * p) ** 2 for n, k in big); den = sum(n * p * (1 - p) for n, k in big)
        rho_num = sum((k - n * p) ** 2 - n * p * (1 - p) for n, k in big); rho_den = sum(n * (n - 1) * p * (1 - p) for n, k in big)
        out['sports'][sp] = dict(games=games, over_rate=round(p, 4), same_night=same, within_60_min=win, control_7_days_apart=control,
                                 card=dict(nights_5plus=len(big), avg_games=round(sum(n for n, _ in big) / len(big), 1) if big else None,
                                           dispersion_ratio=round(num / den, 4) if den else None, implied_pair_phi=round(rho_num / rho_den, 4) if rho_den else None))
        print(sp, json.dumps(out['sports'][sp]))
    out['filter'] = 'part1' if PART1_FILTER else 'total only'
    json.dump(out, open(os.path.join(HERE, 'data', 'research', 'corr_same_night_part1.json' if PART1_FILTER else 'corr_same_night.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
