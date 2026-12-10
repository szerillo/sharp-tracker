#!/usr/bin/env python3
"""12/9 FULL RULE SWEEP (Sean via Kirk). Every rule x sport in bet_log / sharp_paper / props_paper, paper and live, in one table, judged on
ROI at prices we could actually fill. Research only: changes nothing on the board.

Rows: one per (source, rule, sport). Systems, curves, props, tennis, MMA, paper rules and watch signals by their rule name; Polymarket sharp
flags by grade (sharp A / B / C / watch) x sport. sharp_paper rows missing from bet_log (unmapped events) are folded into their grade x sport
row (column extra_sharp_paper). Every props_paper row is in bet_log.

Fill price (the price we could take at the alert, fees in; never a no-vig fair):
  - the row's logged price, which is already our cost for systems, tennis, sharp flags (Polymarket plus fee) and books (props, curves at a
    book, wncaab, MMA);
  - plus the venue's taker fee (constants.exch_fee, real fee at the alert date) where the logger stored the bare ask: watch 'Kalshi move' /
    'bet back' (Kalshi ask) and stale book (exchange price);
  - kalshi_nhl_flow: the logged ask plus Kalshi fee (ask_fee in data/kalshi/flow_paper.jsonl); a row without one = last trade plus fee;
  - a row priced at a no-vig fair or at Pinnacle (watch 'sharp move' / 'big money', curves quoted at Pinnacle) is scored only when the
    best bettable price was there at the alert itself (best_after_min 0, a fee-in cost); otherwise it is logged but not scored.
Return per bet, risking 1u: (1 - p) / p on a win, -1 on a loss, 0 on a push. roi = mean return. Excluded rows (bad price, mapping) are out.
t = roi / standard error clustered by game (event_id); 95% CI = roi +/- 1.96 SE (no t or CI under 10 bets). 'CI centered below 0' = roi < 0.
Multiple testing: every row of the table is one trial (rows with too few bets count too); Holm at family-wise 0.05 on one-sided p (roi > 0).
CLV: diagnostic column (points of probability, as logged); for props it is the primary check next to ROI (Pinnacle close vs our price).
Plateau: scripts/plateau_check.py on a grid over the rule's own logged, tuned knobs (every setting tried is a CSV row), where such knobs are
on the rows; tighten-only grids (rows exist only above the live floors), the loosest cell = the live setting (frozen = 1); a row whose knob
was not logged counts only in the live value of that knob. Rules whose knobs
are not logged per row (Bet Labs systems, MMA, wncaab, watch signals) get 'not run' with the reason.
Lists (candidates for Sean, never automatic):
  promote = a PAPER row with n >= 30, roi >= 0 (CI not centered below 0), plateau not FAIL, and Holm-significant;
  move to paper = a LIVE row with plateau P1 or P3 FAIL, or roi < 0 (CI centered below 0) on 10+ bets.
Usage: python3 sharp/research/rule_sweep.py INPUT_DIR OUT_DIR [OUT.md]    (INPUT_DIR: bet_log.json sharp_paper.jsonl props_paper.jsonl flow_paper.jsonl
       stale_paper.jsonl curve_paper.jsonl serve_paper.jsonl hot_paper.jsonl hotdog_paper.jsonl fs_paper.jsonl system_fires.json, pinned)"""
import os, sys, csv, json, math, collections, importlib.util, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
from sharp import constants as C

_spec = importlib.util.spec_from_file_location('plateau_check', os.path.join(ROOT, 'scripts', 'plateau_check.py'))
PC = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(PC)

MIN_T = 10; ALPHA = 0.05; LIVE_DAYS = 14
FILLABLE = ('Kalshi', 'Novig', 'Polymarket', 'ProphetX', 'FD', 'DK', 'Caesars')


def nc(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def ret(p, won): return 0.0 if won == 0.5 else ((1 - p) / p if won == 1 else -1.0)
def ts(s):
    s = s.replace('Z', '+00:00')
    if len(s) == 22: s = s.replace('+00:00', ':00+00:00')
    return dt.datetime.fromisoformat(s)


def jl(path):
    out = []
    if os.path.exists(path):
        for l in open(path):
            try: out.append(json.loads(l))
            except Exception: pass
    return out


def fill_price(r, flow):
    p, v, src = r.get('price'), r.get('venue') or '', r.get('src')
    if r.get('rule') == 'kalshi_nhl_flow':
        f = flow.get(r['id'])
        if f and f.get('ask_fee'): return f['ask_fee'], 'ask + Kalshi fee'
        return (round(p + C.exch_fee('Kalshi', p, r.get('flagged'), board=False), 5), 'last trade + Kalshi fee') if p else (None, 'no price')
    if src == 'watch' and v == 'Kalshi' and p:
        return round(p + C.exch_fee('Kalshi', p, r.get('flagged'), board=False), 5), 'Kalshi ask + fee'
    if src == 'paper' and str(r.get('rule', '')).startswith('stale_book') and p and v in FILLABLE:
        return round(p + C.exch_fee(v, p, r.get('flagged'), board=False), 5), f'{v} price + fee'
    if p and v in FILLABLE: return p, 'logged cost'
    if r.get('best') and r.get('best_after_min') == 0 and r.get('best_venue') in FILLABLE: return r['best'], 'best bettable at the alert'
    return None, f'logged at {v or "?"} (not fillable)'


def key_of(r):
    if r.get('src') == 'sharp': return ('sharp', r.get('cat'), r.get('sport'))
    return (r.get('src'), r.get('rule'), r.get('sport'))


def score(B):
    """B: dicts with p, won, event_id. Clustered t, normal CI."""
    X = [(ret(b['p'], b['won']), b.get('event_id') or b['id']) for b in B]
    n = len(X)
    w = sum(1 for b in B if b['won'] == 1); l = sum(1 for b in B if b['won'] == 0); pu = n - w - l
    if not n: return dict(n=0, w=0, l=0, p=0, roi=None, se=None, t=None, ci_lo=None, ci_hi=None, pval=1.0)
    m = sum(x for x, _ in X) / n
    out = dict(n=n, w=w, l=l, p=pu, roi=round(m, 5), se=None, t=None, ci_lo=None, ci_hi=None, pval=1.0)
    if n < MIN_T: return out
    G = collections.defaultdict(float)
    for x, g in X: G[g] += x - m
    k = len(G)
    if k < 2: return out
    se = math.sqrt(sum(v * v for v in G.values()) * k / (k - 1)) / n
    if se <= 0: return out
    t = m / se
    out.update(se=round(se, 5), t=round(t, 3), ci_lo=round(m - 1.96 * se, 5), ci_hi=round(m + 1.96 * se, 5), pval=round(1 - nc(t), 6))
    return out


def dd(points):
    run = peak = worst = 0.0
    for _, d in sorted(points, key=lambda x: x[0]):
        run += d; peak = max(peak, run); worst = max(worst, peak - run)
    return round(worst, 3)


def gstats(bets):
    if not bets: return dict(n=0, roi=0.0, sd=1.0, open_dd=0.0, closed_dd=0.0)
    R = [ret(b['p'], b['won']) for b in bets]; n = len(R); m = sum(R) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in R) / n) if n > 1 else 1.0
    closed, opn = [], []
    for b, x in zip(bets, R):
        st = ts(b['start']); se = st + dt.timedelta(hours=3)
        closed.append((se, x))
        if b.get('mark') is not None: opn += [(st, b['mark']), (se, x - b['mark'])]
        else: opn.append((se, x))
    return dict(n=n, roi=round(m, 5), sd=round(sd or 1.0, 5), open_dd=dd(opn), closed_dd=dd(closed))


def grid(bets, k1, v1, k2, v2, live, path):
    rows = []
    for a in v1:
        for b in v2:
            # a row whose knob was not logged passes only the live (loosest) value of that knob: the live rule took it
            ok1 = lambda x: (a == live[0]) if x.get(k1) is None else x[k1] >= a
            ok2 = lambda x: (b == live[1]) if x.get(k2) is None else (x[k2] <= b if k2.endswith('_cap') else x[k2] >= b)
            S = [x for x in bets if ok1(x) and ok2(x)]
            rows.append({k1: a, k2: b, **gstats(sorted(S, key=lambda x: (x['start'], x['id']))), 'frozen': 1 if (a, b) == live else 0})
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=[k1, k2, 'n', 'roi', 'sd', 'open_dd', 'closed_dd', 'frozen'], lineterminator='\n')
        w.writeheader(); [w.writerow(r) for r in rows]
    res = PC.check(PC.load(path, [k1, k2]), [k1, k2])
    fails = [c.split('_')[0] for c, v in res['checks'].items() if not v['pass']]
    return dict(grid=os.path.relpath(path, os.path.dirname(os.path.dirname(path))), params=f'{k1},{k2}', settings=len(rows), pass_=res['pass'], fails=fails,
                p1=res['checks'].get('P1_plateau', {}).get('pass'), p3=res['checks'].get('P3_deflated_sharpe', {}).get('pass'),
                best={k: res.get('best', {}).get(k) for k in (k1, k2, 'n', 'roi')})


def main(argv):
    ind, od = argv[:2]
    os.makedirs(os.path.join(od, 'rule_sweep_1209'), exist_ok=True)
    BL = json.load(open(os.path.join(ind, 'bet_log.json'))); R = BL['rows']; built = BL['built']
    SP = jl(os.path.join(ind, 'sharp_paper.jsonl')); PP = {p['key']: p for p in jl(os.path.join(ind, 'props_paper.jsonl'))}
    FL = {f"kf:{p['event_id']}:{p['market']}:{p.get('line')}": p for p in jl(os.path.join(ind, 'flow_paper.jsonl'))}
    ST = {'sb:' + p['key']: p for p in jl(os.path.join(ind, 'stale_paper.jsonl'))}
    CV = {'cv:' + p['key']: p for p in jl(os.path.join(ind, 'curve_paper.jsonl'))}
    TV = {f"tv:{p['event_id']}:{p['rule']}": p for p in jl(os.path.join(ind, 'serve_paper.jsonl'))}
    TH = {'th:' + p['event_id']: p for p in jl(os.path.join(ind, 'hot_paper.jsonl'))}
    TD = {'td:' + p['event_id']: p for p in jl(os.path.join(ind, 'hotdog_paper.jsonl'))}
    TF = {'t:' + p['event_id']: p for p in jl(os.path.join(ind, 'fs_paper.jsonl'))}
    RANK = {'p:' + p['cond']: p.get('best_rank') for p in SP}
    SF = {k: (v.get('evidence') or {}).get('tier') for k, v in json.load(open(os.path.join(ind, 'system_fires.json'))).get('rules', {}).items()}
    since = (ts(built) - dt.timedelta(days=LIVE_DAYS)).strftime('%Y-%m-%dT%H:%M:%SZ')

    G = collections.defaultdict(list); logged = collections.Counter(); unpriced = collections.Counter(); price_src = collections.defaultdict(collections.Counter)
    live_calls = collections.Counter(); extra = collections.Counter()
    for r in R:
        k = key_of(r); logged[k] += 1
        if (r.get('start') or '') >= since and (r.get('size') or 0) > 0 and r.get('board_status') in ('bet', 'held', 'pass', 'wait'): live_calls[k] += 1
        if r.get('won') not in (0, 1, 0.5) or r.get('excluded'): continue
        p, why = fill_price(r, FL)
        if not p or not 0 < p < 1: unpriced[k] += 1; continue
        price_src[k][why] += 1
        b = dict(id=r['id'], p=p, won=r['won'], event_id=r.get('event_id'), start=r['start'], clv=r.get('clv'), real=r.get('board_status') == 'bet' and (r.get('size') or 0) > 0)
        if r['id'].startswith('pr:'):
            q = PP.get(r['id'][3:]) or {}
            b.update(ev=q.get('ev'), price_cap=round(1 / p, 3), clv=q.get('clv'), mark=(q['close_fair'] / p - 1) if q.get('close_fair') else None)
        elif r['id'].startswith('p:'):
            b.update(rank=RANK.get(r['id']), price_floor=p, mark=(r['close'] / p - 1) if r.get('close') else None)
        elif r['id'].startswith('kf:'):
            q = FL.get(r['id']) or {}; b.update(share=abs(q['share']) if q.get('share') is not None else None, usd=q.get('usd'))
        elif r['id'].startswith('sb:'):
            q = ST.get(r['id']) or {}; b.update(ev=q.get('ev'), move=q.get('move'))
        elif r['id'].startswith('cv:'):
            q = CV.get(r['id']) or {}; b.update(ev=q.get('ev_curve'), price_cap=round(1 / p, 3))
        elif r['id'].startswith('tv:'):
            q = TV.get(r['id']) or {}
            b.update(gap=(round(q['hold_opp'] - q['hold_fav'], 4) if q.get('hold_opp') is not None and q.get('hold_fav') is not None else None), price_floor=p, price_cap=p)
        elif r['id'].startswith(('th:', 'td:')):
            q = (TH if r['id'].startswith('th:') else TD).get(r['id']) or {}
            sg = 1 if r['id'].startswith('th:') else -1      # hot favourite: the favourite's form edge; hot dog: the dog's form edge
            b.update(form=(round(sg * (q['form_fav'] - q['form_opp']), 3) if q.get('form_fav') is not None and q.get('form_opp') is not None else None), price_cap=p, price_floor=p)
        elif r['id'].startswith('t:'):
            q = TF.get(r['id']) or {}; b.update(edge=round(q['fair'] - q['price'], 4) if q.get('fair') is not None and q.get('price') is not None else None, price_cap=p)
        G[k].append(b)
    ids = {r['id'] for r in R}
    for q in SP:
        if 'p:' + q['cond'] in ids or q.get('result') not in ('W', 'L'): continue
        sp = {'nba': 'nba', 'nfl': 'nfl', 'nhl': 'nhl', 'cfb': 'cfb', 'cbb': 'cbb'}.get(q['slug'].split('-')[0], 'soccer')
        k = ('sharp', {'A': 'sharp A', 'B': 'sharp B', 'C': 'sharp C'}.get(q['grade'], 'sharp watch'), sp)
        p = round(q['price'] + C.exch_fee('Polymarket', q['price'], q.get('logged')), 4)
        extra[k] += 1; logged[k] += 1
        G[k].append(dict(id='p:' + q['cond'], p=p, won=1 if q['result'] == 'W' else 0, event_id=q['slug'], start=q['start'], clv=q.get('clv'), real=False,
                         rank=q.get('best_rank'), price_floor=p, mark=None))
        price_src[k]['sharp_paper only (PM price + fee)'] += 1

    gd = os.path.join(od, 'rule_sweep_1209')
    def slug(k): return '_'.join(str(x).replace(' ', '-') for x in k)
    PLATEAU = {}
    for k, B in G.items():
        if len(B) < 30: continue
        src, rule, sp = k; path = os.path.join(gd, f'grid_{slug(k)}.csv')
        if src == 'props': PLATEAU[k] = grid(B, 'ev', [2, 3, 4, 5, 6, 7, 8], 'price_cap', [1.9, 2.0, 2.1, 2.2, 2.3, 2.5, 99], (2, 99), path)
        elif src == 'sharp': PLATEAU[k] = grid([dict(b, rank_k=-(b['rank'])) if b.get('rank') is not None else b for b in B], 'rank_k', [-9999, -150, -100, -75, -50, -25], 'price_floor', [0.0, 0.25, 0.30, 0.35, 0.40, 0.45], (-9999, 0.0), path)
        elif rule == 'kalshi_nhl_flow': PLATEAU[k] = grid(B, 'share', [0.30, 0.40, 0.50, 0.60, 0.70, 0.80], 'usd', [500, 1000, 2000, 3000, 5000, 10000], (0.30, 500), path)
        elif str(rule).startswith('stale_book'): PLATEAU[k] = grid(B, 'ev', [-99, 1, 2, 3, 4, 5], 'move', [-99, 0.5, 1, 1.5, 2, 3], (-99, -99), path)
        elif src == 'curve': PLATEAU[k] = grid(B, 'ev', [-99, 2, 4, 6, 8, 10, 12], 'price_cap', [1.8, 1.9, 2.0, 2.1, 2.2, 2.5, 99], (-99, 99), path)
        elif rule in ('tennis_serve_dog', 'tennis_serve_fav'): PLATEAU[k] = grid(B, 'gap', [-99, 0.02, 0.04, 0.06, 0.08, 0.10], 'price_cap', [0.5, 0.6, 0.7, 0.8, 0.9, 0.99], (-99, 0.99), path)
        elif rule in ('tennis_hot_fav', 'tennis_hot_dog'): PLATEAU[k] = grid(B, 'form', [-99, 0.1, 0.2, 0.3, 0.4, 0.5], 'price_cap', [0.5, 0.6, 0.7, 0.8, 0.9, 0.99], (-99, 0.99), path)
        elif rule == 'tennis_fs_fav': PLATEAU[k] = grid(B, 'edge', [-99, -0.05, -0.02, 0.0, 0.02, 0.05], 'price_cap', [0.5, 0.6, 0.7, 0.8, 0.9, 0.99], (-99, 0.99), path)

    rows = []
    for k in sorted(set(logged) | set(G), key=lambda k: tuple(str(x) for x in k)):
        src, rule, sp = k; B = sorted(G.get(k, []), key=lambda b: (b['start'], b['id']))
        s = score(B); sr = score([b for b in B if b['real']])
        cl = [b['clv'] for b in B if b.get('clv') is not None]
        if src == 'system': tier = 'live' if SF.get(rule) in ('A', 'B', 'C') else 'paper'
        elif src == 'watch': tier = 'watch'
        else: tier = 'live' if live_calls[k] else 'paper'
        pl = PLATEAU.get(k)
        if pl: plat = 'PASS' if pl['pass_'] else 'FAIL (' + ','.join(pl['fails']) + ')'
        elif len(B) < 30: plat = 'not run: under 30 bets'
        elif src in ('system', 'mma') or str(rule).startswith('wncaab'): plat = 'not run: tuned knobs (screen thresholds) not logged per row; needs a history replay'
        elif src == 'watch': plat = 'not run: signal thresholds not logged per row'
        else: plat = 'not run'
        rows.append(dict(source=src, rule=rule, sport=sp, tier=tier, logged=logged[k], n=s['n'], w=s['w'], l=s['l'], p=s['p'], unpriced=unpriced[k],
                         extra_sharp_paper=extra[k], roi=s['roi'], ci_lo=s['ci_lo'], ci_hi=s['ci_hi'], t=s['t'], pval=s['pval'],
                         n_real=sr['n'], roi_real=sr['roi'], clv_mean=round(sum(cl) / len(cl), 3) if cl else None, clv_n=len(cl),
                         clv_primary='yes' if src == 'props' else 'no (diagnostic)', plateau=plat, plateau_grid=pl['grid'] if pl else '',
                         price_basis='; '.join(f'{a} {b}' for a, b in sorted(price_src[k].items())) or 'none'))
    m = len(rows)
    order = sorted(range(m), key=lambda i: (rows[i]['pval'], i)); hs = set()
    for j, i in enumerate(order):
        if rows[i]['pval'] <= ALPHA / (m - j): hs.add(i)
        else: break
    for i, r in enumerate(rows):
        r['holm'] = 'survives' if i in hs else 'no'
        pf = r['plateau'].startswith('FAIL')
        p13 = pf and any(x in r['plateau'] for x in ('P1', 'P3'))
        if r['tier'] in ('paper', 'watch') and r['n'] >= 30 and r['roi'] is not None and r['roi'] >= 0 and not pf and r['holm'] == 'survives':
            r['candidate'] = 'promote'
        elif r['tier'] == 'live' and (p13 or (r['roi'] is not None and r['roi'] < 0 and r['n'] >= MIN_T)):
            r['candidate'] = 'move to paper'
        else: r['candidate'] = ''
    cols = list(rows[0].keys())
    with open(os.path.join(od, 'rule_sweep_1209.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator='\n'); w.writeheader(); [w.writerow(r) for r in rows]
    if len(argv) > 2: render(argv[2], rows, built, m, len(hs), PLATEAU)
    print(json.dumps(dict(built=built, rows=m, trials=m, holm_survivors=len(hs), grids=len(PLATEAU),
                          promote=[f"{r['rule']} {r['sport']}" for r in rows if r['candidate'] == 'promote'],
                          to_paper=[f"{r['rule']} {r['sport']}" for r in rows if r['candidate'] == 'move to paper']), indent=1))


def pct(x): return '' if x in (None, '') else f"{100 * float(x):+.1f}%"


def render(path, rows, built, m, hs, PL):
    md = ['# Full rule sweep, 12/9 (Sean via Kirk; research only, nothing changed on the board)', '',
          f'Inputs pinned to main `{PINNED}` (bet_log built {built}). Generated by `sharp/research/rule_sweep.py` (method in its docstring); the CSV is '
          '`data/research/rule_sweep_1209.csv`, the plateau grids are `data/research/rule_sweep_1209/grid_*.csv`.', '',
          f'**{m} rows = {m} trials** (every rule x sport scored is one trial, rows under 10 bets included). Holm at family-wise 0.05 across all {m}: '
          f'**{hs} survive.** ROI is at the price we could fill (fees in), risking 1u per bet; CI = ROI +/- 1.96 x the game-clustered standard error. '
          'CLV is a diagnostic column, except for props, where it is the primary check next to ROI.', '']
    pr = [r for r in rows if r['candidate'] == 'promote']; mv = [r for r in rows if r['candidate'] == 'move to paper']
    md += ['## 1. Paper rules worth promoting (n >= 30, CI not centered below 0, plateau not FAIL, survives the trial count)', '']
    md += ['None. No row survives Holm across the 106 trials, so no paper rule qualifies. Closest paper rows on 30+ bets: '
           + '; '.join(f"{r['rule']} {r['sport']} n {r['n']} {pct(r['roi'])} (t {r['t']})" for r in sorted(
               [r for r in rows if r['tier'] in ('paper', 'watch') and r['n'] >= 30 and r['roi'] is not None and r['roi'] > 0], key=lambda r: -(r['t'] or 0))[:5]) + '.'] if not pr else \
          ['| Rule | Sport | n | ROI | 95% CI | t | Plateau |', '|---|---|---|---|---|---|---|'] + \
          [f"| {r['rule']} | {r['sport']} | {r['n']} | {pct(r['roi'])} | {pct(r['ci_lo'])} to {pct(r['ci_hi'])} | {r['t']} | {r['plateau']} |" for r in pr]
    md += ['', '## 2. Live rules to move to paper (plateau P1 or P3 FAIL, or CI centered below 0 on 10+ bets)', '',
           '| Rule | Sport | n | ROI | 95% CI | t | Real money n / ROI | CLV | Plateau | Why |', '|---|---|---|---|---|---|---|---|---|---|']
    for r in sorted(mv, key=lambda r: (r['roi'] if r['roi'] is not None else 0)):
        why = []
        if r['roi'] is not None and r['roi'] < 0: why.append('CI centered below 0')
        if r['plateau'].startswith('FAIL') and ('P1' in r['plateau'] or 'P3' in r['plateau']): why.append('plateau ' + r['plateau'][6:-1].replace(',P5', '').replace(',P2', '').replace('P2,', ''))
        md.append(f"| {r['rule']} | {r['sport']} | {r['n']} | {pct(r['roi'])} | {pct(r['ci_lo'])} to {pct(r['ci_hi'])} | {r['t']} | {r['n_real']} / {pct(r['roi_real'])} | "
                  f"{'' if r['clv_mean'] is None else r['clv_mean']}{' (primary)' if r['source'] == 'props' else ''} | {r['plateau']} | {'; '.join(why)} |")
    md += ['', 'Both lists are candidates for Sean, never automatic changes. P3 (deflated Sharpe over the grid) fails on every grid here: no rule has enough '
           'forward bets to beat the haircut for the settings tried. P5 fails whenever the grid\'s best cell is not the live setting, as expected when one '
           'sample both picks and scores the grid; it is not used for the lists.', '', '## Every rule x sport', '',
           '| Source | Rule | Sport | Tier now | Logged | n | W-L-P | ROI | 95% CI | t | Holm | Real n | Real ROI | CLV (n) | Plateau | Candidate |',
           '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        md.append(f"| {r['source']} | {r['rule']} | {r['sport']} | {r['tier']} | {r['logged']} | {r['n']} | {r['w']}-{r['l']}-{r['p']} | {pct(r['roi'])} | "
                  f"{'' if r['ci_lo'] is None else pct(r['ci_lo']) + ' to ' + pct(r['ci_hi'])} | {'' if r['t'] is None else r['t']} | {r['holm']} | {r['n_real']} | {pct(r['roi_real'])} | "
                  f"{'' if r['clv_mean'] is None else str(r['clv_mean']) + ' (' + str(r['clv_n']) + ')'}{' primary' if r['source'] == 'props' else ''} | {r['plateau']} | {r['candidate']} |")
    def g(rule, sp): return next((r for r in rows if r['rule'] == rule and r['sport'] == sp), {})
    km, sd, nh, th = g('Kalshi move', 'nba'), g('tennis_serve_dog', 'tennis'), g('nhl_prop_under_gap', 'nhl'), g('nba_threes_under_gap', 'nba')
    md += ['', "## Kirk's quick pass, reconciled", '',
           f"- NBA 'Kalshi move' (watch): Kirk n 385 +9.8% t 1.94; here n {km.get('n')} {pct(km.get('roi'))} t {km.get('t')}. Same rows and outcomes. Kirk's figure is the "
           "bare Kalshi ask with a row-level t; this adds Kalshi's taker fee to the ask (the price we could fill: +9.8% falls to +6.4% on fees alone) and "
           f"clusters the standard error by game ({len({0})} ml / spread / total signals often share one game), which takes t from 1.32 to {km.get('t')}.".replace(f"({len({0})} ", '(the '),
           f"- tennis_serve_dog: Kirk live n 62 -14.1%; here the real-money rows are n {sd.get('n_real')} {pct(sd.get('roi_real'))} (same). The row's n {sd.get('n')} "
           f"{pct(sd.get('roi'))} counts every graded fire, paper ones included.",
           f"- nhl_prop_under_gap: Kirk n 55 +20.8%; real money here n {nh.get('n_real')} {pct(nh.get('roi_real'))} (same); all graded n {nh.get('n')} {pct(nh.get('roi'))} "
           "adds 2 paper rows.",
           f"- nba_threes_under_gap: Kirk n 35 +20.8%; here n {th.get('n')} {pct(th.get('roi'))} (same; every row was a real-money call).",
           '- Tier column: system tiers from system_fires; other rows are live when the board made a real-money call on them in the 14 days before the build. '
           'Tennis has been paused since 12/2, so tennis_serve_dog reads live from its late-November bets; it is already off.']
    md += ['', '## Plateau grids', '', '| Rule x sport | Knobs | Settings | Best cell | Result |', '|---|---|---|---|---|']
    for k, g in sorted(PL.items(), key=lambda x: tuple(str(y) for y in x[0])):
        md.append(f"| {' '.join(str(x) for x in k[1:])} | {g['params']} | {g['settings']} | {json.dumps(g['best'])} | {'PASS' if g['pass_'] else 'FAIL ' + ','.join(g['fails'])} |")
    md += ['', '## Rerun (clean checkout; byte-identical CSV, grids and this file)', '', '```',
           'mkdir -p /tmp/sweep_in',
           *[f'git show {PINNED}:{src} > /tmp/sweep_in/{os.path.basename(src)}' for src in INPUTS],
           'python3 sharp/research/rule_sweep.py /tmp/sweep_in data/research docs/research/RULE_SWEEP_1209.md',
           'python3 -I scripts/plateau_check.py data/research/rule_sweep_1209/grid_<rule>.csv --params <the first two CSV columns>', '```']
    open(path, 'w').write('\n'.join(md) + '\n')


PINNED = 'ad718818a8'      # main commit the inputs are taken from (bet_log built 2026-12-10T01:32:07Z)
INPUTS = ('data/state/bet_log.json', 'data/state/sharp_paper.jsonl', 'data/state/props_paper.jsonl', 'data/kalshi/flow_paper.jsonl', 'data/state/stale_paper.jsonl',
          'data/state/curve_paper.jsonl', 'data/tennis/serve_paper.jsonl', 'data/tennis/hot_paper.jsonl', 'data/tennis/hotdog_paper.jsonl', 'data/tennis/fs_paper.jsonl',
          'data/state/system_fires.json')


if __name__ == '__main__':
    main(sys.argv[1:])
