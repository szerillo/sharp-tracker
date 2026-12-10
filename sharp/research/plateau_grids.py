#!/usr/bin/env python3
"""12/9 (Sean via Kirk): robustness grids for two live rules, scored by scripts/plateau_check.py. Research only; no tier / size change.

Every setting tried is a row (the row count is the multiple-testing count). Return per bet = decimal-odds return at the price we could
fill, risking 1u: price - 1 on a win, -1 on a loss (pushes and voids dropped). roi = mean return; sd = per-bet SD of return (needed: these
are not even-money bets). frozen = 1 only for the setting the live rule uses (fixed before this forward data, the held-out sample).
Drawdowns, units of 1u risk per bet, bets in start order:
  closed_dd  worst peak-to-trough of realized P&L (each bet books at its settle time).
  open_dd    worst peak-to-trough of mark-to-market P&L: each bet is marked at the closing price at its start (position value at the close
             minus the stake), then replaced by its result at settle. A bet with no closing price is not marked (books at settle only).

PROPS (the live props under rule: NBA threes, NHL shots on goal, NHL saves; unders at DK / FD / Caesars).
  Rows: data/state/props_paper.jsonl pinned at props-audit-1208 (530e825daa), graded unders of those three markets. Price = the book's
  decimal price at the flag (fillable at the book). Close mark = Pinnacle's closing no-vig at our line (close_fair) x price - 1.
  Knobs: ev_min = minimum EV % vs Pinnacle's no-vig at the flag (live: 2; threes also need 4% on the strict fair, kept as logged),
         price_cap = maximum book decimal price (live: none, coded 99).
  Rows only exist above the live floors (the scanner never logged EV under 2%), so the grid can only tighten the rule.
SOCCER (the live soccer rule: Polymarket sharp flags, grade A and B, live from 11/21).
  Rows: data/state/bet_log.json soccer sharp flags (A and B), graded, not excluded; price = our cost at the flag (Polymarket plus fee);
  rank = best_rank of the flag in data/state/sharp_paper.jsonl. Close mark = the row's close price / price - 1.
  Knobs: max_rank = best account rank allowed (live: 200, the top-200 list), price_floor = minimum price (live: none, coded 0).
Usage: python3 sharp/research/plateau_grids.py PROPS_PAPER BET_LOG SHARP_PAPER OUT_DIR"""
import os, sys, csv, json, statistics, datetime as dt

PROPS_EV = [2, 3, 4, 5, 6, 7, 8]
PROPS_CAP = [1.9, 2.0, 2.1, 2.2, 2.3, 2.5, 99]
SOC_RANK = [25, 50, 75, 100, 150, 200]
SOC_FLOOR = [0.0, 0.25, 0.30, 0.35, 0.40, 0.45]


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def dd(points):
    """Max drawdown of a running sum of (time, delta) events."""
    run = peak = worst = 0.0
    for _, d in sorted(points, key=lambda x: x[0]):
        run += d; peak = max(peak, run); worst = max(worst, peak - run)
    return round(worst, 3)


def stats(bets, settle_h):
    """bets: dicts with start, ret (realized), mark (close mark or None)."""
    R = [b['ret'] for b in bets]
    n = len(R)
    if not n: return dict(n=0, roi=0.0, sd=1.0, open_dd=0.0, closed_dd=0.0)
    closed = [(ts(b['start']) + dt.timedelta(hours=settle_h), b['ret']) for b in bets]
    opn = []
    for b in bets:
        st = ts(b['start']); se = st + dt.timedelta(hours=settle_h)
        if b.get('mark') is not None:
            opn += [(st, b['mark']), (se, b['ret'] - b['mark'])]
        else:
            opn.append((se, b['ret']))
    return dict(n=n, roi=round(sum(R) / n, 5), sd=round(statistics.pstdev(R) if n > 1 else 1.0, 5), open_dd=dd(opn), closed_dd=dd(closed))


def props_rows(path):
    out = []
    for l in open(path):
        p = json.loads(l)
        if p.get('market') not in ('player_threes', 'player_shots_on_goal', 'player_total_saves') or p.get('side', 'under') != 'under': continue
        if p.get('won') not in (0, 1) or not p.get('price'): continue
        cf = p.get('close_fair')
        out.append(dict(start=p['start'], ev=p.get('ev'), price=p['price'], ret=(p['price'] - 1) if p['won'] else -1.0,
                        mark=(cf * p['price'] - 1) if cf is not None else None))
    return out


def soccer_rows(bet_log, sharp_paper):
    rank = {}
    for l in open(sharp_paper):
        q = json.loads(l); rank['p:' + q['cond']] = q.get('best_rank')
    out = []
    for r in json.load(open(bet_log))['rows']:
        if r.get('src') != 'sharp' or r.get('sport') != 'soccer' or r.get('cat') not in ('sharp A', 'sharp B'): continue
        if r.get('won') not in (0, 1) or r.get('excluded') or not r.get('price') or not 0 < r['price'] < 1: continue
        p = r['price']; c = r.get('close')
        out.append(dict(start=r['start'], price=p, rank=rank.get(r['id']), ret=(1 / p - 1) if r['won'] else -1.0,
                        mark=(c / p - 1) if c else None))
    return out


def write(path, params, rows):
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=params + ['n', 'roi', 'sd', 'open_dd', 'closed_dd', 'frozen'], lineterminator='\n')
        w.writeheader(); [w.writerow(r) for r in rows]


def main(argv):
    pp, bl, sp, od = argv[:4]
    os.makedirs(od, exist_ok=True)
    P = props_rows(pp); G = []
    for e in PROPS_EV:
        for c in PROPS_CAP:
            s = stats([b for b in P if (b['ev'] or 0) >= e and b['price'] <= c], 3)
            G.append(dict(ev_min=e, price_cap=c, **s, frozen=1 if (e, c) == (2, 99) else 0))
    write(os.path.join(od, 'plateau_props_1209.csv'), ['ev_min', 'price_cap'], G)
    S = soccer_rows(bl, sp); H = []
    for k in SOC_RANK:
        for fl in SOC_FLOOR:
            s = stats([b for b in S if b['rank'] is not None and b['rank'] <= k and b['price'] >= fl], 2.5)
            H.append(dict(max_rank=k, price_floor=fl, **s, frozen=1 if (k, fl) == (200, 0.0) else 0))
    write(os.path.join(od, 'plateau_soccer_1209.csv'), ['max_rank', 'price_floor'], H)
    print(json.dumps(dict(props_bets=len(P), props_settings=len(G), soccer_bets=len(S), soccer_no_rank=sum(1 for b in S if b['rank'] is None), soccer_settings=len(H))))


if __name__ == '__main__':
    main(sys.argv[1:])
