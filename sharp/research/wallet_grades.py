#!/usr/bin/env python3
"""Wallet grading per wallet x sport, walk-forward (Sean 12/5, from Sharp Flow's method). Paper research only.
Rules are fixed in docs/research/WALLET_GRADES_PREREG_2026-12-05.md (committed before any out-of-sample number).

Usage: python3 sharp/research/wallet_grades.py ROOT CLOSES.jsonl.gz BET_LOG.json OUT.json
  ROOT holds data/polymarket/sharp_fills.jsonl and data/<sport>/schedule.json (the repo root, or a copy)."""
import collections, datetime as dt, gzip, json, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
CUTS = ['2026-11-16', '2026-11-23', '2026-11-30']
MIN_N, CAP, TWO_SIDED, MM_SHARE = 20, 0.40, 0.25, 0.30
OPP = {'home': 'away', 'away': 'home', 'over': 'under', 'under': 'over'}


def ts(s):
    s = s.strip().replace(' ', 'T')
    if s.endswith('Z'): s = s[:-1] + '+00:00'
    if s.endswith('+00'): s += ':00'
    if re.match(r'.*T\d\d:\d\d\+', s): s = s.replace('+', ':00+', 1)
    return dt.datetime.fromisoformat(s).timestamp()


def day(s): return s[:10]


def load_fills(root):
    import sharp.sharp_live as SL
    SL.ROOT = root; SL._SCHED = None
    F = [json.loads(l) for l in open(os.path.join(root, 'data', 'polymarket', 'sharp_fills.jsonl')) if l.strip()]
    for f in F: f['side'] = f.get('bet')          # map_rows reads the bought outcome from 'side'
    SL.map_rows(F)
    out = []
    for f in F:
        if not f.get('event_id') or f['side_std'] not in OPP: continue        # soccer Yes / No (not_home / not_away) left out
        if f['ts'] >= ts(f['game_start']): continue
        ln = f.get('line')
        if f['mtype'] == 'spread':
            m = re.match(r'^spread:\s*(.+?)\s*\(', f.get('q') or '', re.I)
            if not m or ln is None: continue
            ln = ln if (m.group(1).strip().lower() == (f['bet'] or '').strip().lower()) else -ln
        elif f['mtype'] == 'ml': ln = None
        f['side_line'] = ln
        out.append(f)
    return out


def finals(root):
    R = {}
    for sp in ('nfl', 'nba', 'nhl', 'cfb', 'cbb', 'soccer'):
        try: S = json.load(open(os.path.join(root, 'data', sp, 'schedule.json')))
        except Exception: continue
        for k, v in S.items():
            try:
                if not v.get('completed'): continue
                R[str(k)] = (float(v['home_team']['score']), float(v['away_team']['score']))
            except Exception: pass
    return R


def won(mk, side, line, fin):
    h, a = fin
    if mk == 'ml': d = (h - a) if side == 'home' else (a - h)
    elif mk == 'spread': d = ((h - a) if side == 'home' else (a - h)) + line
    else: d = (h + a - line) if side == 'over' else (line - h - a)
    return None if d == 0 else int(d > 0)


def pin_index(path, events):
    P = {}
    for l in gzip.open(path, 'rt'):
        r = json.loads(l)
        if r.get('venue', '').lower().startswith('pinn') and r['market'] in ('ml', 'spread', 'total') and str(r['event_id']) in events:
            P[(str(r['event_id']), r['market'], r['side'], None if r['market'] == 'ml' else float(r['line']))] = (r['p_close'], r['close_implied'])
    return P


def positions(F):
    """Wallet x game x market family. Returns dicts with the net direction, net dollars, price, line, two-sided and arb flags."""
    G = collections.defaultdict(list)
    for f in F: G[(f['w'], f['event_id'], f['mtype'])].append(f)
    out = []
    for (w, ev, mk), L in G.items():
        usd = collections.Counter(); pv = collections.Counter(); lines = collections.defaultdict(collections.Counter)
        for f in L:
            usd[f['side_std']] += f['usd']; pv[f['side_std']] += f['usd'] * f['price']; lines[f['side_std']][f['side_line']] += f['usd']
        sides = sorted(usd, key=lambda s: -usd[s]); big = sides[0]; small = OPP[big]
        two = usd[small] >= TWO_SIDED * usd[big] and usd[small] > 0
        avg = lambda s: pv[s] / usd[s]
        arb = two and avg(big) + avg(small) < 1.0
        f0 = L[0]
        out.append(dict(w=w, event=ev, mk=mk, sport=f0['sport'], start=f0['game_start'], side=big, net=usd[big] - usd[small], gross=usd[big] + usd[small],
                        price=avg(big), line=lines[big].most_common(1)[0][0], two=two, arb=arb))
    return out


def excluded(P):
    by_w = collections.defaultdict(list)
    for p in P: by_w[p['w']].append(p)
    X = {}
    for w, L in by_w.items():
        twos = [p for p in L if p['two']]
        days = collections.Counter(day(p['start']) for p in twos)
        if len(L) >= 10 and len(twos) >= MM_SHARE * len(L): X[w] = 'market maker'
        elif sum(1 for d, n in days.items() if n >= 2) >= 2: X[w] = 'clear trader'
        elif sum(1 for p in L if p['arb']) >= 2: X[w] = 'arbitrage'
    return X


def grade(p, FIN, PIN):
    fin = FIN.get(p['event'])
    if not fin: return None
    y = won(p['mk'], p['side'], p['line'], fin)
    if y is None: return None
    c = PIN.get((p['event'], p['mk'], p['side'], None if p['mk'] == 'ml' else float(p['line'])))
    if not c or not isinstance(c[0], (int, float)) or not isinstance(c[1], (int, float)): return None
    pr = p.get('price')
    return dict(won=y, nv=c[0], vig=c[1], lift=y - c[0], lift_vig=y - c[1],
                roi=((1 - pr) / pr if y else -1.0) if pr else None, roi_pin=((1 - c[1]) / c[1] if y else -1.0))


def check_no_leak(folds):
    """The walk-forward check. Raises if a grade used a game on or after its cutoff, or a scored game started before it."""
    for f in folds:
        D = ts(f['cut'] + 'T00:00Z')
        bad_fit = [s for s in f['fit_starts'] if ts(s) >= D]
        bad_score = [s for s in f['score_starts'] if ts(s) < D or (f.get('end') and ts(s) >= ts(f['end'] + 'T00:00Z'))]
        if bad_fit or bad_score: raise AssertionError(f"leak in fold {f['cut']}: {len(bad_fit)} fitting rows on/after cutoff, {len(bad_score)} scored rows outside the window")
    return True


def wallet_grades(Pg):
    W = collections.defaultdict(list)
    for p in Pg: W[(p['w'], p['sport'])].append(p)
    G = {}
    for k, L in W.items():
        lift = np.array([p['g']['lift'] for p in L]); roi = np.array([p['g']['roi'] for p in L if p['g']['roi'] is not None])
        se = float(lift.std(ddof=1) / np.sqrt(len(L))) if len(L) > 1 else None
        G[k] = dict(n=len(L), lift=float(lift.mean()), t=(float(lift.mean()) / se) if se else None, roi=float(roi.mean()) if len(roi) else None)
        G[k]['qual'] = G[k]['n'] >= MIN_N
        G[k]['good'] = G[k]['qual'] and G[k]['lift'] > 0 and (G[k]['roi'] or 0) > 0
        G[k]['good_t1'] = G[k]['qual'] and (G[k]['t'] or 0) >= 1
    return G


def margin(L):
    """Signed dollars by direction (+ for the first direction of the pair), each wallet capped at CAP of gross."""
    T = sum(p['net'] for p in L)
    if not T: return 0.0, None
    c = CAP * T if len(L) > 1 else T
    m = collections.Counter()
    for p in L: m[p['side']] += min(p['net'], c)
    sides = sorted(m, key=lambda s: -m[s]); a = sides[0]
    return m[a] - m.get(OPP[a], 0.0), a


def signals(P, good, X, FIN, PIN, kind):
    """One signal per game x market family: from good wallets (kind='graded') or every non-excluded wallet (kind='all')."""
    G = collections.defaultdict(list)
    for p in P:
        if p['w'] in X or p['arb'] or p['net'] <= 0: continue
        if kind == 'graded' and (p['w'], p['sport']) not in good: continue
        G[(p['event'], p['mk'])].append(p)
    out = []
    for (ev, mk), L in G.items():
        m, side = margin(L)
        if not side or m <= 0: continue
        ln = collections.Counter()
        for p in L:
            if p['side'] == side: ln[p['line']] += p['net']
        s = dict(event=ev, mk=mk, sport=L[0]['sport'], start=L[0]['start'], side=side, line=ln.most_common(1)[0][0], margin=m,
                 n_for=len({p['w'] for p in L if p['side'] == side}), n_against=len({p['w'] for p in L if p['side'] != side}))
        s['g'] = grade(dict(s, price=None), FIN, PIN)
        out.append(s)
    return out


def summarize(S, key='lift_vig'):
    S = [s for s in S if s.get('g')]
    if not S: return dict(n=0)
    y = np.array([s['g'][key] for s in S]); ev = [s['event'] for s in S]
    # standard error clustered by game
    Gc = collections.defaultdict(float)
    for v, e in zip(y - y.mean(), ev): Gc[e] += v
    m = len(Gc); se = float(np.sqrt(sum(v * v for v in Gc.values())) / len(y) * np.sqrt(m / (m - 1))) if m > 1 else None
    w = sum(s['g']['won'] for s in S)
    return dict(n=len(S), games=m, record=f"{w}-{len(S) - w}", lift_nv=round(100 * float(np.mean([s['g']['lift'] for s in S])), 2),
                lift_vig=round(100 * float(np.mean([s['g']['lift_vig'] for s in S])), 2), se=round(100 * se, 2) if se else None,
                t=round(float(y.mean()) / se, 2) if se else None, ci95=[round(100 * (float(y.mean()) - 1.96 * se), 2), round(100 * (float(y.mean()) + 1.96 * se), 2)] if se else None,
                roi_pin=round(100 * float(np.mean([s['g']['roi_pin'] for s in S])), 1))


def main():
    root, closes, bl, outp = sys.argv[1:5]
    F = load_fills(root); FIN = finals(root)
    PIN = pin_index(closes, {f['event_id'] for f in F})
    P = positions(F)
    for p in P: p['g'] = grade(p, FIN, PIN)
    last = max(p['start'] for p in P if p['g'])[:10]
    ends = CUTS[1:] + [None]
    folds, OOS, OOS_all, OOS_t1, grades_out = [], [], [], [], {}
    for D, E in zip(CUTS, ends):
        Dt = ts(D + 'T00:00Z'); Et = ts(E + 'T00:00Z') if E else 1e18
        fitP = [p for p in P if ts(p['start']) < Dt]
        X = excluded(fitP)
        Gw = wallet_grades([p for p in fitP if p['g'] and p['w'] not in X and not p['arb']])
        good = {k for k, g in Gw.items() if g['good']}; good_t1 = {k for k, g in Gw.items() if g['good_t1']}
        scoreP = [p for p in P if Dt <= ts(p['start']) < Et]
        S = signals(scoreP, good, X, FIN, PIN, 'graded'); A = signals(scoreP, good, X, FIN, PIN, 'all'); T1 = signals(scoreP, good_t1, X, FIN, PIN, 'graded')
        for s in S + A + T1: s['fold'] = D
        OOS += S; OOS_all += A; OOS_t1 += T1
        folds.append(dict(cut=D, end=E, fit_starts=sorted({p['start'] for p in fitP}), score_starts=sorted({s['start'] for s in S + A + T1}),
                          excluded=dict(collections.Counter(X.values())), wallets_fit=len({p['w'] for p in fitP}),
                          qualified=sum(1 for g in Gw.values() if g['qual']), good=len(good), good_t1=len(good_t1),
                          oos_signals=len(S), oos_graded=sum(1 for s in S if s['g'])))
        grades_out[D] = {f'{w}|{sp}': {k: (round(v, 4) if isinstance(v, float) else v) for k, v in g.items()} for (w, sp), g in Gw.items() if g['qual']}
    check_no_leak(folds)
    # same game-markets: the graded signal vs the all-account dollar margin
    Ak = {(s['event'], s['mk']): s for s in OOS_all}
    pair = [(s, Ak[(s['event'], s['mk'])]) for s in OOS if s['g'] and (s['event'], s['mk']) in Ak and Ak[(s['event'], s['mk'])]['g']]
    d = np.array([a['g']['lift_vig'] - b['g']['lift_vig'] for a, b in pair])
    same_side = sum(1 for a, b in pair if a['side'] == b['side'])
    paired = dict(n=len(pair), same_side=same_side, graded_lift_vig=round(100 * float(np.mean([a['g']['lift_vig'] for a, b in pair])), 2) if pair else None,
                  all_lift_vig=round(100 * float(np.mean([b['g']['lift_vig'] for a, b in pair])), 2) if pair else None,
                  diff=round(100 * float(d.mean()), 2) if len(d) else None, diff_t=round(float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))), 2) if len(d) > 1 and d.std() else None)
    # board rows tagged "sharp accts with" on the same OOS games (positions as in joint_signals.py)
    from sharp.research.joint_signals import positions as board_positions
    BP = board_positions(json.load(open(bl))['rows'])
    oos_ev = {s['event'] for s in OOS if s['g']}
    tag = [b for b in BP if 'sharp accts with' in b['f'] and b['event'] in oos_ev]
    tag_all = [b for b in BP if 'sharp accts with' in b['f'] and b['start'] and b['start'][:10] >= CUTS[0]]
    bsum = lambda L: dict(n=len(L), lift_nv=round(100 * float(np.mean([b['won'] - b['nv'] for b in L])), 2) if L else None, roi=round(100 * float(np.mean([b['roi'] for b in L])), 1) if L else None)
    res = dict(cutoffs=CUTS, last_game=last, fills=len(F), positions=len(P), graded_positions=sum(1 for p in P if p['g']), folds=[{k: v for k, v in f.items() if k not in ('fit_starts', 'score_starts')} | dict(fit_max_start=f['fit_starts'][-1] if f['fit_starts'] else None, score_min_start=f['score_starts'][0] if f['score_starts'] else None) for f in folds],
               leak_check='passed', oos_graded=summarize(OOS), oos_graded_nv=summarize(OOS, 'lift'), oos_all=summarize(OOS_all), oos_good_t1=summarize(OOS_t1),
               oos_two_plus=summarize([s for s in OOS if s['n_for'] >= 2]), oos_margin_count2=summarize([s for s in OOS if s['n_for'] - s['n_against'] >= 2]),
               oos_by_sport={sp: summarize([s for s in OOS if s['sport'] == sp]) for sp in sorted({s['sport'] for s in OOS})},
               oos_by_fold={D: summarize([s for s in OOS if s['fold'] == D]) for D in CUTS}, paired_vs_all=paired,
               board_sharp_accts_with_same_games=bsum(tag), board_sharp_accts_with_since_cut1=bsum(tag_all), grades=grades_out,
               insample_all_wallets=summarize([dict(p, event=p['event']) for p in P if p['g'] and ts(p['start']) < ts(CUTS[0] + 'T00:00Z')]))
    json.dump(res, open(outp, 'w'), indent=1)
    json.dump(dict(folds=folds), open(outp.replace('.json', '_folds.json'), 'w'))
    print(json.dumps({k: v for k, v in res.items() if k != 'grades'}, indent=1))


if __name__ == '__main__':
    main()
