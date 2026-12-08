#!/usr/bin/env python3
"""Props lane audit (Sean via Kirk, 12/8). Research only: reads files, changes nothing on the board, no stake / tier / rule change.

Inputs (pin them to one commit so the output reproduces byte for byte):
  PROPS_PAPER   data/state/props_paper.jsonl       every props flag as logged (book, book price, Pinnacle fair at the flag, Pinnacle close <= 12 min out)
  BET_LOG       data/state/bet_log.json            which flags the board called real-money bets
  CLOSES        data/state/closes.jsonl.gz         independent closes: Pinnacle props, and the Novig / Kalshi quote nearest the start
  REPLAY        data/research/props_replay_1208.json   Kirk's replay of the 12/5-12/8 outage (run 48129874520): 9 missed flags with Novig / ProphetX /
                                                       Polymarket prices in the same snapshot
  RESEARCH_DIR  data/research                      the backtest result files, to count how many slices were looked at before the rules were picked
Usage: python3 sharp/research/props_audit.py PROPS_PAPER BET_LOG CLOSES REPLAY RESEARCH_DIR OUT.json OUT.md

Definitions
  price        decimal odds. ret = price - 1 on a win, -1 on a loss (pushes and voids are left out). ROI = mean ret.
  CLV          100 x (Pinnacle no-vig close at our line - 1 / price), in points of probability. Close = the logger's Pinnacle check inside
               12 minutes of the start; when it has none, the Pinnacle close in the closes file; neither -> no CLV for the row.
  fill price   the best price we could take after fees: max(book price, exchange price after fees).
               Novig fee 0.03 x p(1-p) per contract; ProphetX 2% of winnings; Polymarket US 0.11 x p(1-p); Kalshi 0.07 x p(1-p).
               Missed rows carry exchange prices from the flag snapshot. Logged rows have no exchange price at the flag; for them the
               exchange price is the Novig / Kalshi quote nearest the start (closes file), so it is a T-12 price, labelled as such.
  t            mean / standard error, clustered by game. No t under 10 rows.
Every inferential test is appended to TESTS; Holm runs over them."""
import collections, glob, gzip, json, math, os, sys, unicodedata
import numpy as np

SEED = 1208
TESTS = []
MK = {'player_shots_on_goal': 'prop_SOG', 'player_threes': 'prop_3PM', 'player_total_saves': 'prop_SAVES', 'player_anytime_td': 'prop_ANYTD'}
SUBS = ['NBA threes under', 'NHL shots on goal under', 'NHL saves under', 'NFL anytime TD (paper)', 'NFL rush outlier (paper)']
AUTO = SUBS[:3]
FEE = dict(novig=lambda p: 0.03 * p * (1 - p), polymarket=lambda p: 0.11 * p * (1 - p), kalshi=lambda p: 0.07 * p * (1 - p))
# Backtest claims behind each live rule (docs/props_2026-11-06.md, docs/nfl_props_2026-11-08.md): wins, losses, ROI %
BACKTEST = {'NBA threes under': (2453, 2198, 7.9), 'NHL saves under': (99, 54, 24.9), 'NHL shots on goal under': (1098, 1075, 5.3), 'NFL anytime TD (paper)': (538, 1033, 10.4),
            'NFL rush outlier (paper)': (65, 35, 21.9)}


def nm(s): return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower().strip()


def sub(r):
    if r.get('rule') == 'anytime td': return SUBS[3]
    if r.get('rule') == 'outlier book': return SUBS[4]
    return {'player_threes': SUBS[0], 'player_shots_on_goal': SUBS[1], 'player_total_saves': SUBS[2]}.get(r['market'], r['market'])


def ct(v, g, name=None):
    v = list(v); n = len(v)
    if n == 0: return None, None
    m = sum(v) / n
    if n < 10: return m, None
    G = collections.defaultdict(float)
    for x, k in zip(v, g): G[k] += x - m
    k = len(G)
    if k < 2: return m, None
    se = math.sqrt(sum(x * x for x in G.values()) * k / (k - 1)) / n
    t = m / se if se > 0 else None
    if name and t is not None: TESTS.append([name, t])
    return m, t


def p1(t): return 0.5 * math.erfc(t / math.sqrt(2))          # one-sided, for "greater than 0"


def eff(venue, d):
    """Decimal price after the venue's fee."""
    if d is None: return None
    if venue == 'prophetx': return 1 + (d - 1) * 0.98
    if venue in FEE: p = 1 / d; return 1 / (p + FEE[venue](p))
    return d


def load(paper, bet_log, closes, replay):
    P = [json.loads(l) for l in open(paper) if l.strip()]
    for r in P: r['sample'] = 'logged'
    M = json.load(open(replay))['rows']
    for r in M: r['sample'] = 'missed 12/5-12/8'
    BL = {r['id']: r for r in json.load(open(bet_log))['rows'] if r.get('src') == 'props'}
    ev = {str(r.get('espn')) for r in P + M}
    idx = collections.defaultdict(dict); cal = collections.defaultdict(list)
    for l in gzip.open(closes, 'rt'):
        c = json.loads(l)
        if not c['market'].startswith('prop_'): continue
        if c['venue'] in ('Pinnacle', 'Kalshi') and c['market'] in ('prop_SOG', 'prop_SAVES', 'prop_3PM') and c['side'] == 'under' and not c.get('void') and not c.get('push') \
                and c.get('p_close') is not None and c.get('outcome') is not None:
            cal[(c['venue'], c['market'])].append((str(c['event_id']), c['outcome'] - c['p_close']))
        if str(c['event_id']) in ev: idx[(str(c['event_id']), c['market'], nm(c.get('participant')), float(c['line']) if c.get('line') is not None else None, c['side'])][c['venue']] = c
    rows = []
    for r in P + M:
        d = r['price']; s = sub(r); b = BL.get('pr:' + r['key'])
        k = (str(r.get('espn')), MK.get(r['market']), nm(r['player']), float(r['line']), r['side'])
        V = idx.get(k) or ({} if r['market'] != 'player_anytime_td' else idx.get((k[0], k[1], k[2], None, 'yes'), {}))
        pin_file = (V.get('Pinnacle') or {}).get('p_close')
        close = r.get('close_fair') if r.get('close_fair') is not None else pin_file
        x = {}
        for v, d_ in (r.get('exchange') or {}).items(): x[v + ' @flag'] = eff(v, d_)
        if r['sample'] == 'logged':
            for v in ('Novig', 'Kalshi'):
                q = (V.get(v) or {}).get('close_implied')
                if q and 0.02 < q < 0.98 and (V[v].get('close_age_min') or 99) <= 30: x[v.lower() + ' @T-12'] = eff(v.lower(), 1 / q)
        best_x = max(x.values()) if x else None
        rows.append(dict(key=r['key'], game=r['odds_id'], sub=s, sample=r['sample'], flagged=r['flagged'], start=r['start'], player=r['player'], book=r['book'], price=d,
                         won=r.get('won'), graded=r.get('won') in (0, 1), fair=r.get('fair'), ev_strict=r.get('ev_strict'), close=close,
                         close_src=('logger' if r.get('close_fair') is not None else 'closes file' if pin_file is not None else None),
                         kalshi_close=(V.get('Kalshi') or {}).get('p_close'), beat_fair=r.get('beat_fair'), exch=x, exch_best=best_x,
                         fill=max(d, best_x) if best_x else d, has_exch=bool(x), bet=bool(b and b.get('board_status') == 'bet') or (r['sample'] != 'logged' and s in AUTO)))
    return rows, cal


def ret(r, key='price'): return (r[key] - 1) if r['won'] == 1 else -1.0


def block(L, label, price_key='price', reg=True):
    G = [r for r in L if r['graded']]; C = [r for r in L if r['close'] is not None and r.get(price_key)]
    roi, roi_t = ct([ret(r, price_key) for r in G], [r['game'] for r in G], f'ROI {label}' if reg else None)
    clv, clv_t = ct([100 * (r['close'] - 1 / r[price_key]) for r in C], [r['game'] for r in C], f'CLV {label}' if reg else None)
    ex = ct([100 * (r['close'] * r[price_key] - 1) for r in C], [r['game'] for r in C])[0]
    w = sum(1 for r in G if r['won'] == 1)
    return dict(flags=len(L), n=len(G), record=f'{w}-{len(G) - w}', units_025=round(0.25 * sum(ret(r, price_key) for r in G), 2), roi=round(100 * roi, 1) if roi is not None else None,
                roi_t=round(roi_t, 2) if roi_t is not None else None, n_close=len(C), clv=round(clv, 2) if clv is not None else None, clv_t=round(clv_t, 2) if clv_t is not None else None,
                expected_roi_from_close=round(ex, 1) if ex is not None else None, mean_price=round(float(np.mean([r[price_key] for r in L])), 3) if L else None)


def variants(rdir):
    """How many slices the backtests looked at before these rules were chosen: every result cell in the research files (a lower bound)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(rdir, 'props_*.json'))):
        try: out[os.path.basename(f)] = len(json.load(open(f)))
        except Exception: pass
    for f in sorted(glob.glob(os.path.join(rdir, 'props_binary_*.txt'))):
        out[os.path.basename(f)] = sum(1 for l in open(f) if ' n=' in l)
    out['props_grid_2026-11-07.md (filters)'] = 12; out['T-60 and T-180 re-runs (docs/nfl_props_2026-11-08.md)'] = 6
    return out


def kelly(e, d): return max(0.0, e / (d - 1))


def rck(e, d, alpha, beta):
    """Risk-constrained Kelly (Busseti, Ryu, Boyd 2016) for one repeated bet: maximise E log(1 + f x) subject to E (1 + f x)^(-lam) <= 1,
    lam = log(beta) / log(alpha), which bounds P(wealth ever falls to alpha) by beta."""
    if e <= 0: return 0.0
    lam = math.log(beta) / math.log(alpha); p = (1 + e) / d; best = (0.0, 0.0)
    for i in range(1, 20000):
        f = i / 20000 * min(0.999, kelly(e, d) * 1.0)
        if p * (1 + (d - 1) * f) ** (-lam) + (1 - p) * (1 - f) ** (-lam) > 1: break
        g = p * math.log(1 + (d - 1) * f) + (1 - p) * math.log(1 - f)
        if g > best[1]: best = (f, g)
    return best[0]


def simulate(prices, pfun, stakes, n_bets, paths, rng):
    """stakes: name -> ('prop', f) proportional to wealth, or ('flat', f) a fixed share of the starting bankroll."""
    out = {}
    d = rng.choice(prices, size=(paths, n_bets)); win = rng.random((paths, n_bets)) < pfun(d)
    x = np.where(win, d - 1, -1.0)
    for name, (kind, f) in stakes.items():
        if kind == 'prop': W = np.cumprod(1 + f * x, axis=1)
        else: W = np.maximum(1 + f * np.cumsum(x, axis=1), 1e-9)
        peak = np.maximum.accumulate(np.concatenate([np.ones((paths, 1)), W], axis=1), axis=1)[:, 1:]
        dd = 1 - (W / peak); mdd = dd.max(axis=1)
        out[name] = dict(p_dd30=round(float((mdd >= 0.30).mean()), 4), p_dd20=round(float((mdd >= 0.20).mean()), 4), p_dd10=round(float((mdd >= 0.10).mean()), 4), max_dd_median=round(float(np.median(mdd)), 4),
                         max_dd_p95=round(float(np.percentile(mdd, 95)), 4), growth_median_pct=round(100 * float(np.median(W[:, -1]) - 1), 2), p_end_below_start=round(float((W[:, -1] < 1).mean()), 4))
    return out


def path_dd(x, kind, f):
    W = np.cumprod(1 + f * np.array(x)) if kind == 'prop' else 1 + f * np.cumsum(x)
    peak = np.maximum.accumulate(np.concatenate([[1.0], W]))[1:]
    return round(float((1 - W / peak).max()), 4), round(100 * float(W[-1] - 1), 2)


def main():
    paper, bet_log, closes, replay, rdir, outj, outm = sys.argv[1:8]
    rows, cal = load(paper, bet_log, closes, replay)
    res = dict(rows=len(rows), logged=sum(r['sample'] == 'logged' for r in rows), missed=sum(r['sample'] != 'logged' for r in rows))
    LOG = [r for r in rows if r['sample'] == 'logged']; MIS = [r for r in rows if r['sample'] != 'logged']
    # --- reconcile the two CLV samples quoted on 12/8
    lc = [r for r in LOG if r['close_src'] == 'logger']
    res['reconcile'] = dict(
        all_logged=block(LOG, 'all logged', reg=False), logger_close_rows=dict(n=len(lc), clv=round(float(np.mean([100 * (r['close'] - 1 / r['price']) for r in lc])), 2)),
        bet_rows_any_pinnacle_or_kalshi_close=(lambda L: dict(n=len(L), clv=round(float(np.mean([100 * ((r['close'] if r['close'] is not None else r['kalshi_close']) - 1 / r['price']) for r in L])), 2)))(
            [r for r in LOG if r['bet'] and (r['close'] is not None or r['kalshi_close'] is not None)]),
        statuses=dict(collections.Counter(str(r['won']) for r in LOG)))
    # --- Q3 per sub-market (logged + missed), book price
    res['sub_markets'] = {}
    for s in SUBS:
        L = [r for r in rows if r['sub'] == s]
        if L: res['sub_markets'][s] = dict(block(L, s), logged=block([r for r in L if r['sample'] == 'logged'], s, reg=False), missed=block([r for r in L if r['sample'] != 'logged'], s, reg=False),
                                           close_sources=dict(collections.Counter(str(r['close_src']) for r in L)))
    A = [r for r in rows if r['sub'] in AUTO]
    res['auto_lane'] = block(A, 'auto lane (threes + SOG + saves)')
    res['auto_lane_logged_only'] = block([r for r in A if r['sample'] == 'logged'], 'auto logged', reg=False)
    res['all_flags'] = block(rows, 'all flags', reg=False)
    # --- Q1 fill price
    q1 = {}
    for name, L in (('missed rows, exchange price in the flag snapshot', MIS), ('missed rows, auto rules only', [r for r in MIS if r['sub'] in AUTO]),
                    ('logged auto rows with a Novig / Kalshi quote near the start (T-12 price)', [r for r in LOG if r['sub'] in AUTO and r['has_exch']])):
        if not L: continue
        X = [dict(r, xp=r['exch_best']) for r in L]
        q1[name] = dict(n=len(L), at_book=block(L, name + ' book', reg=False), at_fill=block(L, name + ' fill', 'fill', reg=False), at_exchange_only=block(X, name + ' exchange', 'xp', reg=False),
                        exchange_beats_book=sum(1 for r in L if r['exch_best'] > r['price']), mean_book=round(float(np.mean([r['price'] for r in L])), 3), mean_exchange_after_fee=round(float(np.mean([r['exch_best'] for r in L])), 3),
                        by_venue=dict(collections.Counter(max(r['exch'], key=r['exch'].get) for r in L)))
        C = [r for r in L if r['close'] is not None]
        m, t = ct([100 * (r['close'] - 1 / r['exch_best']) for r in C], [r['game'] for r in C], f'CLV at exchange price: {name[:28]}')
        q1[name]['clv_at_exchange_t'] = round(t, 2) if t is not None else None
    res['fill_price'] = q1
    res['fill_price']['missed_rows_detail'] = [dict(player=r['player'], sub=r['sub'], book=r['book'], price=r['price'], exchange_after_fee={k: round(v, 3) for k, v in r['exch'].items()}, fill=round(r['fill'], 3),
                                                    fair_at_flag=r['fair'], close=r['close'], pinnacle_moved_pts=r['beat_fair'], won=r['won']) for r in MIS]
    bf = [r['beat_fair'] for r in LOG if r['beat_fair'] is not None and r['sub'] in AUTO]
    m, t = ct(bf, list(range(len(bf))), 'Pinnacle fair moved toward our side by the close (auto rows)')
    res['pinnacle_move_flag_to_close'] = dict(n=len(bf), mean_pts=round(m, 2), t=round(t, 2) if t else None, moved_toward=sum(1 for x in bf if x > 0), moved_away=sum(1 for x in bf if x < 0), unchanged=sum(1 for x in bf if x == 0))
    # --- independent check: are Pinnacle's own prop unders calibrated at the close? (every game in the closes file, not just our flags)
    res['pinnacle_under_calibration'] = {}
    for (v, mk), L in sorted(cal.items()):
        m, t = ct([100 * x for _, x in L], [e for e, _ in L], f'calibration {v} {mk} under')
        res['pinnacle_under_calibration'][f'{v} {mk} under'] = dict(n=len(L), outcome_minus_close_pts=round(m, 2), t=round(t, 2) if t else None)
    # --- Q2 overfit
    V = variants(rdir); K = sum(V.values()); bt = {}
    for s, (w, l, roi) in BACKTEST.items():
        n = w + l; dbar = (1 + roi / 100) * n / w; p = w / n; sd = dbar * math.sqrt(p * (1 - p)); t = (roi / 100) / (sd / math.sqrt(n))
        bt[s] = dict(record=f'{w}-{l}', roi=roi, t=round(t, 2), p_one_sided=float(f'{p1(t):.2e}'), bonferroni_p=round(min(1.0, K * p1(t)), 4), survives=K * p1(t) <= 0.05)
    AG = sorted([r for r in A], key=lambda r: r['flagged']); h = len(AG) // 2
    loso = {s: block([r for r in A if r['sub'] != s], f'auto lane without {s}') for s in AUTO}
    res['overfit'] = dict(slices_looked_at=V, K=K, backtest_after_bonferroni=bt, time_split=dict(first_half=dict(block(AG[:h], 'auto first half'), to=AG[h - 1]['flagged'][:10]), second_half=dict(block(AG[h:], 'auto second half'), frm=AG[h]['flagged'][:10])),
                          leave_one_sub_market_out=loso)
    # --- Holm over every test in this script
    T = sorted(TESTS, key=lambda x: -x[1]); m_ = len(T); run = 0.0; holm = []
    for i, (nme, t) in enumerate(T): run = max(run, min(1.0, (m_ - i) * p1(t))); holm.append(dict(test=nme, t=round(t, 2), p_one_sided=round(p1(t), 5), holm=round(run, 4)))
    res['tests'] = dict(n=m_, holm=holm)
    # --- Q4 stake
    H = sorted([r for r in A if r['graded']], key=lambda r: r['flagged']); C = [r for r in A if r['close'] is not None]
    def edge(vals, groups):
        m, _ = ct(vals, groups); G = collections.defaultdict(float)
        for x, k in zip(vals, groups): G[k] += x - m
        k = len(G); se = math.sqrt(sum(v * v for v in G.values()) * k / (k - 1)) / len(vals)
        return m, se
    e_clv, se_clv = edge([r['close'] * r['price'] - 1 for r in C], [r['game'] for r in C])
    e_roi, se_roi = edge([ret(r) for r in H], [r['game'] for r in H])
    CX = [r for r in C if r['has_exch']]
    e_x, se_x = edge([r['close'] * r['exch_best'] - 1 for r in CX], [r['game'] for r in CX]) if len(CX) > 5 else (None, None)
    shr = max(0.0, e_clv - se_clv); dbar = float(np.mean([r['price'] for r in H])); alpha, beta = 0.70, 0.10
    fk = kelly(shr, dbar); fr = rck(shr, dbar, alpha, beta); fr_half = rck(shr / 2, dbar, alpha, beta)
    U = 100.0                                              # units in the bankroll: an ASSUMPTION for the unit column only (1u = 1% of bankroll)
    stakes = {'flat 0.25u (1u = 1% of bankroll)': ('flat', 0.25 / U), 'quarter Kelly': ('prop', fk / 4), f'RCK (P(30% drawdown) <= 10%)': ('prop', fr), 'RCK if only half the shrunk edge is real': ('prop', fr_half), 'full Kelly (reference)': ('prop', fk)}
    rng = np.random.default_rng(SEED); prices = np.array([r['price'] for r in H]); N, PATHS = 1000, 4000
    sims = {'edge = shrunk CLV edge': simulate(prices, lambda d: np.clip((1 + shr) / d, 0, 1), stakes, N, PATHS, rng),
            'edge = half the shrunk edge': simulate(prices, lambda d: np.clip((1 + shr / 2) / d, 0, 1), stakes, N, PATHS, rng),
            'edge = 0 (the book price is fair)': simulate(prices, lambda d: 1 / d, stakes, N, PATHS, rng)}
    x = [ret(r) for r in H]
    idxs = rng.integers(0, len(x), size=(PATHS, N)); xb = np.array(x)[idxs]; boot = {}
    for name, (kind, f) in stakes.items():
        W = np.cumprod(1 + f * xb, axis=1) if kind == 'prop' else np.maximum(1 + f * np.cumsum(xb, axis=1), 1e-9)
        peak = np.maximum.accumulate(np.concatenate([np.ones((PATHS, 1)), W], axis=1), axis=1)[:, 1:]; mdd = (1 - W / peak).max(axis=1)
        boot[name] = dict(p_dd30=round(float((mdd >= 0.30).mean()), 4), max_dd_median=round(float(np.median(mdd)), 4), max_dd_p95=round(float(np.percentile(mdd, 95)), 4), growth_median_pct=round(100 * float(np.median(W[:, -1]) - 1), 2))
    sims['bootstrap of the lane\'s own results (realized ROI, optimistic)'] = boot
    res['stake'] = dict(history_bets=len(H), mean_price=round(dbar, 3), bets_per_day=round(len(H) / max(1, len({r['flagged'][:10] for r in H})), 2),
                        clv_edge_pct=round(100 * e_clv, 2), clv_edge_se=round(100 * se_clv, 2), shrunk_edge_pct=round(100 * shr, 2), n_close=len(C),
                        roi_pct=round(100 * e_roi, 1), roi_se=round(100 * se_roi, 1), roi_minus_se_pct=round(100 * (e_roi - se_roi), 1), roi_confirms_edge=bool(e_roi - se_roi > 0), roi_contradicts_edge=bool(e_roi + 2 * se_roi < shr),
                        entry_edge_at_flag_pct=round(100 * float(np.mean([r['fair'] * r['price'] - 1 for r in A if r['fair']])), 2),
                        edge_at_exchange_price_pct=round(100 * e_x, 2) if e_x is not None else None, edge_at_exchange_se=round(100 * se_x, 2) if se_x is not None else None, n_exchange=len(CX),
                        rck=dict(alpha=alpha, beta=beta, lam=round(math.log(beta) / math.log(alpha), 3)),
                        stake_pct_of_bankroll={k: round(100 * f, 3) for k, (_, f) in stakes.items()}, stake_units_if_1u_is_1pct={k: round(100 * f, 3) for k, (_, f) in stakes.items()},
                        growth_per_bet_bp={k: round(1e4 * (((1 + shr) / dbar) * math.log(1 + (dbar - 1) * f) + (1 - (1 + shr) / dbar) * math.log(1 - f)), 3) if kind == 'prop' else round(1e4 * f * shr, 3) for k, (kind, f) in stakes.items()},
                        sim=dict(bets=N, paths=PATHS, seed=SEED, scenarios=sims), actual_path={k: dict(zip(('max_dd', 'end_pct'), path_dd(x, kind, f))) for k, (kind, f) in stakes.items()},
                        per_sub_market={s: (lambda Cs: dict(n_close=len(Cs), clv_edge_pct=round(100 * edge([r['close'] * r['price'] - 1 for r in Cs], [r['game'] for r in Cs])[0], 2),
                                                             shrunk_pct=round(100 * max(0.0, (lambda m_s: m_s[0] - m_s[1])(edge([r['close'] * r['price'] - 1 for r in Cs], [r['game'] for r in Cs]))), 2)) if len(Cs) >= 10 else dict(n_close=len(Cs)))(
                                            [r for r in C if r['sub'] == s]) for s in AUTO})
    json.dump(res, open(outj, 'w'), indent=1, sort_keys=True)
    # --- tables
    L = [f"{res['logged']} logged flags + {res['missed']} missed (12/5-12/8 replay). Tests in this script: {m_} (Holm column).", '',
         '### Per sub-market (book price; logged + missed)', '', '| Sub-market | Flags | Graded | W-L | Units at 0.25u | ROI (t) | n with close | CLV pts (t) | Expected ROI from the close | Holm p: CLV / ROI |', '|---|---|---|---|---|---|---|---|---|---|']
    hp = {h_['test']: h_['holm'] for h_ in holm}
    for s, b in list(res['sub_markets'].items()) + [('Auto lane (threes + SOG + saves)', res['auto_lane']), ('All flags', res['all_flags'])]:
        key = s if s in res['sub_markets'] else 'auto lane (threes + SOG + saves)'
        L.append(f"| {s} | {b['flags']} | {b['n']} | {b['record']} | {b['units_025']:+.2f} | " + (f"{b['roi']:+.1f}% ({b['roi_t']})" if b['roi'] is not None else '') + f" | {b['n_close']} | "
                 + (f"{b['clv']:+.2f} ({b['clv_t']})" if b['clv'] is not None else '') + ' | ' + (f"{b['expected_roi_from_close']:+.1f}%" if b['expected_roi_from_close'] is not None else '') + f" | {hp.get('CLV ' + key, '')} / {hp.get('ROI ' + key, '')} |")
    L += ['', '### Book price vs fill price', '', '| Sample | n | Exchange beats book | CLV at book | CLV at fill (best after fees) | CLV at exchange only | ROI at book | ROI at fill | ROI at exchange only |', '|---|---|---|---|---|---|---|---|---|']
    for k, q in q1.items():
        if k == 'missed_rows_detail': continue
        f_ = lambda b, a: (f"{b[a]:+.2f}" if a == 'clv' else f"{b[a]:+.1f}%") if b.get(a) is not None else ''
        L.append(f"| {k} | {q['n']} | {q['exchange_beats_book']} | {f_(q['at_book'], 'clv')} | {f_(q['at_fill'], 'clv')} | {f_(q['at_exchange_only'], 'clv')} (t {q['clv_at_exchange_t']}) | {f_(q['at_book'], 'roi')} | {f_(q['at_fill'], 'roi')} | {f_(q['at_exchange_only'], 'roi')} |")
    st = res['stake']
    L += ['', '### Stake', '', f"Auto lane, {st['history_bets']} graded bets, mean price {st['mean_price']}. CLV edge {st['clv_edge_pct']:+.2f}% of stake (SE {st['clv_edge_se']}), shrunk by one SE to {st['shrunk_edge_pct']:+.2f}%. "
          f"Realized ROI {st['roi_pct']:+.1f}% (SE {st['roi_se']}). RCK alpha {alpha}, beta {beta}.", '',
          '| Method | Stake, % of bankroll | Growth per bet (bp) | P(30% DD), shrunk edge | Median / p95 max DD, shrunk edge | P(30% DD), zero edge | Median / p95 max DD, zero edge | Max DD on the actual sequence |', '|---|---|---|---|---|---|---|---|']
    a, z = sims['edge = shrunk CLV edge'], sims['edge = 0 (the book price is fair)']
    for k in stakes:
        L.append(f"| {k} | {st['stake_pct_of_bankroll'][k]} | {st['growth_per_bet_bp'][k]} | {a[k]['p_dd30']:.1%} | {a[k]['max_dd_median']:.1%} / {a[k]['max_dd_p95']:.1%} | {z[k]['p_dd30']:.1%} | {z[k]['max_dd_median']:.1%} / {z[k]['max_dd_p95']:.1%} | {st['actual_path'][k]['max_dd']:.1%} |")
    open(outm, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()
