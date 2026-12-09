#!/usr/bin/env python3
"""Tails and systems judged on ROI at OUR prices (Sean via Kirk, 12/8). Research only: no cap, tier or size is changed here.

Inputs (pin to one commit; the output then reproduces byte for byte)
  BET_LOG       data/state/bet_log.json           every graded row: result, lane (cat), sport, our logged price, close, best later price
  SHARP_PAPER   data/state/sharp_paper.jsonl      each sharp flag: trigger time ('flagged'), our log time ('logged'), the Polymarket ask
                                                  we saw then ('price'), other venues' prices on the board then ('venues')
  SHARP_FILLS   data/polymarket/sharp_fills.jsonl the tracked accounts' own fills (time, price, dollars): the price the sharps paid
Usage: python3 sharp/research/tail_slippage.py BET_LOG SHARP_PAPER SHARP_FILLS OUT.json OUT.md

Definitions (everything uses only what was known at our log time; no look-ahead)
  sharp price   dollar-weighted price of each tracked account's FIRST fill on the flagged side, fills up to our log time (the board's 'paid').
  our price     the best all-in price we could take at the log time: min(Polymarket ask + Polymarket fee, each board venue's price, fees in).
  slippage      100 x (our price - sharp price), in cents of probability. Bins: 0 (<= 0.5c), 1, 2, 3, 4, 5, 6+ (>= 5.5c).
  delay         minutes from the trigger fill to our log time. Bins 0-5, 5-15, 15-60, 60+.
  ROI           profit per unit staked: won / price - 1, averaged. 90% intervals: 2,000 bootstrap resamples of whole games, seed 1209.
  break-even    the slippage s at which the lane's ROI is zero if every flag is filled at (sharp price + s): solves mean(won / (sharp + s)) = 1.
  slippage      It asks "how many cents worse than the sharps can we pay", using every flag. The bins then test whether flags that
                actually slipped more did worse (a price that ran because of information).
Cap rule used for the recommendation (fixed before the tables were read)
  under 30 graded flags          -> keep 3c (too few to move it)
  break-even interval below 0    -> do not tail (paper): it loses even at the sharps' own price
  break-even point <= 0          -> do not tail (paper), not proven either way
  otherwise                      -> cap = whole cents of the break-even point, at most 6; marked 'proven' only when the interval's low end > 0
  guard (added 12/9 AFTER the first run, so treat it as a second look): a cap above 3c also needs the lane's own flags that slipped more
  than 3c to show ROI > 0 on 30 or more; otherwise the cap is held at 3c. The break-even says how much room there is on average; the
  guard checks that the flags that really ran that far still paid.
Every interval or t computed is counted in TRIALS."""
import collections, datetime as dt, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp import constants as C
from sharp import lane_rules as LR

SEED, B = 1209, 2000
TRIALS = [0]
GRID = np.arange(-20.0, 20.01, 0.25) / 100          # slippage grid for the break-even solve, in probability
SLIP_BINS = ['0', '1', '2', '3', '4', '5', '6+']; DELAY_BINS = ['0-5', '5-15', '15-60', '60+']
LEAD_BINS = ['under 1h', '1-3h', '3-12h', '12-24h', '24h+']


def ep(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()


def slip_bin(c): return SLIP_BINS[int(min(6, max(0, math.floor(c + 0.5))))]


def delay_bin(m): return '0-5' if m < 5 else '5-15' if m < 15 else '15-60' if m < 60 else '60+'


def lead_bin(h): return 'under 1h' if h < 1 else '1-3h' if h < 3 else '3-12h' if h < 12 else '12-24h' if h < 24 else '24h+'


def clusters(vals, groups):
    G = collections.defaultdict(lambda: [0.0, 0])
    for v, g in zip(vals, groups): G[g][0] += v; G[g][1] += 1
    K = np.array(list(G.values()))
    return K[:, 0], K[:, 1]


def stat(rows, key='ret', name=None):
    """n, W-L, ROI, t and a 90% bootstrap interval, clustered by game."""
    rows = [r for r in rows if r.get(key) is not None]; n = len(rows)
    if not n: return dict(n=0)
    v = [r[key] for r in rows]; g = [r['event'] for r in rows]; m = sum(v) / n
    out = dict(n=n, record=f"{sum(r['won'] for r in rows)}-{sum(1 - r['won'] for r in rows)}", roi=round(100 * m, 1))
    if n >= 10:
        TRIALS[0] += 1
        s, c = clusters(v, g); k = len(s); rng = np.random.default_rng(SEED)
        idx = rng.integers(0, k, size=(B, k)); bs = s[idx].sum(axis=1) / c[idx].sum(axis=1)
        out['ci90'] = [round(100 * float(np.percentile(bs, 5)), 1), round(100 * float(np.percentile(bs, 95)), 1)]
        t = LR.t_stat(v, g); out['t'] = round(t, 2) if t is not None else None
    return out


def breakeven(rows):
    """Slippage (cents) at which ROI = 0 when every flag is filled at sharp price + s. Bootstrap interval, clustered by game."""
    rows = [r for r in rows if r.get('paid')]; n = len(rows)
    if n < 10: return dict(n=n)
    TRIALS[0] += 1
    won = np.array([r['won'] for r in rows], float); paid = np.array([r['paid'] for r in rows])
    M = won[:, None] / np.clip(paid[:, None] + GRID[None, :], 0.01, 0.99) - 1            # rows x grid: return at each slippage
    ev = [r['event'] for r in rows]; ids = {e: i for i, e in enumerate(dict.fromkeys(ev))}; k = len(ids)
    S = np.zeros((k, len(GRID))); Cn = np.zeros(k)
    for i, e in enumerate(ev): S[ids[e]] += M[i]; Cn[ids[e]] += 1
    def root(curve):
        if curve[0] <= 0: return -20.0
        if curve[-1] >= 0: return 20.0
        j = int(np.argmax(curve <= 0)); x0, x1, y0, y1 = GRID[j - 1], GRID[j], curve[j - 1], curve[j]
        return 100 * float(x0 + (x1 - x0) * y0 / (y0 - y1))
    pt = root(S.sum(axis=0) / Cn.sum()); rng = np.random.default_rng(SEED); idx = rng.integers(0, k, size=(B, k))
    bs = np.array([root(S[i].sum(axis=0) / Cn[i].sum()) for i in idx])
    return dict(n=n, breakeven_c=round(pt, 2), ci90=[round(float(np.percentile(bs, 5)), 2), round(float(np.percentile(bs, 95)), 2)], p_breakeven_above_0=round(float((bs > 0).mean()), 3),
                p_breakeven_above_3=round(float((bs > 3).mean()), 3))


def cap_rule(be, beyond=None):
    r = _cap_rule(be)
    if beyond is not None and r[0].isdigit() and int(r.split('c')[0]) > 3 and not (beyond.get('n', 0) >= 30 and beyond.get('roi', -1) > 0):
        return '3c (' + ('proven' if 'not proven' not in r else 'not proven: interval includes 0') + f"; break-even allows {r.split('c')[0]}c but flags beyond 3c did not pay)"
    return r


def diff_stat(a, b, key='ret'):
    """ROI(a) - ROI(b) with a 90% bootstrap interval (independent resamples of games in each group)."""
    if len(a) < 10 or len(b) < 10: return None
    TRIALS[0] += 1; rng = np.random.default_rng(SEED); out = []
    sa, ca = clusters([r[key] for r in a], [r['event'] for r in a]); sb, cb = clusters([r[key] for r in b], [r['event'] for r in b])
    ia = rng.integers(0, len(sa), size=(B, len(sa))); ib = rng.integers(0, len(sb), size=(B, len(sb)))
    d = sa[ia].sum(axis=1) / ca[ia].sum(axis=1) - sb[ib].sum(axis=1) / cb[ib].sum(axis=1)
    pt = float(np.mean([r[key] for r in a]) - np.mean([r[key] for r in b]))
    return dict(diff=round(100 * pt, 1), ci90=[round(100 * float(np.percentile(d, 5)), 1), round(100 * float(np.percentile(d, 95)), 1)], p_diff_above_0=round(float((d > 0).mean()), 3))


def _cap_rule(be):
    if be.get('n', 0) < 30: return 'keep 3c (under 30 flags)'
    lo, hi = be['ci90']; pt = be['breakeven_c']
    if hi < 0: return 'do not tail (paper): loses at the sharps\' own price'
    if pt <= 0: return 'do not tail (paper): not proven either way'
    cap = int(min(6, math.floor(pt)))
    return f"{cap}c ({'proven' if lo > 0 else 'not proven: interval includes 0'})"


def load(bet_log, paper, fills):
    D = json.load(open(bet_log)); R = {r['id']: r for r in D['rows']}
    F = collections.defaultdict(list)
    for l in open(fills):
        if l.strip(): f = json.loads(l); F[f['cond']].append(f)
    flags = []; skipped = collections.Counter()
    for l in open(paper):
        if not l.strip(): continue
        p = json.loads(l); r = R.get('p:' + p['cond'])
        if not r: skipped['no bet_log row']; skipped['no bet_log row'] += 1; continue
        if r.get('won') not in (0, 1) or r.get('excluded') or not p.get('price'): skipped['not graded'] += 1; continue
        t_log = ep(p['logged'])
        L = sorted([f for f in F.get(p['cond'], []) if f['bet'] == p['side'] and f.get('rank') and f['ts'] <= t_log], key=lambda f: f['ts'])
        if not L: skipped['no sharp fill before our log time'] += 1; continue
        first = {}
        for f in L: first.setdefault(f['w'], f)
        usd = sum(f['usd'] for f in first.values()); paid = sum(f['price'] * f['usd'] for f in first.values()) / usd
        ask = p['price']; pm = ask + C.exch_fee('Polymarket', ask, p['logged'], routing=False, board=False)
        q = dict((p.get('venues') or {}).get('q') or {}); q['Polymarket'] = pm
        venue = min(q, key=q.get); ours = q[venue]
        if not 0.02 < ours < 0.98 or not 0.02 < paid < 0.98: skipped['price out of range'] += 1; continue
        flags.append(dict(id=r['id'], event=str(r.get('event_id') or p['cond']), lane=r['cat'], sport=r.get('sport') or '?', won=r['won'], start=r['start'], logged=p['logged'],
                          paid=paid, ask=ask, pm=pm, ours=ours, venue=venue, slip=100 * (ours - paid), slip_ask=100 * (ask - paid), delay=(t_log - ep(p['flagged'])) / 60,
                          ret=r['won'] / ours - 1, ret_sharp=r['won'] / paid - 1, ret_pm=r['won'] / pm - 1, clv=r.get('clv_nv'), status=r.get('board_status'),
                          wallets=sorted(first), best_rank=min(f['rank'] for f in first.values()), n_acct=len(first), usd=usd, proven=any(f.get('both') for f in first.values()),
                          why=p.get('why') or r.get('rule')))
    flags.sort(key=lambda f: f['logged'])
    return D, R, flags, dict(skipped)


def section_a(flags):
    out = dict(lanes={}, bins={}, delay={}, cap_3c={})
    units = collections.defaultdict(list)
    for f in flags:
        units[f"{f['lane']} / {f['sport']}"].append(f); units[f"{f['lane']} / all sports"].append(f); units['all flags'].append(f); units[f"all lanes / {f['sport']}"].append(f)
    for u, L in sorted(units.items()):
        if len(L) < 10: continue
        be = breakeven(L); a = stat(L, 'ret'); s = stat(L, 'ret_sharp'); inside = [f for f in L if f['slip'] <= 3.5]; out_ = [f for f in L if f['slip'] > 3.5]
        out['lanes'][u] = dict(n=len(L), sharp_price=round(float(np.mean([f['paid'] for f in L])), 3), our_price=round(float(np.mean([f['ours'] for f in L])), 3),
                               slip_mean=round(float(np.mean([f['slip'] for f in L])), 2), slip_median=round(float(np.median([f['slip'] for f in L])), 2), within_minus_beyond_3c=diff_stat(inside, out_),
                               cap_curve={str(c): stat([f for f in L if f['slip'] <= c + 0.5]) for c in range(0, 7)} if len(L) >= 60 else None,
                               cap_curve_raw_ask={str(c): stat([f for f in L if f['slip_ask'] <= c + 0.5]) for c in range(0, 7)} if u == 'all flags' else None,
                               delay_median=round(float(np.median([f['delay'] for f in L])), 1), at_sharp_price=s, at_our_price=a, breakeven=be, recommended_cap=cap_rule(be, stat(out_, 'ret')),
                               within_3c=stat(inside, 'ret'), beyond_3c=stat(out_, 'ret'), clv_diag=round(float(np.mean([f['clv'] for f in L if f['clv'] is not None])), 2) if any(f['clv'] is not None for f in L) else None)
        out['bins'][u] = {b: stat([f for f in L if slip_bin(f['slip']) == b], 'ret') for b in SLIP_BINS}
        out['delay'][u] = {b: stat([f for f in L if delay_bin(f['delay']) == b], 'ret') for b in DELAY_BINS}
    # does more slippage mean a worse result on its own? (return at the SHARP price by slippage bin removes the price paid)
    out['slip_vs_result_at_sharp_price'] = {b: stat([f for f in flags if slip_bin(f['slip']) == b], 'ret_sharp') for b in SLIP_BINS}
    x = np.array([f['slip'] for f in flags]); y = np.array([f['ret_sharp'] for f in flags]); TRIALS[0] += 1
    out['slope_ret_at_sharp_price_per_cent'] = round(100 * float(np.polyfit(x, y, 1)[0]), 2)
    # walk-forward check of the cap rule: fit each lane x sport cap on the first half (by log time), apply it to the second half
    h = len(flags) // 2; first, second = flags[:h], flags[h:]; kept, all2 = [], []
    caps = {}
    for u in {(f['lane'], f['sport']) for f in first}:
        L = [f for f in first if (f['lane'], f['sport']) == u]; be = breakeven(L); rule = cap_rule(be) if be.get('n', 0) >= 10 else 'keep 3c (under 30 flags)'
        caps[u] = None if rule.startswith('do not') else (3.0 if rule.startswith('keep') else float(rule.split('c')[0]))
    for f in second:
        c = caps.get((f['lane'], f['sport']), 3.0); all2.append(f)
        if c is not None and f['slip'] <= c + 0.5: kept.append(f)
    out['walk_forward'] = dict(split_at=second[0]['logged'], fitted_caps={f'{a} / {b}': v for (a, b), v in sorted(caps.items())}, second_half_all=stat(all2), second_half_flat_3c=stat([f for f in all2 if f['slip'] <= 3.5]),
                               second_half_fitted_caps=stat(kept))
    return out


def section_b(flags):
    """Who to tail: ROI at our price by account tier x sport. The account's own record is built walk-forward from earlier flags only."""
    hist = collections.defaultdict(list)          # wallet -> [(time the game started, sport, won - paid)]
    for f in flags:                               # time order
        t = f['logged']; best_s = best_o = None
        for w in f['wallets']:
            H = [h for h in hist[w] if h[0] < t]
            hs = [h[2] for h in H if h[1] == f['sport']]; ho = [h[2] for h in H]
            if len(hs) >= 5: best_s = max(best_s, sum(hs) / len(hs)) if best_s is not None else sum(hs) / len(hs)
            if len(ho) >= 5: best_o = max(best_o, sum(ho) / len(ho)) if best_o is not None else sum(ho) / len(ho)
        f['rec_sport'] = 'no record (under 5 flags)' if best_s is None else 'winning record in this sport' if best_s > 0 else 'losing record in this sport'
        f['rec_all'] = 'no record (under 5 flags)' if best_o is None else 'winning record overall' if best_o > 0 else 'losing record overall'
        f['tier'] = 'sport-proven account (top 200 and sport top 50)' if f['proven'] else 'top-50 account' if f['best_rank'] <= 50 else 'top-200 only'
        f['rank_band'] = 'rank 1-10' if f['best_rank'] <= 10 else 'rank 11-50' if f['best_rank'] <= 50 else 'rank 51-200'
        f['accts'] = '2+ accounts' if f['n_acct'] >= 2 else '1 account'
        for w in f['wallets']: hist[w].append((f['start'], f['sport'], f['won'] - f['paid']))
    out = {}; sports = sorted({f['sport'] for f in flags})
    for dim in ('tier', 'rank_band', 'accts', 'rec_sport', 'rec_all'):
        T = {}
        for v in sorted({f[dim] for f in flags}):
            L = [f for f in flags if f[dim] == v]; T[v] = dict(all=stat(L), at_sharp_price=stat(L, 'ret_sharp'), by_sport={sp: stat([f for f in L if f['sport'] == sp]) for sp in sports})
        out[dim] = T
    # the direct question: an account that has won in THIS sport vs one that has won overall but not here
    a = [f for f in flags if f['rec_sport'].startswith('winning')]; b = [f for f in flags if f['rec_sport'].startswith('losing')]
    if len(a) >= 10 and len(b) >= 10:
        va, vb = np.array([f['ret'] for f in a]), np.array([f['ret'] for f in b]); TRIALS[0] += 1
        d = va.mean() - vb.mean(); se = math.sqrt(va.var(ddof=1) / len(va) + vb.var(ddof=1) / len(vb))
        out['winning_vs_losing_sport_record'] = dict(n_winning=len(a), n_losing=len(b), diff_roi=round(100 * float(d), 1), t=round(float(d / se), 2))
    out['sharp_B_minus_sharp_A'] = diff_stat([f for f in flags if f['lane'] == 'sharp B'], [f for f in flags if f['lane'] == 'sharp A'])
    out['top50_minus_sport_proven'] = diff_stat([f for f in flags if f['tier'] == 'top-50 account'], [f for f in flags if f['tier'].startswith('sport-proven')])
    return out


def sys_rows(R):
    out = []
    for r in R.values():
        if r.get('src') not in ('system', 'curve') or r.get('won') not in (0, 1) or r.get('excluded') or r.get('board_status') == 'dropped': continue
        p = r.get('price')
        if not isinstance(p, (int, float)) or not 0.02 < p < 0.98: continue
        cl = r.get('close'); best = r.get('best')
        out.append(dict(id=r['id'], event=str(r.get('event_id')), lane=('curve / ' if r['src'] == 'curve' else '') + r['cat'], rule=r.get('rule'), sport=r.get('sport'), won=r['won'], start=r['start'], logged=r.get('flagged') or r['start'],
                        price=p, ret=r['won'] / p - 1, close=cl, ret_close=(r['won'] / cl - 1) if isinstance(cl, (int, float)) and 0.02 < cl < 0.98 else None,
                        drift=100 * (cl - p) if isinstance(cl, (int, float)) and 0.02 < cl < 0.98 else None, lead=r.get('lead_h'),
                        better_later=100 * (p - best) if isinstance(best, (int, float)) else None, best_after=r.get('best_after_min'), clv=r.get('clv_nv'), status=r.get('board_status')))
    out.sort(key=lambda r: r['logged'])
    return out


def section_d(S):
    out = {}
    units = collections.defaultdict(list)
    for r in S:
        units[r['lane']].append(r); units['all system rows'].append(r)
        if r['status'] == 'bet': units['real-money system rows'].append(r)
    for u, L in sorted(units.items()):
        if len(L) < 30: continue
        Cc = [r for r in L if r['ret_close'] is not None]
        d = dict(at_flag_price=stat(L), by_lead={b: stat([r for r in L if r['lead'] is not None and lead_bin(r['lead']) == b]) for b in LEAD_BINS})
        if len(Cc) >= 10:
            TRIALS[0] += 1
            diff = [dict(event=r['event'], won=r['won'], ret=r['ret'] - r['ret_close']) for r in Cc]
            d['same_rows_at_flag_price'] = stat(Cc); d['same_rows_at_close_price'] = stat(Cc, 'ret_close'); d['cost_of_waiting_to_close'] = stat(diff)
            d['drift_to_close_c'] = round(float(np.mean([r['drift'] for r in Cc])), 2); d['drift_by_lead'] = {b: (lambda X: dict(n=len(X), drift_c=round(float(np.mean(X)), 2)) if X else dict(n=0))([r['drift'] for r in Cc if r['lead'] is not None and lead_bin(r['lead']) == b]) for b in LEAD_BINS}
        Bt = [r for r in L if r['better_later'] is not None]
        if Bt: d['better_price_later'] = dict(n=len(Bt), share_1c_or_more=round(float(np.mean([r['better_later'] >= 1 for r in Bt])), 3), mean_gain_c=round(float(np.mean([max(0.0, r['better_later']) for r in Bt])), 2),
                                              note='look-ahead: the best price seen at any later time; an upper bound on what patience could add')
        out[u] = d
    return out


def section_c(flags, S, R):
    """The rewritten rule (sharp/lane_rules.py) applied to every tail lane x sport, sharp C, and every system lane and rule with 30+ rows."""
    out = {}
    def add(name, rows, live=None):
        rows = sorted(rows, key=lambda r: r['logged'])
        v = LR.verdict([r['ret'] for r in rows], [r['event'] for r in rows], clv=[r['clv'] for r in rows if r.get('clv') is not None], trials=TRIALS[0]); TRIALS[0] += 1
        v['real_money_rows'] = sum(1 for r in rows if r.get('status') == 'bet'); out[name] = v
    T = collections.defaultdict(list)
    for f in flags: T[f"tail: {f['lane']} / {f['sport']}"].append(f)
    for r in R.values():                           # sharp C has no account fills attached: judged at its logged price only
        if r.get('cat') == 'sharp C' and r.get('won') in (0, 1) and isinstance(r.get('price'), (int, float)) and 0.02 < r['price'] < 0.98:
            T[f"tail: sharp C / {r.get('sport')}"].append(dict(event=str(r.get('event_id')), ret=r['won'] / r['price'] - 1, logged=r.get('flagged') or r['start'], clv=r.get('clv_nv'), status=r.get('board_status')))
    for k, L in sorted(T.items()): add(k, L)
    U = collections.defaultdict(list)
    for r in S: U[f"system lane: {r['lane']}"].append(r); U[f"system rule: {r['rule']} ({r['sport']})"].append(r)
    for k, L in sorted(U.items()):
        if len(L) >= 30 or k.startswith('system lane'): add(k, L)
    return out


def main():
    bet_log, paper, fills, outj, outm = sys.argv[1:6]
    D, R, flags, skipped = load(bet_log, paper, fills); S = sys_rows(R)
    res = dict(bet_log_built=D['built'], flags=len(flags), skipped=skipped, venue_of_our_price=dict(collections.Counter(f['venue'] for f in flags)), system_rows=len(S))
    res['A_slippage'] = section_a(flags); res['B_who_to_tail'] = section_b(flags); res['D_systems'] = section_d(S); res['C_rule'] = section_c(flags, S, R)
    res['trials'] = TRIALS[0]; res['bonferroni_t_needed'] = round(float(np.interp(0.05 / TRIALS[0], [0.5 * math.erfc(x / 100 / math.sqrt(2)) for x in range(600, 100, -1)], [x / 100 for x in range(600, 100, -1)])), 2)
    json.dump(res, open(outj, 'w'), indent=1, sort_keys=True)
    f1 = lambda s: (f"{s['roi']:+.1f}%" + (f" ({s['ci90'][0]:+.0f} to {s['ci90'][1]:+.0f})" if 'ci90' in s else '')) if s.get('n') else ''
    A = res['A_slippage']
    L = [f"bet_log built {D['built']}. {len(flags)} graded sharp flags with a sharp fill before our log time; {len(S)} graded system rows. Intervals are 90% bootstrap, clustered by game. "
         f"Intervals and t-stats computed: {TRIALS[0]} (a single result needs t of about {res['bonferroni_t_needed']} to survive that count).", '',
         '### A1. Caps: break-even slippage per tail lane x sport', '',
         '| Lane / sport | n | Sharp price | Our price | Mean slip (c) | ROI at sharp price | ROI at our price | Break-even slippage, c (90% interval) | Flags within 3c: n, ROI | Beyond 3c: n, ROI | Recommended cap |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for u, a in sorted(A['lanes'].items(), key=lambda x: (x[0] != 'all flags', ' / all sports' not in x[0], x[0].startswith('all lanes'), -x[1]['n'])):
        be = a['breakeven']
        L.append(f"| {u} | {a['n']} | {a['sharp_price']} | {a['our_price']} | {a['slip_mean']:+.2f} | {f1(a['at_sharp_price'])} | {f1(a['at_our_price'])} | " + (f"{be['breakeven_c']:+.2f} ({be['ci90'][0]:+.1f} to {be['ci90'][1]:+.1f})" if 'breakeven_c' in be else '')
                 + f" | {a['within_3c'].get('n', 0)}, {f1(a['within_3c'])} | {a['beyond_3c'].get('n', 0)}, {f1(a['beyond_3c'])} | {a['recommended_cap']} |")
    L += ['', '### A2. ROI at our price by slippage bin (cents worse than the sharps)', '', '| Lane / sport | ' + ' | '.join(SLIP_BINS) + ' |', '|---|' + '---|' * len(SLIP_BINS)]
    for u in [k for k in A['bins'] if A['lanes'][k]['n'] >= 60]:
        L.append(f'| {u} | ' + ' | '.join((f"{A['bins'][u][b]['n']}: {A['bins'][u][b]['roi']:+.0f}%" if A['bins'][u][b].get('n') else '0') for b in SLIP_BINS) + ' |')
    L.append('| all flags, return at the SHARP price (is a run-up itself a bad sign?) | ' + ' | '.join((f"{A['slip_vs_result_at_sharp_price'][b]['n']}: {A['slip_vs_result_at_sharp_price'][b]['roi']:+.0f}%") for b in SLIP_BINS) + ' |')
    L += ['', '### A2b. If the cap were c cents: flags kept and their ROI at our price', '', '| Lane / sport | ' + ' | '.join(f'cap {c}c' for c in range(0, 7)) + ' | no cap | Within 3c minus beyond 3c (90% interval) |', '|---|' + '---|' * 9]
    for u, a in A['lanes'].items():
        if not a.get('cap_curve'): continue
        d = a.get('within_minus_beyond_3c')
        L.append(f'| {u} | ' + ' | '.join(f"{a['cap_curve'][str(c)]['n']}: {a['cap_curve'][str(c)]['roi']:+.1f}%" for c in range(0, 7)) + f" | {a['n']}: {a['at_our_price']['roi']:+.1f}% | " + (f"{d['diff']:+.1f} ({d['ci90'][0]:+.0f} to {d['ci90'][1]:+.0f})" if d else '') + ' |')
    wf = A['walk_forward']
    L += ['', f"Walk-forward check: caps fitted on flags logged before {wf['split_at'][:10]}, applied to the flags after. Second half, no cap: {f1(wf['second_half_all'])} on {wf['second_half_all']['n']}. "
          f"Flat 3c cap: {f1(wf['second_half_flat_3c'])} on {wf['second_half_flat_3c']['n']}. Fitted per-lane caps: {f1(wf['second_half_fitted_caps'])} on {wf['second_half_fitted_caps'].get('n', 0)}."]
    L += ['', '### A3. ROI at our price by minutes from the trigger fill to our log', '', '| Lane / sport | ' + ' | '.join(DELAY_BINS) + ' |', '|---|' + '---|' * len(DELAY_BINS)]
    for u in [k for k in A['delay'] if A['lanes'][k]['n'] >= 60]:
        L.append(f'| {u} | ' + ' | '.join((f"{A['delay'][u][b]['n']}: {f1(A['delay'][u][b])}" if A['delay'][u][b].get('n') else '0') for b in DELAY_BINS) + ' |')
    Bw = res['B_who_to_tail']
    L += ['', '### B. Who to tail: ROI at our price by account tier', '', '| Slice | n | ROI at our price | ROI at sharp price | By sport (n: ROI) |', '|---|---|---|---|---|']
    for dim in ('tier', 'rank_band', 'accts', 'rec_sport', 'rec_all'):
        for v, t in Bw[dim].items():
            L.append(f"| {v} | {t['all'].get('n', 0)} | {f1(t['all'])} | {f1(t['at_sharp_price'])} | " + '; '.join(f"{sp} {s['n']}: {s['roi']:+.0f}%" for sp, s in t['by_sport'].items() if s.get('n', 0) >= 10) + ' |')
    L += ['', '### C. The rewritten rule applied (flag only)', '', '| Lane | n (real money) | ROI at our price (90% interval) | t | Thirds, oldest to newest | Read | CLV, diagnostic only |', '|---|---|---|---|---|---|---|']
    for k, v in res['C_rule'].items():
        if not v.get('n'): continue
        L.append(f"| {k} | {v['n']} ({v['real_money_rows']}) | {v['roi']:+.1f}%" + (f" ({v['ci90'][0]:+.0f} to {v['ci90'][1]:+.0f})" if v.get('ci90') else '') + f" | {v.get('t')} | " + ' / '.join(f'{x:+.0f}%' if x is not None else '' for x in v['thirds'])
                 + f" | {v['flag']}: {v['why']} | " + (f"{v['clv']:+.2f} ({v['clv_n']})" if v.get('clv') is not None else '') + ' |')
    L += ['', '### D. Systems: ROI at the flag price, by time to the start, and the cost of waiting', '', '| Lane | n | ROI at flag price | ' + ' | '.join(LEAD_BINS) + ' | Same rows at the close price | Cost of waiting to the close (ROI pts) | Price drift to close (c) | A 1c+ better price showed up later |', '|---|---|---|' + '---|' * len(LEAD_BINS) + '---|---|---|---|']
    for u, d in res['D_systems'].items():
        L.append(f"| {u} | {d['at_flag_price']['n']} | {f1(d['at_flag_price'])} | " + ' | '.join((f"{d['by_lead'][b]['n']}: {d['by_lead'][b]['roi']:+.0f}%" if d['by_lead'][b].get('n') else '0') for b in LEAD_BINS)
                 + f" | {f1(d.get('same_rows_at_close_price', {}))} | {f1(d.get('cost_of_waiting_to_close', {}))} | {d.get('drift_to_close_c', '')} | " + (f"{d['better_price_later']['share_1c_or_more']:.0%} of {d['better_price_later']['n']}" if d.get('better_price_later') else '') + ' |')
    open(outm, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()
