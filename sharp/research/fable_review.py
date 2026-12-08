#!/usr/bin/env python3
"""Review round (Sean via Kirk, 12/8): every number re-derived from the raw files. Research only; nothing here changes the board.

Inputs (all pinned to one commit so a clean clone reproduces the output byte for byte):
  BET_LOG.json  CLOSES.jsonl.gz  PROPS_PAPER.jsonl  PROPS_CYCLE.jsonl  BUILDS.txt (bet_log commit times, one ISO per line)
Usage: python3 sharp/research/fable_review.py BET_LOG CLOSES PROPS_PAPER PROPS_CYCLE BUILDS OUT.json OUT.md [--all-closes]
12/8 (fable-apply-1208): bet_log closes are Pinnacle only by default (sharp/research/closes.py); the committed 12/8 report used every
close, so it is reproduced with --all-closes. Section C's closes-file checks read the closes file directly either way.

Every inferential test is appended to TESTS, so the trial count is the script's own count, not a claim.
Sections
  A  lanes: ROI, CLV, lift over the close (won - Pinnacle no-vig close); which of CLV / ROI carries the money; bets needed for t 3.6
  B  demotion triggers replayed forward on every rule in the log (trigger fitted on a rule's past, scored only on its later bets)
  C  test set-up: Pinnacle close calibration, power vs proportional de-vig, bet_log close vs closes file, joint model under a
     cluster bootstrap and under by-day clustering
  D  props lane against the Pinnacle prop close at the same line
  E  past decisions: Kalshi-against hold, opposing-rule cancel, tier letters
  F  latency and Odds API cost from the props loop log and bet_log build times"""
import collections, datetime as dt, gzip, json, math, os, random, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp.research import joint_signals as JS
from sharp.research import tier_recheck as TR

PRIOR_TRIALS = 257          # counted through docs/research/TIER_RECHECK_2026-12-08.md
TESTS = []                  # (name, t)
SEED = 1208


def ct(vals, groups, name=None, min_n=10):
    """Mean and t with standard errors clustered by group. Registers the test when named."""
    n = len(vals)
    if n < min_n: return (round(sum(vals) / n, 4) if n else None), None
    m = sum(vals) / n; G = collections.defaultdict(float)
    for v, g in zip(vals, groups): G[g] += v - m
    k = len(G)
    if k < 2: return round(m, 4), None
    se = math.sqrt(sum(x * x for x in G.values()) * k / (k - 1)) / n
    t = m / se if se > 0 else None
    if name and t is not None: TESTS.append((name, round(t, 2)))
    return round(m, 4), (round(t, 2) if t is not None else None)


def p1(t): return 0.5 * math.erfc(abs(t) / math.sqrt(2))


def graded(r): return r.get('won') in (0, 1) and isinstance(r.get('price'), (int, float)) and 0.02 < r['price'] < 0.98


def roi1(r): return (1 - r['price']) / r['price'] if r['won'] == 1 else -1.0


def spearman(x, y):
    rx = np.argsort(np.argsort(x)).astype(float); ry = np.argsort(np.argsort(y)).astype(float)
    return float(np.corrcoef(rx, ry)[0, 1])


# ---------------------------------------------------------------- A
def section_a(R, labs):
    out = {}
    B = [r for r in R if r.get('board_status') == 'bet' and graded(r)]
    lanes = collections.defaultdict(list)
    for r in B: lanes[TR.lane(r, labs)].append(r)
    lanes['ALL real-money rows'] = B
    for k, L in sorted(lanes.items()):
        C = [r for r in L if isinstance(r.get('clv_nv'), (int, float)) and isinstance(r.get('nv_close'), (int, float))]
        ev = [r.get('event_id') for r in C]
        roi, roi_t = ct([roi1(r) for r in L], [r.get('event_id') for r in L], f'A roi {k}')
        clv, clv_t = ct([r['clv_nv'] for r in C], ev, f'A clv {k}')
        lift, lift_t = ct([100 * (r['won'] - r['nv_close']) for r in C], ev, f'A lift {k}')
        edge = ct([100 * (r['won'] - r['price']) for r in C], ev)[0]
        sd_roi = float(np.std([roi1(r) for r in L], ddof=1)) if len(L) > 1 else None
        sd_clv = float(np.std([r['clv_nv'] for r in C], ddof=1)) if len(C) > 1 else None
        out[k] = dict(n=len(L), roi_flat=round(100 * roi, 1) if roi is not None else None, roi_t=roi_t, n_close=len(C), clv=clv, clv_t=clv_t, lift_over_close=lift, lift_t=lift_t,
                      edge_at_price_pts=edge, sd_roi=round(sd_roi, 3) if sd_roi else None, sd_clv=round(sd_clv, 2) if sd_clv else None,
                      bets_for_t36_at_5pct_roi=int((3.6 * sd_roi / 0.05) ** 2) if sd_roi else None,
                      bets_for_t36_at_1pt_clv=int((3.6 * sd_clv / 1.0) ** 2) if sd_clv else None)
    # every graded board position with a close (bets, held, paper): is there anything beyond the close?
    P = JS.positions(R)
    m, t = ct([100 * (p['won'] - p['nv']) for p in P], [p['event'] for p in P], 'A lift all board positions')
    out['ALL board positions (bets + held + paper)'] = dict(n=len(P), lift_over_close=m, lift_t=t)
    return out


# ---------------------------------------------------------------- B
def rule_key(r): return f"{r.get('src')}:{r.get('rule')}" if r.get('src') != 'sharp' else f"sharp:{r.get('cat')}:{r.get('sport')}"


def tsimple(v):
    n = len(v)
    if n < 2: return None
    m = sum(v) / n; s = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    return m / (s / math.sqrt(n)) if s > 0 else None


def section_b(R):
    """Each rule's rows in start order. A trigger is checked after every bet using only bets so far; the score is what the rule did AFTER
    the trigger fired. Rows of every status (bet, held, paper), flat 1u at the logged price, so the paper history counts too."""
    G = collections.defaultdict(list)
    for r in R:
        if graded(r) and r.get('board_status') != 'dropped' and r.get('src') != 'watch' and r.get('start'): G[rule_key(r)].append(r)
    TRIG = {'CLV t <= -3 (30+ with a close)': lambda roi, clv: len(clv) >= 30 and (tsimple(clv) or 0) <= -3,
            'CLV t <= -2 (30+ with a close)': lambda roi, clv: len(clv) >= 30 and (tsimple(clv) or 0) <= -2,
            'ROI t <= -2 (30+)': lambda roi, clv: len(roi) >= 30 and (tsimple(roi) or 0) <= -2,
            'ROI <= 0 at 100+': lambda roi, clv: len(roi) >= 100 and sum(roi) <= 0,
            'PROPOSED: CLV t <= -3 (50+ with a close) and ROI t < +2; or ROI t <= -2 (50+); or ROI <= 0 at 100+':
                lambda roi, clv: (len(clv) >= 50 and (tsimple(clv) or 0) <= -3 and (tsimple(roi) or 0) < 2) or (len(roi) >= 50 and (tsimple(roi) or 0) <= -2) or (len(roi) >= 100 and sum(roi) <= 0)}
    out = {}
    for name, f in TRIG.items():
        post, never, fired = [], [], []
        for k, L in G.items():
            L = sorted(L, key=lambda r: r['start']); roi, clv = [], []; at = None
            for i, r in enumerate(L):
                roi.append(roi1(r))
                if isinstance(r.get('clv_nv'), (int, float)): clv.append(r['clv_nv'])
                if f(roi, clv): at = i; break
            if at is None:
                if len(L) >= 60: never += L[len(L) // 2:]              # control: the later half of rules that never tripped
            else:
                fired.append(dict(rule=k, at_n=at + 1, at_start=L[at]['start'][:10], after_n=len(L) - at - 1, after_roi=round(100 * sum(roi1(r) for r in L[at + 1:]) / max(1, len(L) - at - 1), 1)))
                post += L[at + 1:]
        m, t = ct([roi1(r) for r in post], [r.get('event_id') for r in post], f'B post-trigger roi: {name[:30]}')
        Cp = [r for r in post if isinstance(r.get('nv_close'), (int, float))]
        lm, lt = ct([100 * (r['won'] - r['nv_close']) for r in Cp], [r.get('event_id') for r in Cp], f'B post-trigger lift: {name[:30]}')
        cm, _ = ct([roi1(r) for r in never], [r.get('event_id') for r in never])
        out[name] = dict(rules_fired=len(fired), after_n=len(post), after_roi=round(100 * m, 1) if m is not None else None, after_roi_t=t, after_lift_over_close=lm, after_lift_t=lt,
                         control_n=len(never), control_roi=round(100 * cm, 1) if cm is not None else None, fired=sorted(fired, key=lambda x: -x['after_n']))
    # does a rule's early CLV or early ROI say more about its later ROI? (rules with 40+ graded rows that have a close)
    X = []
    for k, L in G.items():
        L = sorted([r for r in L if isinstance(r.get('clv_nv'), (int, float))], key=lambda r: r['start'])
        if len(L) < 40: continue
        h = len(L) // 2; a, b = L[:h], L[h:]
        X.append((k, sum(r['clv_nv'] for r in a) / h, sum(roi1(r) for r in a) / h, sum(roi1(r) for r in b) / len(b), sum(r['clv_nv'] for r in b) / len(b), len(L)))
    if len(X) >= 8:
        out['split_half'] = dict(rules=len(X), early_clv_vs_late_roi=round(spearman([x[1] for x in X], [x[3] for x in X]), 2), early_roi_vs_late_roi=round(spearman([x[2] for x in X], [x[3] for x in X]), 2),
                                 early_clv_vs_late_clv=round(spearman([x[1] for x in X], [x[4] for x in X]), 2))
        TESTS.extend([('B split-half clv->roi', None), ('B split-half roi->roi', None), ('B split-half clv->clv', None)])
    return out


# ---------------------------------------------------------------- C
def section_c(R, closes_path):
    out = {}
    pairs = collections.defaultdict(dict); prop_pin = {}
    for l in gzip.open(closes_path, 'rt'):
        r = json.loads(l)
        if r.get('void') or r.get('p_close') is None or r.get('outcome') is None: continue
        if r['market'] in ('prop_SOG', 'prop_3PM', 'prop_SAVES') and r.get('venue') in ('Pinnacle', 'Novig', 'Kalshi'):
            prop_pin.setdefault(r['venue'], {})[(str(r['event_id']), r['market'], (r.get('participant') or '').lower(), float(r['line']) if r.get('line') is not None else None, r['side'])] = (r['p_close'], r.get('close_implied'), r.get('close_age_min'))
            continue
        if r.get('venue') != 'Pinnacle' or r['market'] not in ('ml', 'spread', 'total') or r.get('push'): continue
        key = (str(r['event_id']), r['market'], abs(float(r['line'])) if r.get('line') is not None else None)
        pairs[key][r['side']] = r
    one, tails = [], []
    for key, S in pairs.items():
        a = S.get('home') or S.get('over'); b = S.get('away') or S.get('under')
        if not a or not b or a.get('close_implied') is None or b.get('close_implied') is None: continue
        s = a['close_implied'] + b['close_implied']
        if not 1.0 < s < 1.15 or abs(a['p_close'] + b['p_close'] - 1) > 0.02: continue
        one.append((key[0], key[1], a['p_close'], a['outcome'], a['close_implied'] / s))
        for x, o in ((a, b), (b, a)):
            if key[1] == 'ml' and x['p_close'] < 0.30: tails.append((key[0], x['p_close'], x['outcome'], x['close_implied'] / s))
    for mk in ('ml', 'spread', 'total'):
        L = [x for x in one if x[1] == mk]
        m, t = ct([100 * (x[3] - x[2]) for x in L], [x[0] for x in L], f'C calibration {mk}')
        X = np.array([[1.0, x[2]] for x in L]); y = np.array([float(x[3]) for x in L]); b = np.linalg.lstsq(X, y, rcond=None)[0]
        out[f'pinnacle_close_{mk}'] = dict(n=len(L), mean_outcome_minus_close_pts=m, t=t, slope=round(float(b[1]), 3))
    mp, tp = ct([100 * (x[2] - x[1]) for x in tails], [x[0] for x in tails], 'C longshots power')
    mq, tq = ct([100 * (x[2] - x[3]) for x in tails], [x[0] for x in tails], 'C longshots proportional')
    out['ml_longshots_under_30pct'] = dict(n=len(tails), power_devig_lift=mp, power_t=tp, proportional_devig_lift=mq, proportional_t=tq)
    # bet_log's close against the closes file, same event / market / side / line
    idx = {}
    for key, S in pairs.items():
        for side, r in S.items(): idx[(key[0], key[1], side, float(r['line']) if r.get('line') is not None else None)] = r['p_close']
    dd = collections.defaultdict(list)
    for r in R:
        if not isinstance(r.get('nv_close'), (int, float)) or r.get('market') not in ('ml', 'spread', 'total'): continue
        c = idx.get((str(r.get('event_id')), r['market'], r.get('side'), float(r['line']) if (r['market'] != 'ml' and r.get('line') is not None) else None))
        if c is not None: dd[str(r.get('nv_src'))].append(r['nv_close'] - c)
    out['bet_log_close_vs_closes_file'] = {k: dict(matched=len(d), within_half_pt=round(float(np.mean([abs(x) <= 0.005 for x in d])), 3), within_2pts=round(float(np.mean([abs(x) <= 0.02 for x in d])), 3),
                                               median_abs_diff_pts=round(100 * float(np.median([abs(x) for x in d])), 2), mean_signed_diff_pts=round(100 * float(np.mean(d)), 2)) for k, d in sorted(dd.items())}
    out['nv_src'] = dict(collections.Counter(str(r.get('nv_src')) for r in R if r.get('nv_close') is not None).most_common(6))
    # joint model: event-cluster (as reported 12/5), day-cluster, and an event-cluster bootstrap
    P = JS.positions(R); sports = sorted({p['sport'] for p in P}); sp_d = sports[1:]
    X = np.array([[1.0] + [1.0 if t in p['f'] else 0.0 for t in JS.FEATS] + [p['nv']] + [1.0 if p['sport'] == s else 0.0 for s in sp_d] for p in P])
    y = np.array([p['won'] - p['nv'] for p in P]); ev = [p['event'] for p in P]; day = [(p.get('start') or '')[:10] for p in P]
    b, se_e = JS.ols_cluster(X, y, ev); _, se_d = JS.ols_cluster(X, y, day)
    rng = random.Random(SEED); by = collections.defaultdict(list)
    for i, e in enumerate(ev): by[e].append(i)
    keys = sorted(by); boots = []
    for _ in range(1000):
        ii = [i for e in (rng.choice(keys) for _ in keys) for i in by[e]]
        boots.append(np.linalg.lstsq(X[ii], y[ii], rcond=None)[0])
    boots = np.array(boots); J = {}
    for j, f in enumerate(JS.FEATS, start=1):
        lo, hi = np.percentile(boots[:, j], [2.5, 97.5])
        J[f] = dict(n=int(X[:, j].sum()), coef=round(100 * float(b[j]), 2), t_event=round(float(b[j] / se_e[j]), 2), t_day=round(float(b[j] / se_d[j]), 2), boot_ci95=[round(100 * float(lo), 2), round(100 * float(hi), 2)])
        TESTS.append((f'C joint {f}', J[f]['t_event']))
    out['joint'] = dict(positions=len(P), events=len(keys), days=len(set(day)), tags=J)
    pin_keys = {(str(r.get('event_id')), r.get('market'), r.get('side'), str(r.get('line')) if r.get('market') != 'ml' else '') for r in R if r.get('nv_src') == 'Pinnacle'}
    keep = [i for i, p in enumerate(P) if p['key'] in pin_keys]
    if len(keep) > 200:
        bp, sp = JS.ols_cluster(X[keep], y[keep], [ev[i] for i in keep]); JP = {}
        for j, f in enumerate(JS.FEATS, start=1):
            if sp[j] > 0 and not np.isnan(sp[j]): JP[f] = dict(n=int(X[keep][:, j].sum()), coef=round(100 * float(bp[j]), 2), t=round(float(bp[j] / sp[j]), 2)); TESTS.append((f'C joint Pinnacle-only {f}', JP[f]['t']))
        out['joint_pinnacle_close_only'] = dict(positions=len(keep), tags=JP)
    return out, prop_pin


# ---------------------------------------------------------------- D
PROP_MK = {'player_shots_on_goal': 'prop_SOG', 'player_threes': 'prop_3PM', 'player_total_saves': 'prop_SAVES', 'prop_shots_on_goal': 'prop_SOG', 'prop_threes': 'prop_3PM', 'prop_total_saves': 'prop_SAVES'}


def section_d(R, props_path, prop_pin):
    PP = {}
    for l in open(props_path):
        if l.strip(): p = json.loads(l); PP[p['key']] = p
    B = [r for r in R if r.get('src') == 'props' and r.get('board_status') == 'bet' and graded(r)]
    rows = []
    for r in B:
        p = PP.get(r['id'][3:]) or {}
        player = (p.get('player') or r['id'].split('|')[2] if '|' in r['id'] else '').lower()
        mk = PROP_MK.get(p.get('market') or r['id'].split('|')[1]) or PROP_MK.get(r.get('market'))
        k = (str(r.get('event_id')), mk, player, float(r['line']), r.get('side'))
        rows.append(dict(r=r, p=p, pin=(prop_pin.get('Pinnacle') or {}).get(k), novig=(prop_pin.get('Novig') or {}).get(k), kalshi=(prop_pin.get('Kalshi') or {}).get(k)))
    out = dict(n=len(B))
    m, t = ct([roi1(x['r']) for x in rows], [x['r'].get('event_id') for x in rows], 'D props roi')
    out.update(roi_flat=round(100 * m, 1), roi_t=t, record=f"{sum(x['r']['won'] for x in rows)}-{sum(1 - x['r']['won'] for x in rows)}", mean_price=round(float(np.mean([x['r']['price'] for x in rows])), 4))
    E = [x for x in rows if isinstance(x['p'].get('ev_strict'), (int, float))]
    out['ev_at_flag_pct'] = dict(n=len(E), mean=round(float(np.mean([x['p']['ev_strict'] for x in E])), 2)) if E else None
    F = [x for x in rows if isinstance(x['p'].get('fair'), (int, float))]
    if F:
        m, t = ct([100 * (x['r']['won'] - x['p']['fair']) for x in F], [x['r'].get('event_id') for x in F], 'D props lift over the flag-time Pinnacle fair')
        out['lift_over_flag_fair'] = dict(n=len(F), pts=m, t=t, mean_fair_minus_price_pts=round(100 * float(np.mean([x['p']['fair'] - x['r']['price'] for x in F])), 2))
    C = [x for x in rows if x['pin']]
    if C:
        cm, ctt = ct([100 * (x['pin'][0] - x['r']['price']) for x in C], [x['r'].get('event_id') for x in C], 'D props clv vs Pinnacle prop close')
        lm, lt = ct([100 * (x['r']['won'] - x['pin'][0]) for x in C], [x['r'].get('event_id') for x in C], 'D props lift over Pinnacle prop close')
        rm, _ = ct([roi1(x['r']) for x in C], [x['r'].get('event_id') for x in C])
        out['pinnacle_prop_close_same_line'] = dict(n=len(C), coverage=round(len(C) / len(rows), 2), clv_pts=cm, clv_t=ctt, lift_over_close_pts=lm, lift_t=lt, roi_these_rows=round(100 * rm, 1) if rm is not None else None,
                                                    expected_roi_from_close_pct=round(100 * float(np.mean([(x['pin'][0] - x['r']['price']) / x['r']['price'] for x in C])), 1),
                                                    median_close_age_min=round(float(np.median([x['pin'][2] for x in C if x['pin'][2] is not None])), 1) if any(x['pin'][2] is not None for x in C) else None)
    for v in ('novig', 'kalshi'):
        Cv = [x for x in rows if x[v]]
        if Cv:
            cm, ctt = ct([100 * (x[v][0] - x['r']['price']) for x in Cv], [x['r'].get('event_id') for x in Cv], f'D props clv vs {v} close')
            lm, lt = ct([100 * (x['r']['won'] - x[v][0]) for x in Cv], [x['r'].get('event_id') for x in Cv], f'D props lift over {v} close')
            out[f'{v}_prop_close_same_line'] = dict(n=len(Cv), coverage=round(len(Cv) / len(rows), 2), clv_pts=cm, clv_t=ctt, lift_over_close_pts=lm, lift_t=lt, by_rule=dict(collections.Counter(x['r']['rule'] for x in Cv)),
                                                      expected_roi_from_close_pct=round(100 * float(np.mean([(x[v][0] - x['r']['price']) / x['r']['price'] for x in Cv])), 1))
    best = [(x, (x['pin'] or x['novig'] or x['kalshi'])) for x in rows if (x['pin'] or x['novig'] or x['kalshi'])]
    if best:
        cm, ctt = ct([100 * (c[0] - x['r']['price']) for x, c in best], [x['r'].get('event_id') for x, c in best], 'D props clv vs best available close')
        out['best_available_close'] = dict(n=len(best), coverage=round(len(best) / len(rows), 2), clv_pts=cm, clv_t=ctt, expected_roi_from_close_pct=round(100 * float(np.mean([(c[0] - x['r']['price']) / x['r']['price'] for x, c in best])), 1),
                                           roi_these_rows=round(100 * float(np.mean([roi1(x['r']) for x, c in best])), 1))
    K = [x for x in rows if isinstance(x['p'].get('close_fair'), (int, float))]
    if K:
        cm, ctt = ct([100 * (x['p']['close_fair'] - x['r']['price']) for x in K], [x['r'].get('event_id') for x in K], 'D props clv vs logger close_fair')
        out['props_logger_close_fair'] = dict(n=len(K), clv_pts=cm, clv_t=ctt)
    out['by_rule'] = {}
    for rule in sorted({x['r']['rule'] for x in rows}):
        L = [x for x in rows if x['r']['rule'] == rule]; Cc = [x for x in L if x['pin']]
        m, t = ct([roi1(x['r']) for x in L], [x['r'].get('event_id') for x in L], f'D roi {rule}')
        cm, ctt = ct([100 * (x['pin'][0] - x['r']['price']) for x in Cc], [x['r'].get('event_id') for x in Cc], f'D clv {rule}')
        out['by_rule'][rule] = dict(n=len(L), roi=round(100 * m, 1) if m is not None else None, roi_t=t, n_close=len(Cc), clv_pts=cm, clv_t=ctt)
    return out


# ---------------------------------------------------------------- E
def section_e(R):
    out = {}
    def grp(name, L, reg=True):
        L = [r for r in L if graded(r)]; C = [r for r in L if isinstance(r.get('nv_close'), (int, float))]
        m, t = ct([roi1(r) for r in L], [r.get('event_id') for r in L], f'E roi {name}' if reg else None)
        lm, lt = ct([100 * (r['won'] - r['nv_close']) for r in C], [r.get('event_id') for r in C], f'E lift {name}' if reg else None)
        out[name] = dict(n=len(L), record=f"{sum(r['won'] for r in L)}-{sum(1 - r['won'] for r in L)}", roi_flat=round(100 * m, 1) if m is not None else None, roi_t=t, n_close=len(C), lift_over_close=lm, lift_t=lt)
    H = [r for r in R if r.get('board_status') == 'held']
    grp('held: Kalshi moved the other way', [r for r in H if 'Kalshi' in (r.get('board_why') or '')])
    grp('held: a rule on the other side', [r for r in H if 'rule on the other side' in (r.get('board_why') or '')])
    B = [r for r in R if r.get('board_status') == 'bet' and r.get('src') in ('system', 'curve')]
    for c in ('system A', 'system B', 'lean C'): grp(f'bets: {c}', [r for r in B if r.get('cat') == c], reg=False)
    A = [r for r in B if r.get('cat') == 'system A' and graded(r)]; C = [r for r in B if r.get('cat') == 'lean C' and graded(r)]
    if A and C:
        a = np.array([roi1(r) for r in A]); c = np.array([roi1(r) for r in C]); se = math.sqrt(a.var(ddof=1) / len(a) + c.var(ddof=1) / len(c))
        out['tier A minus lean C'] = dict(diff_roi=round(100 * float(a.mean() - c.mean()), 1), t=round(float((a.mean() - c.mean()) / se), 2)); TESTS.append(('E tier A minus C', out['tier A minus lean C']['t']))
    grp('paper: big money against (paper rule rows tagged)', [r for r in R if r.get('board_status') != 'dropped' and 'big money against' in (r.get('tags') or []) and r.get('src') != 'watch'])
    grp('all rows tagged big money with', [r for r in R if r.get('board_status') != 'dropped' and 'big money with' in (r.get('tags') or [])])
    grp('all rows tagged sharp accts with', [r for r in R if r.get('board_status') != 'dropped' and 'sharp accts with' in (r.get('tags') or [])])
    return out


# ---------------------------------------------------------------- F
def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def pct(v, q): v = sorted(v); return round(v[min(len(v) - 1, int(q * len(v)))], 1) if v else None


def section_f(cycle_path, builds_path):
    C = [json.loads(l) for l in open(cycle_path) if l.strip()]
    cyc = [c for c in C if not c.get('kind') and c.get('end')]; cred = [c for c in C if c.get('kind') == 'credits' and c.get('used') is not None]
    dur = [(ts(c['end']) - ts(c['start'])).total_seconds() for c in cyc]
    gaps = [(ts(b['start']) - ts(a['start'])).total_seconds() for a, b in zip(cyc, cyc[1:]) if 0 < (ts(b['start']) - ts(a['start'])).total_seconds() < 900]
    new = [c for c in cyc if c.get('new_rows')]
    lat = [(ts(c['pushed']) - ts(c['start'])).total_seconds() for c in new if c.get('pushed')]
    days = collections.defaultdict(lambda: [0, 0, 0.0])
    for c in cred: d = c['start'][:10]; days[d][0] += c['used']; days[d][1] += c['checks']; days[d][2] += (ts(c['end']) - ts(c['start'])).total_seconds() / 3600
    out = dict(cycles=len(cyc), first=cyc[0]['start'] if cyc else None, last=cyc[-1]['start'] if cyc else None, run_seconds_p50=pct(dur, .5), run_seconds_p95=pct(dur, .95),
               gap_between_checks_p50=pct(gaps, .5), gap_p95=pct(gaps, .95), cycles_with_new_rows=len(new), new_rows=sum(c['new_rows'] for c in new),
               flag_to_push_seconds_p50=pct(lat, .5), flag_to_push_p95=pct(lat, .95), unpushed_new_row_cycles=sum(1 for c in new if not c.get('pushed')),
               credits_by_day={d: dict(used=v[0], checks=v[1], loop_hours=round(v[2], 1), per_check=round(v[0] / v[1], 1) if v[1] else None) for d, v in sorted(days.items())},
               credits_remaining=cred[-1].get('remaining_after') if cred else None, every_seconds=cred[-1].get('every') if cred else None)
    tot_used = sum(c['used'] for c in cred); nd = len(days)
    if nd: out['credits_per_day_now'] = round(tot_used / nd); out['credits_per_day_at_120s_est'] = round(2 * tot_used / nd); out['credits_per_30d_at_120s_est'] = round(60 * tot_used / nd)
    Bt = sorted(ts(l.strip()) for l in open(builds_path) if l.strip())
    g = [(b - a).total_seconds() / 60 for a, b in zip(Bt, Bt[1:])]
    out['bet_log_builds'] = dict(n=len(Bt), first=Bt[0].isoformat() if Bt else None, last=Bt[-1].isoformat() if Bt else None, gap_min_p50=pct(g, .5), gap_min_p95=pct(g, .95), gap_min_max=round(max(g), 1) if g else None,
                                 gaps_over_20min=sum(1 for x in g if x > 20))
    return out


def main():
    from sharp.research.closes import all_closes, scrub
    use_all = all_closes()
    blp, closes, props, cycle, builds, outj, outm = sys.argv[1:8]
    D = json.load(open(blp)); R = scrub(D['rows'], use_all)
    labs = TR.bl_constants()[0]
    res = dict(bet_log_built=D['built'], rows=len(R))
    res['A_lanes'] = section_a(R, labs)
    res['B_demotion_replay'] = section_b(R)
    res['C_setup'], prop_pin = section_c(R, closes)
    res['D_props'] = section_d(R, props, prop_pin)
    res['E_decisions'] = section_e(R)
    res['F_latency_cost'] = section_f(cycle, builds)
    n = len(TESTS); trials = PRIOR_TRIALS + n
    res['tests_this_round'] = n; res['trials_total'] = trials
    res['t_needed_at_5pct_deflated'] = round(float(np.interp(0.05 / trials, [p1(x / 100) for x in range(600, 100, -1)], [x / 100 for x in range(600, 100, -1)])), 2)
    res['survive_deflation'] = [dict(test=a, t=t, deflated_p=round(min(1, trials * p1(t)), 4)) for a, t in TESTS if t is not None and trials * p1(t) <= 0.05]
    json.dump(res, open(outj, 'w'), indent=1, sort_keys=True)
    L = [f"Input: bet_log.json built {D['built']} ({len(R)} rows). Tests this round: {n}. Trials counted in total: {trials} (t needed after deflation: {res['t_needed_at_5pct_deflated']}).", '',
         '### A. Lanes: flat ROI, CLV and lift over the Pinnacle close', '', '| Lane | n | Flat ROI (t) | n with close | CLV pts (t) | Lift over close pts (t) | Bets for t 3.6: +5% ROI / 1 pt CLV |', '|---|---|---|---|---|---|---|']
    for k, s in res['A_lanes'].items():
        if 'roi_flat' not in s: L.append(f"| {k} | {s['n']} | | {s['n']} | | {s['lift_over_close']:+.2f} ({s['lift_t']}) | |"); continue
        L.append(f"| {k} | {s['n']} | {s['roi_flat']:+.1f}% ({s['roi_t']}) | {s['n_close']} | " + (f"{s['clv']:+.2f} ({s['clv_t']})" if s['clv'] is not None else '') + ' | ' + (f"{s['lift_over_close']:+.2f} ({s['lift_t']})" if s['lift_over_close'] is not None else '')
                 + f" | {s['bets_for_t36_at_5pct_roi']} / {s['bets_for_t36_at_1pt_clv']} |")
    L += ['', '### B. Demotion triggers replayed forward (scored only on bets after the trigger)', '', '| Trigger | Rules fired | Bets after | ROI after (t) | Lift over close after (t) | Control: later half of rules that never fired |', '|---|---|---|---|---|---|']
    for k, s in res['B_demotion_replay'].items():
        if k == 'split_half': continue
        L.append(f"| {k} | {s['rules_fired']} | {s['after_n']} | " + (f"{s['after_roi']:+.1f}% ({s['after_roi_t']})" if s['after_roi'] is not None else '') + ' | ' + (f"{s['after_lift_over_close']:+.2f} ({s['after_lift_t']})" if s['after_lift_over_close'] is not None else '')
                 + f" | {s['control_n']} bets, {s['control_roi']:+.1f}% |")
    sh = res['B_demotion_replay'].get('split_half')
    if sh: L += ['', f"Split-half across {sh['rules']} rules (rank correlation): early CLV vs later ROI {sh['early_clv_vs_late_roi']:+.2f}; early ROI vs later ROI {sh['early_roi_vs_late_roi']:+.2f}; early CLV vs later CLV {sh['early_clv_vs_late_clv']:+.2f}."]
    L += ['', '### C. Joint model re-run: event clusters, day clusters, cluster bootstrap', '', '| Tag | n | Coef pts | t (event) | t (day) | Bootstrap 95% CI |', '|---|---|---|---|---|---|']
    for f, s in res['C_setup']['joint']['tags'].items(): L.append(f"| {f} | {s['n']} | {s['coef']:+.2f} | {s['t_event']} | {s['t_day']} | {s['boot_ci95'][0]:+.1f} to {s['boot_ci95'][1]:+.1f} |")
    open(outm, 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
