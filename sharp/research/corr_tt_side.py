#!/usr/bin/env python3
"""td_corr_backtest part 2 (11/29): team total vs side at Pinnacle's close, as pre-registered in docs/validation/correlation_ml_totals.md
(Part 2, commit b89d972471). Same games and helpers as sharp/research/corr_ml_totals.py. Paper research only.
Usage: python3 sharp/research/corr_tt_side.py [ROOT_WITH_ODDS_DB]  -> data/research/corr_tt_side.json"""
import datetime as dt
import json
import os
import sys

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); sys.path.insert(0, HERE)
from sharp import rule_replay as RR
from sharp.research.corr_ml_totals import SPORTS, LO, HI, BANDS, phi_stats, var_ratio


def games(sport):
    out = []
    for g in RR.load(sport):
        if not (LO <= g['start'] < HI) or not g.get('regular', True): continue
        p, s, t = g['p_close'], g['sp_close'], g['tot_close']
        if None in (p, s, t, g['hs'], g['as_']) or p == 0.5: continue
        home_fav = p > 0.5; pf = p if home_fav else 1 - p
        sf, sd = (g['hs'], g['as_']) if home_fav else (g['as_'], g['hs'])
        lf = s if home_fav else -s
        mf = sf - sd
        itf, itd = (t - lf) / 2, (t + lf) / 2
        out.append(dict(pf=pf, fav_tt=None if sf == itf else int(sf > itf), dog_tt=None if sd == itd else int(sd > itd),
                        fav_cover=None if mf + lf == 0 else int(mf + lf > 0), fav_won=None if mf == 0 else int(mf > 0)))
    return out


def pairs(G, a, b, flip_b=False):
    return [(g[a], (1 - g[b]) if flip_b else g[b]) for g in G if g[a] is not None and g[b] is not None]


def section(G):
    P = {
        'fav team over vs fav covers': pairs(G, 'fav_tt', 'fav_cover'),
        'fav team over vs fav ML': pairs(G, 'fav_tt', 'fav_won'),
        'fav team over vs dog covers': pairs(G, 'fav_tt', 'fav_cover', True),
        'dog team over vs dog covers': pairs(G, 'dog_tt', 'fav_cover', True),
        'dog team over vs dog ML': pairs(G, 'dog_tt', 'fav_won', True),
        'dog team over vs fav covers': pairs(G, 'dog_tt', 'fav_cover'),
    }
    out = {k: phi_stats(v) for k, v in P.items()}
    for k, v in out.items(): v.pop('cov', None)
    pm = lambda x: 1.0 if x else -1.0
    out['var_ratio'] = {k: var_ratio([(pm(x), pm(y)) for x, y in v]) for k, v in P.items() if 'ML' not in k}
    ml = lambda g, fav: (1 / g['pf'] - 1 if g['fav_won'] else -1.0) if fav else (1 / (1 - g['pf']) - 1 if not g['fav_won'] else -1.0)
    M = [g for g in G if g['fav_won'] is not None]
    out['var_ratio']['fav team over + fav ML'] = var_ratio([(pm(g['fav_tt']), ml(g, True)) for g in M if g['fav_tt'] is not None])
    out['var_ratio']['dog team over + dog ML'] = var_ratio([(pm(g['dog_tt']), ml(g, False)) for g in M if g['dog_tt'] is not None])
    return out


def main():
    if len(sys.argv) > 1:
        RR.ROOT = os.path.abspath(sys.argv[1]); RR.DB = os.path.join(RR.ROOT, 'data', 'oddsapi', 'odds.sqlite')
    out = dict(built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), prereg='b89d972471', sports={})
    for sp in SPORTS:
        G = games(sp)
        out['sports'][sp] = dict(games=len(G), all=section(G), bands={n: section([g for g in G if lo <= g['pf'] < hi]) for n, lo, hi in BANDS})
    json.dump(out, open(os.path.join(HERE, 'data', 'research', 'corr_tt_side.json'), 'w'), indent=1)
    for sp, R in out['sports'].items():
        print(sp, R['games'], {k: (v.get('phi'), v.get('n')) for k, v in R['all'].items() if k != 'var_ratio'})


if __name__ == '__main__':
    main()
