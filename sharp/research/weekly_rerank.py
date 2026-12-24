#!/usr/bin/env python3
"""Weekly profit re-rank (Sean 12/2/2026): every live rule and every paper rule with 20+ graded, from data/state/bet_log.json, judged on
the pre-registered profit lines of docs/checkpoint_rules_2026-11-02.md (11/24 amendment). CLV is shown, never decides. Paper research
only: changes nothing on the board.

Definitions (stated, not tuned):
- Live = board_status 'bet' (held, dropped and pass rows are not bets). Paper = board_status 'paper'.
- All flags = every row of a live rule with status bet, held, paper or pass (dropped left out): the rule's edge, not what was bet.
- Every row re-priced at flat 0.25u from its logged price (implied probability): favourites to win 0.25u, plus money risks 0.25u,
  loss capped at 19x the stake (sharp/bet_log.units).
- Fees (Kirk 12/2): Novig taker 0.03 x contracts x p(1-p) on rows flagged from 12/1 05:00Z; Polymarket 0.0695 x contracts x p(1-p) gross
  (12/8; the 70% rebate thru 12/31 is not counted here); ProphetX 0.025 x contracts x p(1-p) at the fill on rows flagged from 12/9 05:00Z, 2% of winnings before. Kalshi prices already include its fee. Contracts = to-win / (1 - p) for favourites, risk / p for dogs.
- Windows by game start: all-time, last 14 days, last 7 days before the bet_log build time.
- Chance at break-even: 20,000 simulations, each bet won with probability = its price (fair at the price paid), pushes kept as pushes,
  the same fees charged. p_bad = share of simulations at or below the result; p_good = share at or above.
- Halves: first and second half of the graded bets by start time. ROI 90% range: bootstrap over bets.
Usage: python3 sharp/research/weekly_rerank.py BET_LOG.json OUT.json"""
import collections
import datetime as dt
import json
import sys

import numpy as np

STAKE, LOSS_CAP, SIMS = 0.25, 19, 20000
NOVIG_FEE_FROM = '2026-12-01T05:00:00Z'
PROPHETX_FEE_FROM = '2026-12-09T05:00:00Z'         # sharp/constants.py: fee at the fill since then, 2% of winnings before
rng = np.random.default_rng(1202)


def units(p, won, size=STAKE):                     # sharp/bet_log.units, flat
    if won == 0.5: return 0.0
    if p > 0.5: return round(size if won else max(-size * p / (1 - p), -LOSS_CAP * size), 4)
    return round(size * (1 - p) / p if won else -size, 4)


def risk(p, size=STAKE): return min(size * p / (1 - p), LOSS_CAP * size) if p > 0.5 else size


def contracts(p, size=STAKE): return size / (1 - p) if p > 0.5 else size / p


def fee(r, p, won):
    v = r.get('venue') or ''
    if v == 'Novig' and (r.get('flagged') or '') >= NOVIG_FEE_FROM: return 0.03 * contracts(p) * p * (1 - p)
    if v == 'Polymarket': return 0.0695 * contracts(p) * p * (1 - p)   # 12/8: API rate 0.0695 gross (0.11 was a small-order minimum)
    if v == 'ProphetX' and (r.get('flagged') or '') >= PROPHETX_FEE_FROM: return 0.025 * contracts(p) * p * (1 - p)   # 12/24
    if v == 'ProphetX': return 0.02 * max(units(p, won), 0) if won == 1 else 0.0   # 12/8: 2% of net winnings (was 1%)
    return 0.0


def key(r):
    if r['src'] == 'sharp': return f"{r['cat']} {r['sport']}"
    if r.get('rule') == 'xch_homedog_fade': return f"xch_homedog_fade ({r['sport']})"
    return r.get('rule') or r['cat']


def sim_fee_vec(rows, P, W):
    """fees for simulated outcomes: only a ProphetX row from before 12/9 depends on the result"""
    base = np.array([fee(r, p, 0) for r, p in zip(rows, P)])
    pxw = np.array([fee(r, p, 1) for r, p in zip(rows, P)]) - base
    return base[None, :] + W * pxw[None, :]


def stats(rows, now):
    rows = sorted(rows, key=lambda r: r['start'])
    P = np.array([float(r['price']) for r in rows]); won = [r['won'] for r in rows]
    U = np.array([units(p, w) for p, w in zip(P, won)]); F = np.array([fee(r, p, w) for r, p, w in zip(rows, P, won)])
    RK = np.array([0.0 if w == 0.5 else risk(p) for p, w in zip(P, won)])
    net = U - F
    n = len(rows); W_ = sum(1 for w in won if w == 1); L_ = sum(1 for w in won if w == 0); Pu = n - W_ - L_
    out = dict(n=n, rec=f'{W_}-{L_}' + (f'-{Pu}' if Pu else ''), units_gross=round(float(U.sum()), 2), fees=round(float(F.sum()), 2),
               units=round(float(net.sum()), 2), roi=round(100 * float(net.sum() / RK.sum()), 1) if RK.sum() else None)
    clv = [r['clv'] for r in rows if isinstance(r.get('clv'), (int, float))]
    out['clv'] = round(sum(clv) / len(clv), 2) if clv else None; out['clv_n'] = len(clv)
    for lab, days in (('d14', 14), ('d7', 7)):
        cut = (now - dt.timedelta(days=days)).strftime('%Y-%m-%dT%H:%M:%SZ')
        m = np.array([r['start'] >= cut for r in rows])
        out[lab] = dict(n=int(m.sum()), units=round(float(net[m].sum()), 2), roi=round(100 * float(net[m].sum() / RK[m].sum()), 1) if RK[m].sum() else None)
    h = n // 2
    out['halves'] = [round(100 * float(net[:h].sum() / RK[:h].sum()), 1) if RK[:h].sum() else None,
                     round(100 * float(net[h:].sum() / RK[h:].sum()), 1) if RK[h:].sum() else None]
    if n >= 10:
        push = np.array([w == 0.5 for w in won])
        Wsim = (rng.random((SIMS, n)) < P[None, :]).astype(float)
        Usim = np.where(Wsim == 1, np.where(P > 0.5, STAKE, STAKE * (1 - P) / P), -np.minimum(np.where(P > 0.5, STAKE * P / (1 - P), STAKE), LOSS_CAP * STAKE))
        Usim[:, push] = 0.0
        tot = (Usim - sim_fee_vec(rows, P, Wsim)).sum(1)
        obs = float(net.sum())
        out['p_bad'] = round(float((tot <= obs + 1e-9).mean()), 4); out['p_good'] = round(float((tot >= obs - 1e-9).mean()), 4)
        bs = rng.integers(0, n, (5000, n)); rr = net[bs].sum(1) / np.maximum(RK[bs].sum(1), 1e-9)
        out['roi90'] = [round(100 * float(np.percentile(rr, 5)), 1), round(100 * float(np.percentile(rr, 95)), 1)]
    return out


def bar(s, live):
    """the 11/24 lines, before the backtest condition (applied in the write-up where a backtest exists)"""
    n, pb, pg, hv = s['n'], s.get('p_bad'), s.get('p_good'), s['halves']
    both_neg = all(x is not None and x < 0 for x in hv); both_pos = all(x is not None and x > 0 for x in hv)
    if pb is not None and ((n >= 50 and pb <= 0.05 and both_neg) or (n >= 25 and pb <= 0.01)): return 'RETIRE LINE'
    if not live and pg is not None and n >= 100 and pg <= 0.10 and both_pos: return 'PROMOTE LINE'
    if pb is not None and n >= 15 and pb <= 0.10: return 'REVIEW LINE'
    return 'no line'


def main():
    D = json.load(open(sys.argv[1])); now = dt.datetime.fromisoformat(D['built'].replace('Z', '+00:00'))
    G = [r for r in D['rows'] if r.get('won') in (0, 1, 0.5) and isinstance(r.get('price'), (int, float)) and 0 < r['price'] < 1]
    live = collections.defaultdict(list); paper = collections.defaultdict(list); live_sub = collections.defaultdict(list)
    for r in G:
        if r.get('board_status') == 'bet':
            live[key(r)].append(r)
            if r['src'] == 'sharp': live_sub[f"{key(r)} | {r['rule']}"].append(r)
        elif r.get('board_status') == 'paper' and r['cat'] != 'watch': paper[key(r)].append(r)
        elif r.get('board_status') == 'paper' and r['cat'] == 'watch': paper['watch: ' + (r.get('rule') or '?')].append(r)
    allf = collections.defaultdict(list)                # every flag of a live rule, any status but dropped
    for r in G:
        if r.get('board_status') in ('bet', 'held', 'paper', 'pass') and r['cat'] != 'watch' and key(r) in live: allf[key(r)].append(r)
        if r['src'] == 'sharp' and r.get('board_status') in ('bet', 'held', 'paper', 'pass') and f"{key(r)} | {r['rule']}" in live_sub: allf[f"{key(r)} | {r['rule']}"].append(r)
    res = dict(built=D['built'], live={}, live_sharp_slices={}, paper={}, all_flags={})
    for k, v in live.items(): s = stats(v, now); s['line'] = bar(s, True); s['cat'] = collections.Counter(r['cat'] for r in v).most_common(1)[0][0]; res['live'][k] = s
    for k, v in live_sub.items():
        if len(v) >= 10: s = stats(v, now); s['line'] = bar(s, True); res['live_sharp_slices'][k] = s
    for k, v in paper.items():
        if len(v) >= 20: s = stats(v, now); s['line'] = bar(s, False); s['cat'] = collections.Counter(r['cat'] for r in v).most_common(1)[0][0]; res['paper'][k] = s
    for k, v in allf.items():
        if len(v) >= 10: s = stats(v, now); s['line'] = bar(s, True); res['all_flags'][k] = s
    json.dump(res, open(sys.argv[2], 'w'), indent=1)
    for sec in ('live', 'live_sharp_slices', 'all_flags', 'paper'):
        print(f'== {sec}')
        for k, s in sorted(res[sec].items(), key=lambda x: -x[1]['units']):
            print(f"{k[:58]:58} n{s['n']:4} {s['rec']:>9} {s['units']:+6.2f}u (gross {s['units_gross']:+.2f}) ROI {s['roi']}% | 14d {s['d14']['n']} {s['d14']['units']:+.2f} | 7d {s['d7']['n']} {s['d7']['units']:+.2f} | clv {s['clv']} | halves {s['halves']} | p_bad {s.get('p_bad')} p_good {s.get('p_good')} | {s['line']}")


if __name__ == '__main__':
    main()
