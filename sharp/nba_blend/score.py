"""Frozen scorer for the Dec 23 NBA props blend (Variant B, "market + model calibration layer").

Every formula is copied unchanged from the study (workspace research/nba_model_2026/model.py, pre-reg PLAN.md commit 6195e56);
only the fitted numbers are read from frozen_1223.json instead of being refit. MODEL_HASH = sha256 of that file, written on
every paper row so a changed model can never mix into the record.
Bet rule B (fixed in the pre-reg): edge = blend probability of a side minus our cost (implied prob of the best FanDuel/Caesars
price + 0.0116 fill gap); bet the larger-edge side when edge >= 0.02; only prices from -300 to +300."""
import os, json, math, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = os.path.join(HERE, 'frozen_1223.json')
_raw = open(FROZEN, 'rb').read()
MODEL_HASH = hashlib.sha256(_raw).hexdigest()
P = json.loads(_raw)
STATS = ['pts', 'reb', 'ast', 'tpm', 'pra']
GRID = {s: tuple(v) for s, v in P['grid'].items()}
MB, GB, ALPHA, WB = P['minutes'], P['glm'], P['alpha'], P['wB']
GAP = 0.0116
THR = 0.02


def rate(r, h, K): return (r[f'ws{h}_{r["stat"]}'] + K * r['lg']) / (r[f'wm{h}'] + K)


def mfeat(r):
    sp = abs(r['spread']) if r['spread'] is not None else 0.0
    return [1.0, r['ewm_min'], r['avg20'], r['b2b'], sp, sp * sp / 10, r['mates_out'], r['returning'], int(r['ngames'] < 5)]


def mhat(r): return max(4.0, sum(a * b for a, b in zip(MB, mfeat(r))))


def oppf(r):
    lg_team = r['lg'] * 240
    return (r['opp_s'] + 5 * lg_team) / (r['opp_min'] / 240 + 5) / lg_team


def gfeat(r):
    tm = r['total'] is None
    return [1.0, math.log(oppf(r)), 0.0 if tm else (r['total'] - 225) / 10, r['mates_out'] / 48, int(tm)]


def base(r): h, K = GRID[r['stat']]; return math.log(mhat(r) * rate(r, h, K))


def nb_over(mu, a, line):
    """P(X > line) under NB(mean mu, var mu + a mu^2); integer line -> conditional on no push"""
    rr = 1 / a; p = rr / (rr + mu)
    pm = p ** rr; cdf = 0.0; k = 0; fl = math.floor(line); push = 0.0
    while k <= fl:
        if k == line: push = pm
        cdf += pm; pm *= (k + rr) / (k + 1) * (1 - p); k += 1
    over = 1 - cdf
    if line == fl: return over / max(1e-9, 1 - push)
    return over


def lg_(p): p = min(0.999, max(0.001, p)); return math.log(p / (1 - p))


def bfeat(r):
    x0 = lg_(r['fair']); d = lg_(r['pA']) - x0; v = []
    for s in STATS:
        on = int(r['stat'] == s); v += [on, on * x0, on * d]
    tm = r['total'] is None; pm = r['pin'] is None
    v += [r['b2b'], (r['spread'] or 0) / 10, 0.0 if tm else (r['total'] - 225) / 10, r['mates_out'] / 48, math.log(r['line']),
          0.0 if pm else 100 * (r['fair'] - r['pin']), int(pm)]
    return v


def score(r):
    """adds mu, pA (own projection) and pB (blend) to a builder row"""
    s = r['stat']; mu = math.exp(base(r) + sum(a * b for a, b in zip(GB[s], gfeat(r))))
    r['mu'] = mu; r['pA'] = min(0.999, max(0.001, nb_over(mu, ALPHA[s], r['line'])))
    r['pB'] = 1 / (1 + math.exp(-sum(a * b for a, b in zip(WB, bfeat(r)))))
    return r


def pick(r, thr=THR):
    """bet rule B. Returns None or dict(side, price, cost, edge, p). Prices are decimal; -300..+300 = 1.333..4.0."""
    opts = []
    for side, price, p in (('over', r['bo'], r['pB']), ('under', r['bu'], 1 - r['pB'])):
        if not price or price < 1 + 100 / 300 or price > 4.0: continue
        c = 1 / price + GAP; opts.append((p - c, side, c, price, p))
    if not opts: return None
    e, side, c, price, p = max(opts)
    if e < thr: return None
    return dict(side=side, price=price, cost=c, edge=e, p=p)


def ret(cost, win):
    """study grading: return per 1 unit at cost (price + fill gap); push/void -> 0"""
    return 0.0 if win is None else ((1 - cost) / cost if win else -1.0)
