#!/usr/bin/env python3
"""Signal review across every graded row we have generated, paper and live (Sean via Kirk, 12/9). Research only.

Question: which features predict RESULTS, measured as ROI at our logged price (won / price - 1, the price as logged, fees where the log has
them)? CLV is not used anywhere in this script (Sean 12/8: tails and systems are judged on ROI at our prices).

Input: data/state/bet_log.json.   Usage: python3 sharp/research/signal_review.py BET_LOG OUT.json OUT.md
Rows: graded, not dropped or excluded, price 0.05-0.95. Groups: system (system + curve), sharp, paper, watch, tennis, props (+ mma).
Time split: rows are ordered by game start; TRAIN = the first 60%, TEST = the last 40%. Nothing from TEST is used to choose anything.

Features, each cut into levels: lane, sport, venue, market type, price band, hours to the start at the flag, day of week (ET), line move
before the flag (direction and size), every tag, number of agreeing and opposing signals, another rule on the same bet, system and sharp
agreeing, Novig depth, Pinnacle limit, edge vs fair at the flag, fee drag, and whether a resting order would have filled.

PASS BAR (written before any result was read)
  A test = one feature level over all rows, or one feature level inside one group, with 50+ TRAIN rows. Every test is counted.
  Benjamini-Hochberg across all of them on the TRAIN two-sided p (t clustered by game).
  HOLDS  BH q <= 0.10 on TRAIN, and on TEST (30+ rows) the same sign with one-sided p <= 0.10.
  LEAD   TRAIN |t| >= 2 and TEST same sign with |t| >= 1 (30+ rows), but not HOLDS. For paper-tracking only.
Model check: a ridge regression of the return on every feature level, fitted on TRAIN only, then scored on TEST: ROI of the top third of
predictions against the bottom third, with a 90% bootstrap interval for the gap (whole games resampled, seed 1209)."""
import collections, datetime as dt, json, math, os, sys
from zoneinfo import ZoneInfo
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp import constants as C

ET = ZoneInfo('America/New_York'); SEED = 1209


def band(x, cuts, labels):
    for c, l in zip(cuts, labels):
        if x < c: return l
    return labels[-1]


def feats(r):
    f = {}; tags = r.get('tags') or []; p = r['price']
    f['lane'] = r.get('cat') if r['src'] != 'watch' else 'watch: ' + str(r.get('rule'))
    f['sport'] = r.get('sport'); v = r.get('venue') or '?'; f['venue'] = v if v in ('Kalshi', 'Novig', 'Polymarket', 'DK', 'FD', 'Caesars') else 'fair price / other'
    bt = r.get('bet_type') or r.get('market') or ''
    f['market'] = 'prop' if 'prop' in bt else 'team total' if 'tt' in bt else ('1st half / period / quarter ' if bt[:2] in ('1h', '1q', '1p') else '') + ('ml' if 'ml' in bt else 'spread' if 'spread' in bt or bt.endswith('_rl') else 'total' if 'total' in bt else 'other')
    f['price'] = band(p, [0.35, 0.45, 0.55, 0.65], ['under 35c', '35-45c', '45-55c', '55-65c', '65c+'])
    if r.get('lead_h') is not None: f['hours to start'] = band(r['lead_h'], [1, 3, 12, 24], ['under 1h', '1-3h', '3-12h', '12-24h', '24h+'])
    try: f['day'] = dt.datetime.fromisoformat(r['start'].replace('Z', '+00:00')).astimezone(ET).strftime('%a')
    except Exception: pass
    m = r.get('move_at_flag')
    if isinstance(m, dict) and m.get('dir'):
        big = abs(m.get('pts') or 0) >= (2 if m.get('unit') == 'pts' else 1)
        f['move before flag'] = 'flat' if m['dir'] == 'flat' else f"{'big ' if big else 'small '}{m['dir']}"
    for t in tags:
        if t not in ('no signal against', 'any signal against'): f['tag: ' + t] = 'yes'
    nw = sum(1 for t in tags if t.endswith(' with') or t.endswith(' also')); na = sum(1 for t in tags if t.endswith(' against') and t != 'any signal against' and t != 'no signal against')
    f['agreeing signals'] = '0' if nw == 0 else '1' if nw == 1 else '2+'; f['opposing signals'] = '0' if na == 0 else '1' if na == 1 else '2+'
    f['another rule on the same bet'] = 'yes' if r.get('also') else 'no'
    if r['src'] in ('system', 'curve', 'props', 'tennis', 'mma'): f['system + sharp agree'] = 'yes' if ('sharp flag also' in tags or 'sharp accts with' in tags) else 'no'
    d = r.get('depth') or {}
    if d.get('novig_qty') is not None: f['Novig depth'] = band(d['novig_qty'], [100, 500, 2000], ['under 100', '100-500', '500-2000', '2000+'])
    if d.get('pinnacle_limit') is not None: f['Pinnacle limit'] = band(d['pinnacle_limit'], [1000, 5000, 15000], ['under 1k', '1-5k', '5-15k', '15k+'])
    if r.get('edge') is not None: f['edge vs fair at flag'] = band(r['edge'], [-1, 1, 3], ['under -1', '-1 to 1', '1 to 3', '3+'])
    fee = 100 * C.exch_fee(v, p, r.get('flagged'), routing=False, board=False) if v in ('Kalshi', 'Novig', 'Polymarket') else 0.0
    f['fee drag'] = 'none' if fee == 0 else 'under 1c' if fee < 1 else '1c+'
    if r.get('rest_filled') is not None: f['resting order would fill'] = 'yes' if r['rest_filled'] else 'no'
    return {k: str(v) for k, v in f.items() if v is not None}


def group(r): return 'system' if r['src'] in ('system', 'curve') else r['src']


def stat(L):
    n = len(L)
    if n < 2: return dict(n=n)
    m = sum(x['ret'] for x in L) / n; G = collections.defaultdict(float)
    for x in L: G[x['event']] += x['ret'] - m
    k = len(G); se = math.sqrt(sum(v * v for v in G.values()) * k / (k - 1)) / n if k > 1 else 0
    return dict(n=n, roi=round(100 * m, 1), t=round(m / se, 2) if se > 0 else None)


def p2(t): return math.erfc(abs(t) / math.sqrt(2)) if t is not None else 1.0


def main():
    blp, outj, outm = sys.argv[1:4]
    D = json.load(open(blp)); rows = []
    for r in D['rows']:
        p = r.get('price')
        if r.get('won') not in (0, 1) or r.get('excluded') or r.get('board_status') == 'dropped' or not isinstance(p, (int, float)) or not 0.05 < p < 0.95 or not r.get('start'): continue
        rows.append(dict(event=str(r.get('event_id') or r['id']), start=r['start'], ret=r['won'] / p - 1, won=r['won'], group=group(r), f=feats(r), status=r.get('board_status')))
    rows.sort(key=lambda x: x['start']); cut = int(0.6 * len(rows)); split = rows[cut]['start']
    for i, x in enumerate(rows): x['train'] = i < cut
    T = collections.defaultdict(list)
    for x in rows:
        for k, v in x['f'].items():
            T[('all rows', k, v)].append(x); T[(x['group'], k, v)].append(x)
    tests = []
    for key, L in T.items():
        tr = [x for x in L if x['train']]; te = [x for x in L if not x['train']]
        if len(tr) < 50: continue
        a, b = stat(tr), stat(te)
        if a.get('t') is None: continue
        tests.append(dict(scope=key[0], feature=key[1], level=key[2], train=a, test=b))
    m = len(tests); order = sorted(range(m), key=lambda i: p2(tests[i]['train']['t'])); run = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]; run = min(run, p2(tests[i]['train']['t']) * m / rank); tests[i]['train']['bh_q'] = round(run, 4)
    holds, leads = [], []
    for t in tests:
        a, b = t['train'], t['test']; same = b.get('n', 0) >= 30 and b.get('t') is not None and (b['roi'] > 0) == (a['roi'] > 0)
        if a['bh_q'] <= 0.10 and same and abs(b['t']) >= 1.2816: holds.append(t)
        elif abs(a['t']) >= 2 and same and abs(b['t']) >= 1: leads.append(t)
    # group baselines and the ridge model
    base = {g: dict(train=stat([x for x in rows if x['group'] == g and x['train']]), test=stat([x for x in rows if x['group'] == g and not x['train']])) for g in sorted({x['group'] for x in rows})}
    cols = sorted({(k, v) for x in rows for k, v in x['f'].items()}); ix = {c: i for i, c in enumerate(cols)}
    def mat(R):
        M = np.zeros((len(R), len(cols) + 1)); M[:, -1] = 1
        for i, x in enumerate(R):
            for kv in x['f'].items(): M[i, ix[kv]] = 1
        return M
    TR = [x for x in rows if x['train']]; TE = [x for x in rows if not x['train']]
    X, y = mat(TR), np.array([x['ret'] for x in TR]); lam = 200.0
    beta = np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ y); pred = mat(TE) @ beta
    o = np.argsort(pred); k3 = len(TE) // 3; lo = [TE[i] for i in o[:k3]]; hi = [TE[i] for i in o[-k3:]]; mid = [TE[i] for i in o[k3:-k3]]
    rng = np.random.default_rng(SEED)
    def cl(L):
        G = collections.defaultdict(lambda: [0.0, 0])
        for x in L: G[x['event']][0] += x['ret']; G[x['event']][1] += 1
        K = np.array(list(G.values())); return K[:, 0], K[:, 1]
    sh, ch = cl(hi); sl, cl_ = cl(lo); ih = rng.integers(0, len(sh), size=(2000, len(sh))); il = rng.integers(0, len(sl), size=(2000, len(sl)))
    d = sh[ih].sum(axis=1) / ch[ih].sum(axis=1) - sl[il].sum(axis=1) / cl_[il].sum(axis=1)
    model = dict(features=len(cols), ridge=lam, test_top_third=stat(hi), test_middle_third=stat(mid), test_bottom_third=stat(lo), top_minus_bottom=round(100 * float(np.mean([x['ret'] for x in hi]) - np.mean([x['ret'] for x in lo])), 1),
                 ci90=[round(100 * float(np.percentile(d, 5)), 1), round(100 * float(np.percentile(d, 95)), 1)],
                 rank_corr_test=round(float(np.corrcoef(np.argsort(np.argsort(pred)), np.argsort(np.argsort([x['ret'] for x in TE])))[0, 1]), 3),
                 top_third_real_money=stat([x for x in hi if x['status'] == 'bet']), bottom_third_real_money=stat([x for x in lo if x['status'] == 'bet']),
                 largest_train_weights=[dict(feature=cols[i][0], level=cols[i][1], weight_pts=round(100 * float(beta[i]), 1)) for i in sorted(range(len(cols)), key=lambda i: -abs(beta[i]))[:12]])
    key = lambda t: -abs(t['test'].get('t') or 0)
    out = dict(bet_log_built=D['built'], rows=len(rows), train=cut, test=len(rows) - cut, split_at=split, tests=m, pass_bh_train=sum(1 for t in tests if t['train']['bh_q'] <= 0.10), holds=sorted(holds, key=key), leads=sorted(leads, key=key),
               groups=base, model=model, all_tests=sorted(tests, key=lambda t: p2(t['train']['t'])))
    json.dump(out, open(outj, 'w'), indent=1, sort_keys=True)
    row = lambda t: f"| {t['scope']} | {t['feature']} | {t['level']} | {t['train']['n']}: {t['train']['roi']:+.1f}% (t {t['train']['t']}, q {t['train']['bh_q']}) | {t['test'].get('n', 0)}: {t['test'].get('roi', 0):+.1f}% (t {t['test'].get('t')}) |"
    hdr = ['| Rows | Feature | Level | TRAIN n: ROI (t, BH q) | TEST n: ROI (t) |', '|---|---|---|---|---|']
    L = [f"bet_log built {D['built']}. {len(rows):,} graded rows; TRAIN {cut:,} (games before {split[:10]}), TEST {len(rows) - cut:,}. Tests counted: {m}; passing BH at 10% on TRAIN: {out['pass_bh_train']}.", '',
         f"### Features that hold out of sample ({len(holds)})", ''] + (hdr + [row(t) for t in out['holds']] if holds else ['None.'])
    L += ['', f"### Leads: same sign in both periods, not proven ({len(leads)}; top 15 by TEST t)", ''] + (hdr + [row(t) for t in out['leads'][:15]] if leads else ['None.'])
    L += ['', '### Group baselines', '', '| Group | TRAIN n: ROI (t) | TEST n: ROI (t) |', '|---|---|---|']
    for g, b in base.items(): L.append(f"| {g} | {b['train'].get('n', 0)}: {b['train'].get('roi', 0):+.1f}% (t {b['train'].get('t')}) | {b['test'].get('n', 0)}: {b['test'].get('roi', 0):+.1f}% (t {b['test'].get('t')}) |")
    L += ['', '### All features together (ridge fitted on TRAIN, scored on TEST)', '',
          f"Top third of predictions: {model['test_top_third']['n']} rows, {model['test_top_third']['roi']:+.1f}%. Middle: {model['test_middle_third']['roi']:+.1f}%. Bottom third: {model['test_bottom_third']['roi']:+.1f}%. "
          f"Top minus bottom: {model['top_minus_bottom']:+.1f} pts ({model['ci90'][0]:+.1f} to {model['ci90'][1]:+.1f}). Rank correlation on TEST: {model['rank_corr_test']}."]
    open(outm, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()
