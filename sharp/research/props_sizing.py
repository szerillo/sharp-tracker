#!/usr/bin/env python3
"""Props lane sizing (Sean via Kirk, 12/9). Recommendation only: nothing here changes a stake, tier or cap.
Every bar is fixed in docs/research/PROPS_SIZING_PREREG_2026-12-09.md (committed before this script produced a number).

Inputs: BET_LOG (data/state/bet_log.json), PROPS_PAPER (data/state/props_paper.jsonl)
Usage: python3 sharp/research/props_sizing.py BET_LOG PROPS_PAPER OUT.json OUT.md [--negative "SUB-MARKET NAME"] [--strict-prereg]

--negative SUB   the outside check: that sub-market's results are redrawn at break-even and its close set to the price (zero edge).
                 Found while building it: under bar 1 as written, a sub-market with under 200 fills takes 0.5 x the POOLED slope and its own
                 data is never consulted, so a zero-edge sub-market would still be staked. The negative run therefore applies one amendment
                 to the zeroed sub-market: slope used = min(its own slope, 0.5 x pooled). --strict-prereg turns the amendment off, to show
                 what the rule as written does. 12/9 (Sean GO): the amendment is now ON in the real table too (it can only lower a stake).

Fill price: bet_log 'price' (implied probability at the venue, fees in). decimal = 1 / price. Venues here are books (no fee); an
exchange row would already carry its fee in the logged price (FEES below is the schedule, used only if a row logs a raw exchange price).
raw edge = Pinnacle fair at the flag x decimal - 1. realized return = decimal - 1 on a win, -1 on a loss.
Shrink, RCK and the expand / retire rule: exactly as pre-registered."""
import collections, json, math, os, sys
import numpy as np

SEED, BOOT, PATHS, N_BETS = 1209, 2000, 5000, 500
BANKROLL_U = 100.0                 # ASSUMPTION: 1u = 1% of bankroll. Scales the unit columns only.
DD_U, DD_P = 20.0, 0.05            # bar 2: P(max drawdown >= 20u over 500 bets) <= 5%
MIN_N = 200
FEES = dict(Novig=lambda p: 0.03 * p * (1 - p), Kalshi=lambda p: 0.07 * p * (1 - p), Polymarket=lambda p: 0.0695 * p * (1 - p))   # ProphetX: 0.025 x p(1-p) at the fill since 12/9, 2% of net winnings before
AUTO = ['NBA threes under', 'NHL shots on goal under', 'NHL saves under']
PAPER = ['NFL anytime TD (paper)']
TODAY_U = 0.5           # 12/9 23:40 ET (Sean): live props at 0.5u
FLAT_CAP_U = 0.5        # hard cap (Sean yes 12/10): no sizing output may exceed the flat rule's stake


def sub(mk, rule):
    if 'threes' in mk: return AUTO[0]
    if 'shots_on_goal' in mk: return AUTO[1]
    if 'saves' in mk: return AUTO[2]
    if 'anytime_td' in mk: return PAPER[0]
    return f'other ({mk})'


def load(bet_log, paper, negative=None):
    P = {}
    for l in open(paper):
        if l.strip(): p = json.loads(l); P['pr:' + p['key']] = p
    D = json.load(open(bet_log)); rows = []
    for r in D['rows']:
        if r.get('src') != 'props' or r.get('won') not in (0, 1) or r.get('excluded'): continue
        p = P.get(r['id']) or {}; price = r.get('price')
        if not isinstance(price, (int, float)) or not 0.02 < price < 0.98: continue
        s = sub(p.get('market') or r.get('market') or '', r.get('rule'))
        if (s in AUTO and r.get('board_status') != 'bet') or s.startswith('other'): continue        # the auto lane = rows the board called bets
        d = 1 / price; fair = p.get('fair'); close = p.get('close_fair')
        rows.append(dict(id=r['id'], game=str(r.get('event_id') or p.get('odds_id')), sub=s, flagged=r.get('flagged') or r['start'], d=d, won=r['won'], venue=r.get('venue'),
                         raw=(fair * d - 1) if fair else None, clv=(close * d - 1) if close else None, ret=(d - 1) if r['won'] else -1.0, size=r.get('size')))
    rows.sort(key=lambda x: x['flagged'])
    if negative:
        rng = np.random.default_rng(SEED)
        for x in rows:
            if x['sub'] == negative:
                x['won'] = int(rng.random() < 1 / x['d']); x['ret'] = (x['d'] - 1) if x['won'] else -1.0; x['clv'] = 0.0
    return D['built'], rows


def boot_ratio(L, num, den):
    """Point and 90% interval for mean(num) / mean(den), whole games resampled."""
    L = [x for x in L if x.get(num) is not None and x.get(den) is not None]
    if len(L) < 5: return None
    G = collections.defaultdict(lambda: [0.0, 0.0])
    for x in L: G[x['game']][0] += x[num]; G[x['game']][1] += x[den]
    K = np.array(list(G.values())); rng = np.random.default_rng(SEED); idx = rng.integers(0, len(K), size=(BOOT, len(K)))
    a = K[idx][:, :, 0].sum(axis=1); b = K[idx][:, :, 1].sum(axis=1); b = np.where(np.abs(b) < 1e-9, 1e-9, b); bs = a / b
    pt = K[:, 0].sum() / K[:, 1].sum() if abs(K[:, 1].sum()) > 1e-9 else 0.0
    return dict(n=len(L), slope=round(float(pt), 3), ci90=[round(float(np.percentile(bs, 5)), 2), round(float(np.percentile(bs, 95)), 2)])


def roi_ci(L):
    n = len(L)
    if n < 5: return dict(n=n)
    G = collections.defaultdict(lambda: [0.0, 0])
    for x in L: G[x['game']][0] += x['ret']; G[x['game']][1] += 1
    K = np.array(list(G.values())); rng = np.random.default_rng(SEED); idx = rng.integers(0, len(K), size=(BOOT, len(K)))
    bs = K[idx][:, :, 0].sum(axis=1) / K[idx][:, :, 1].sum(axis=1); m = sum(x['ret'] for x in L) / n
    return dict(n=n, record=f"{sum(x['won'] for x in L)}-{n - sum(x['won'] for x in L)}", roi=round(100 * m, 1), ci90=[round(100 * float(np.percentile(bs, 5)), 1), round(100 * float(np.percentile(bs, 95)), 1)])


def slopes(L):
    """Later half by flag time: realized slope, CLV slope, and the one used (the smaller, clipped to 0..1)."""
    L = [x for x in L if x['raw'] is not None]; late = L[len(L) // 2:]
    real = boot_ratio(late, 'ret', 'raw'); clv = boot_ratio(late, 'clv', 'raw')
    cand = [s['slope'] for s in (real, clv) if s]
    return dict(realized=real, clv=clv, used=round(float(min(1.0, max(0.0, min(cand)))), 3) if cand else 0.0, first_half_realized=boot_ratio(L[:len(L) // 2], 'ret', 'raw'), full_realized=boot_ratio(L, 'ret', 'raw'))


def same_game_rho(L):
    """Correlation of results between bets in the same game (residual from each bet's break-even probability), floored at 0."""
    G = collections.defaultdict(list)
    for x in L: G[x['game']].append((x['won'] - 1 / x['d']) / math.sqrt((1 / x['d']) * (1 - 1 / x['d'])))
    pairs = [(a, b) for v in G.values() if len(v) > 1 for i, a in enumerate(v) for b in v[i + 1:]]
    if len(pairs) < 10: return 0.0, len(pairs)
    return max(0.0, float(np.mean([a * b for a, b in pairs]))), len(pairs)


def risk_of(stake, d): return stake if d >= 2 else stake / (d - 1)          # plus money risks the stake; favourites are bet to win it


def build_paths(L, edge, rho):
    """5,000 paths of 500 bets: whole games drawn with replacement; returns per-unit-stake P&L and the sub-market index of every bet."""
    from statistics import NormalDist
    G = collections.defaultdict(list)
    for x in L: G[x['game']].append(x)
    games = list(G.values()); subs = sorted({x['sub'] for x in L}); si = {s: i for i, s in enumerate(subs)}
    rng = np.random.default_rng(SEED); D = np.zeros((PATHS, N_BETS)); S = np.zeros((PATHS, N_BETS), dtype=int); Z = np.zeros((PATHS, N_BETS))
    for p in range(PATHS):
        k = 0
        while k < N_BETS:
            g = games[rng.integers(0, len(games))]; zg = rng.standard_normal()
            for x in g:
                if k >= N_BETS: break
                D[p, k] = x['d']; S[p, k] = si[x['sub']]; Z[p, k] = math.sqrt(rho) * zg + math.sqrt(1 - rho) * rng.standard_normal(); k += 1
    U = np.vectorize(NormalDist().cdf)(Z)
    def pnl(e_by_sub):
        e = np.array([e_by_sub.get(s, 0.0) for s in subs])[S]; win = U < np.clip((1 + e) / D, 0, 1)
        unit_risk = np.where(D >= 2, 1.0, 1.0 / (D - 1))
        return np.where(win, unit_risk * (D - 1), -unit_risk)                   # P&L per 1u of stake under the unit rule
    return subs, S, pnl


def score(X, S, subs, stake_by_sub):
    st = np.array([stake_by_sub.get(s, 0.0) for s in subs])[S]; W = np.cumsum(X * st, axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.zeros((W.shape[0], 1)), W], axis=1), axis=1)[:, 1:]; mdd = (peak - W).max(axis=1)
    return dict(expected_units=round(float(W[:, -1].mean()), 2), median_units=round(float(np.median(W[:, -1])), 2), max_dd_median=round(float(np.median(mdd)), 2), max_dd_worst_5pct=round(float(np.percentile(mdd, 95)), 2),
                p_down_20u=round(float((mdd >= DD_U).mean()), 4), p_finish_below_0=round(float((W[:, -1] < 0).mean()), 3))


def main():
    argv = sys.argv[1:]; negative = None; strict = '--strict-prereg' in argv
    if strict: argv.remove('--strict-prereg')
    if '--negative' in argv: i = argv.index('--negative'); negative = argv[i + 1]; del argv[i:i + 2]
    bet_log, paper, outj, outm = argv[:4]
    built, rows = load(bet_log, paper, negative)
    A = [x for x in rows if x['sub'] in AUTO]; pooled = slopes(A)
    T = {}
    for s in AUTO + PAPER:
        L = [x for x in rows if x['sub'] == s]
        if not L: continue
        sl = slopes(L); n = len(L); raw = float(np.mean([x['raw'] for x in L if x['raw'] is not None])) if any(x['raw'] is not None for x in L) else 0.0
        small = n < MIN_N; own = sl['used']
        used = round(0.5 * pooled['used'], 3) if small else own
        # 12/9 (Sean GO 21:40 ET, TD's recommendation): the own-slope amendment is ON for every sub-market (it was negative-run only):
        # slope used = min(rule as written, its own slope). It can only lower a stake. --strict-prereg turns it off (rule as written).
        if not strict: used = min(used, own)
        shr = used * raw; dbar = float(np.mean([x['d'] for x in L])); C = [x for x in L if x['clv'] is not None]
        T[s] = dict(n=n, roi=roi_ci(L), clv_edge_pct=round(100 * float(np.mean([x['clv'] for x in C])), 2) if C else None, n_close=len(C), raw_edge_pct=round(100 * raw, 2), slope=sl, own_slope=own, slope_used=used,
                    small_sample_flag=small, shrunk_edge_pct=round(100 * shr, 3), mean_decimal=round(dbar, 3), full_kelly_pct=round(100 * max(0.0, shr / (dbar - 1)), 3), today_u=TODAY_U if s in AUTO else 0.0)
    rho, npairs = same_game_rho(A)
    edge = {s: T[s]['shrunk_edge_pct'] / 100 for s in T}
    subs, S, pnl = build_paths(A, edge, rho); X = pnl(edge); X0 = pnl({s: 0.0 for s in T})
    kelly_u = {s: T[s]['full_kelly_pct'] / 100 * BANKROLL_U for s in AUTO if s in T}
    lo, hi = 0.0, 1.0
    for _ in range(30):
        k = (lo + hi) / 2
        if score(X, S, subs, {s: k * kelly_u[s] for s in kelly_u})['p_down_20u'] <= DD_P: lo = k
        else: hi = k
    k = 1.0 if score(X, S, subs, kelly_u)['p_down_20u'] <= DD_P else lo
    r05 = lambda u: round(math.floor(u / 0.05 + 1e-9) * 0.05, 2)            # rounded DOWN to 0.05u, so the rounded stake never breaks the bar
    for s in T:
        T[s]['rck_fraction_of_kelly'] = round(k, 3); T[s]['rck_stake_u_exact'] = round(k * kelly_u.get(s, 0.0), 3); T[s]['rck_stake_u'] = min(FLAT_CAP_U, r05(k * kelly_u.get(s, 0.0))) if s in kelly_u else 0.0
        t = T[s]; lo_ci = (t['roi'].get('ci90') or [None])[0]
        if t['shrunk_edge_pct'] <= 0 or (t['n'] >= MIN_N and t['roi']['roi'] < -3): t['call'] = 'RETIRE TO PAPER: ' + ('shrunk edge <= 0' if t['shrunk_edge_pct'] <= 0 else 'ROI under -3% at n >= 200')
        elif t['shrunk_edge_pct'] > 0 and lo_ci is not None and lo_ci > -1 and t['n'] >= MIN_N: t['call'] = 'EXPAND: shrunk edge > 0, ROI lower bound > -1%, n >= 200'
        else: t['call'] = 'HOLD at today\'s stake: ' + ('n under 200' if t['n'] < MIN_N else 'ROI lower bound not above -1%')
    opts = {'(a) flat 0.5u (today)': {s: TODAY_U for s in kelly_u}, '(b) RCK on the shrunk edge': {s: T[s]['rck_stake_u'] for s in kelly_u}, '(c) half of (b)': {s: min(FLAT_CAP_U, r05(T[s]['rck_stake_u_exact'] / 2)) for s in kelly_u}}
    O = {name: dict(stakes=st, at_shrunk_edge=score(X, S, subs, st), at_zero_edge=score(X0, S, subs, st)) for name, st in opts.items()}
    res = dict(bet_log_built=built, negative=negative, strict_prereg=strict, fills=len(rows), auto_fills=len(A), pooled_auto_slope=pooled, same_game_correlation=round(rho, 3), same_game_pairs=npairs, bankroll_units_assumed=BANKROLL_U,
               bar=dict(drawdown_u=DD_U, p=DD_P, bets=N_BETS, paths=PATHS, seed=SEED, min_n=MIN_N), sub_markets=T, options=O, venues=dict(collections.Counter(x['venue'] for x in rows)))
    json.dump(res, open(outj, 'w'), indent=1, sort_keys=True)
    f = lambda s: f"{s['slope']:+.2f} ({s['ci90'][0]:+.1f} to {s['ci90'][1]:+.1f}, n {s['n']})" if s else 'n/a'
    L = [f"bet_log built {built}. {len(rows)} graded props fills ({len(A)} in the auto lane)." + (f" NEGATIVE CONTROL: {negative} set to zero edge" + (' (rule as written, no amendment).' if strict else ' (own-slope amendment on).') if negative else ''), '',
         f"Pooled auto-lane slope, later half: realized {f(pooled['realized'])}; CLV {f(pooled['clv'])}; used {pooled['used']}. Same-game result correlation {rho:.3f} ({npairs} pairs). Bankroll assumed {BANKROLL_U:.0f}u.", '',
         '### Per sub-market', '', '| Sub-market | n fills | ROI at our prices (90% interval) | CLV edge | Raw edge at flag | Realized slope, later half | CLV slope, later half | Slope used | Shrunk edge | Full Kelly | RCK fraction | RCK stake | Today | Call |', '|---|' + '---|' * 13]
    for s, t in T.items():
        L.append(f"| {s} | {t['n']} | {t['roi'].get('roi', 0):+.1f}% ({t['roi']['ci90'][0]:+.0f} to {t['roi']['ci90'][1]:+.0f}), {t['roi']['record']} | " + (f"{t['clv_edge_pct']:+.2f}% ({t['n_close']})" if t['clv_edge_pct'] is not None else '') +
                 f" | {t['raw_edge_pct']:+.2f}% | {f(t['slope']['realized'])} | {f(t['slope']['clv'])} | {t['slope_used']}" + (' (0.5 x pooled: n under 200)' if t['small_sample_flag'] and t['slope_used'] != t['own_slope'] else '') +
                 f" | {t['shrunk_edge_pct']:+.2f}% | {t['full_kelly_pct']:.2f}% | {t['rck_fraction_of_kelly']} | {t['rck_stake_u']:.2f}u (exact {t['rck_stake_u_exact']}) | {t['today_u']:.2f}u | {t['call']} |")
    L += ['', '### Stake options for the lane (500 bets, 5,000 paths)', '', '| Option | Stakes (threes / shots / saves) | Expected units | Median max drawdown | Worst 5% max drawdown | P(down 20u) | If the edge is zero: expected units, worst 5% drawdown, P(down 20u) |', '|---|---|---|---|---|---|---|']
    for name, o in O.items():
        a, z = o['at_shrunk_edge'], o['at_zero_edge']
        L.append(f"| {name} | " + ' / '.join(f"{o['stakes'].get(s, 0):.2f}u" for s in AUTO) + f" | {a['expected_units']:+.1f} | {a['max_dd_median']:.1f}u | {a['max_dd_worst_5pct']:.1f}u | {a['p_down_20u']:.1%} | {z['expected_units']:+.1f}, {z['max_dd_worst_5pct']:.1f}u, {z['p_down_20u']:.1%} |")
    open(outm, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()
