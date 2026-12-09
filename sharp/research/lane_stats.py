"""12/9 lane reset (Sean via Kirk): one record function for every lane, so every number in the reset is computed the same way.

ROI at OUR price: the row's 'price' is our cost (implied probability at the venue, fees in, as bet_log.py logs it). Flat 1u by Sean's unit
rule: a favourite (price > 0.5) is bet to WIN 1u (risk p / (1 - p)), even or plus money RISKS 1u. ROI = profit / risk. Pushes count 0 / 0.
95% CI: bootstrap over rows (10,000 resamples, seed 1209), percentile interval, on the ROI ratio. 'centered below 0' = the CI midpoint < 0.
Gate (Sean, 12/9): eligible / promotable only with n >= 30 graded AND the CI not centered below 0."""
import random

SEED = 1209; BOOT = 10000; MIN_N = 30


def flat1(p, won):
    """(profit, risk) for a flat 1u bet at implied price p; None when ungradable."""
    if won is None or p is None or not 0 < p < 1: return None
    risk = p / (1 - p) if p > 0.5 else 1.0
    if won == 0.5: return (0.0, 0.0)
    win = 1.0 if p > 0.5 else (1 - p) / p
    return (win if won else -risk, risk)


def record(rows, key_price='price', key_won='won', seed=SEED, boot=BOOT, cluster=None):
    """rows: dicts with price and won (1, 0, 0.5). Returns n, w, l, p, units (flat 1u), roi %, ci95 [lo, hi], mid, gate fields.
    cluster: optional row key (e.g. 'event_id'); the bootstrap then resamples whole clusters, so same-game rows move together."""
    XR = [(flat1(r.get(key_price), r.get(key_won)), r.get(cluster) if cluster else i) for i, r in enumerate(rows)]
    XR = [x for x in XR if x[0] is not None]
    X = [x[0] for x in XR]
    n = len(X); w = sum(1 for r in rows if r.get(key_won) == 1 and flat1(r.get(key_price), 1)); l = sum(1 for r in rows if r.get(key_won) == 0 and flat1(r.get(key_price), 0))
    pu = sum(1 for x in X if x == (0.0, 0.0))
    if not n or not sum(x[1] for x in X):
        return dict(n=n, w=w, l=l, p=pu, units=0.0, roi=None, ci95=None, mid=None, eligible=False, why='no graded rows')
    units = sum(x[0] for x in X); roi = 100 * units / sum(x[1] for x in X)
    rng = random.Random(seed); bs = []
    CL = {}
    for x, c in XR: CL.setdefault(c, []).append(x)
    groups = list(CL.values()); k = len(groups)
    for _ in range(boot):
        s = [x for _ in range(k) for x in groups[rng.randrange(k)]]; rk = sum(x[1] for x in s)
        if rk: bs.append(100 * sum(x[0] for x in s) / rk)
    bs.sort(); lo, hi = bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1]
    mid = (lo + hi) / 2
    ok = n >= MIN_N and mid >= 0
    why = 'passes: n >= 30 and the CI is not centered below 0' if ok else ('n under 30' if n < MIN_N else 'the 95% CI is centered below 0')
    return dict(n=n, w=w, l=l, p=pu, units=round(units, 2), roi=round(roi, 1), ci95=[round(lo, 1), round(hi, 1)], mid=round(mid, 1), eligible=ok, why=why, clusters=k)


def fmt(r):
    if not r or r.get('roi') is None: return f"n {r.get('n', 0) if r else 0}, no graded rows"
    return f"n {r['n']}, {r['w']}-{r['l']}" + (f"-{r['p']}" if r['p'] else '') + f", {r['units']:+.2f}u, ROI {r['roi']:+.1f}% (95% CI {r['ci95'][0]:+.1f} to {r['ci95'][1]:+.1f})"


def promote_decision(rec_all, rec_real=None):
    """12/9 gate for a lane on Sean's promote list. Live only when its paper record passes (n >= 30, CI not centered below 0) AND, where the
    lane has 30+ graded real-money rows, those pass too (Sean, Dec 8: ROI at the prices we actually got). Otherwise 'flag to Sean'."""
    if not rec_all or not rec_all.get('eligible'):
        return 'flag to Sean', f"paper record: {(rec_all or {}).get('why', 'no graded rows')}"
    if rec_real and rec_real.get('n', 0) >= MIN_N and not rec_real.get('eligible'):
        return 'flag to Sean', f"paper record passes, but the real-money rows fail: {rec_real['why']}"
    return 'live', 'passes: n >= 30 and the CI is not centered below 0'
