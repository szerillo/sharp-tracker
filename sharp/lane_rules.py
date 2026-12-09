"""Promotion / demotion read for TAIL lanes (sharp A / B / C flags, expert tails) and SYSTEMS (curve, lean, situational).
Sean, 12/8: on these lanes we do not originate prices, so CLV is a diagnostic, not the judge. The judge is ROI at OUR fill prices.

Rule (flag only: nothing here changes a tier, a size or a cap; Sean decides on every flag)
  Input: the lane's graded bets in time order, each as profit per unit risked at the price we actually got (fees in).
  Needs n >= 30. A 90% bootstrap interval for ROI (2,000 resamples of whole games, fixed seed) and a t-stat are reported.
  Plateau check: the sample is cut into chronological thirds.
  PROMOTE?  n >= 30, the interval's lower end > 0, and the plateau holds (latest third > 0 and at least 2 of 3 thirds > 0).
  DEMOTE?   n >= 30, the interval's upper end < 0, and the latest third < 0 with at least 2 of 3 thirds < 0; or n >= 100 and ROI <= 0.
  HOLD      anything else. When the read is HOLD, mean CLV (if given) is shown as a lean, never as a verdict.
A PROMOTE? flag is a request for Sean's review. The stricter promotion bar (docs/research/TIER_RECHECK_2026-12-08.md: 100+ bets, t >= 3
after counting trials) still gates real money; 'passes_strict' says whether the lane clears it."""
import math, random

MIN_N, BOOT, SEED, LEVEL = 30, 2000, 1209, 0.90


def _mean(v): return sum(v) / len(v) if v else None


def boot_ci(returns, groups=None, level=LEVEL, B=BOOT, seed=SEED):
    """Percentile interval for the mean return, resampling whole groups (games) so two bets on one game stay together."""
    n = len(returns)
    if n < 2: return None
    groups = groups if groups is not None else list(range(n))
    G = {}
    for r, g in zip(returns, groups): s = G.setdefault(g, [0.0, 0]); s[0] += r; s[1] += 1
    K = list(G.values()); k = len(K); rng = random.Random(seed); out = []
    for _ in range(B):
        a = b = 0.0
        for _ in range(k): s = K[rng.randrange(k)]; a += s[0]; b += s[1]
        out.append(a / b)
    out.sort(); lo = out[int((1 - level) / 2 * B)]; hi = out[min(B - 1, int((1 + level) / 2 * B))]
    return lo, hi


def t_stat(returns, groups=None):
    n = len(returns)
    if n < 2: return None
    m = _mean(returns); groups = groups if groups is not None else list(range(n)); G = {}
    for r, g in zip(returns, groups): G[g] = G.get(g, 0.0) + (r - m)
    k = len(G)
    if k < 2: return None
    se = math.sqrt(sum(x * x for x in G.values()) * k / (k - 1)) / n
    return m / se if se > 0 else None


def verdict(returns, groups=None, clv=None, trials=1):
    """returns: profit per unit risked at our fill price, in time order. clv: optional list of CLV points (diagnostic only)."""
    n = len(returns); out = dict(n=n, min_n=MIN_N, flag='HOLD', why='')
    if not n: out['why'] = 'no graded bets'; return out
    roi = _mean(returns); t = t_stat(returns, groups); ci = boot_ci(returns, groups)
    h = n // 3; thirds = [_mean(returns[:h]), _mean(returns[h:2 * h]), _mean(returns[2 * h:])] if h else [None, None, None]
    pos = sum(1 for x in thirds if x is not None and x > 0); neg = sum(1 for x in thirds if x is not None and x < 0)
    plateau_up = thirds[2] is not None and thirds[2] > 0 and pos >= 2; plateau_dn = thirds[2] is not None and thirds[2] < 0 and neg >= 2
    out.update(roi=round(100 * roi, 1), t=round(t, 2) if t is not None else None, ci90=[round(100 * ci[0], 1), round(100 * ci[1], 1)] if ci else None,
               thirds=[round(100 * x, 1) if x is not None else None for x in thirds], plateau=bool(plateau_up),
               clv=round(_mean(clv), 2) if clv else None, clv_n=len(clv) if clv else 0)
    p_one = 0.5 * math.erfc((t or 0) / math.sqrt(2))
    out['passes_strict'] = bool(n >= 100 and t is not None and t >= 3 and min(1.0, trials * p_one) <= 0.05)
    if n < MIN_N: out['why'] = f'{n} graded, needs {MIN_N}'; return out
    if ci and ci[0] > 0 and plateau_up: out.update(flag='PROMOTE?', why='ROI interval above 0 and the plateau holds')
    elif (ci and ci[1] < 0 and plateau_dn) or (n >= 100 and roi <= 0):
        out.update(flag='DEMOTE?', why='ROI interval below 0 in a steady decline' if (ci and ci[1] < 0 and plateau_dn) else '100+ bets and ROI at or below 0')
    else:
        lean = '' if not clv else f"; CLV {out['clv']:+.2f} pts is a lean only"
        out['why'] = ('ROI interval spans 0' if ci and ci[0] <= 0 <= ci[1] else 'interval clear of 0 but the plateau check fails') + lean
    return out
