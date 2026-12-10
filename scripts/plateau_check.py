#!/usr/bin/env python3
"""plateau_check.py: is a tuned rule's best setting a plateau or a lone spike? (Kirk, Dec 9; no model)

Sources (Sean, Dec 8 links): @ludoonchart robustness grid ("keep a setting only if its neighbours are also
positive"), @robtrujillo421 300M-strategy search lessons (score on open / mark-to-market drawdown, not just closed
trades; winners that sit on the minimum-trade floor are suspect; count every setting you tried), and the
deflated Sharpe ratio (Bailey & Lopez de Prado 2014) for the multiple-testing haircut.

INPUT: a CSV with one row per tried setting. Required columns: one or more parameter columns (named with --params),
  plus `n` (bets/trades) and `roi` (mean return per unit staked, e.g. 0.034). Optional: `sd` (per-bet SD of return;
  default 1.0 for even-money style bets), `open_dd` (worst open/mark-to-market drawdown, units, positive number),
  `closed_dd` (closed-trade drawdown), `frozen` (1 if the setting was fixed before the held-out run).
  Every row you tried must be in the file, including the bad ones: the row count IS the multiple-testing count.

CHECKS (each PASS/FAIL, overall PASS only if all pass):
  P1 plateau     : the best setting's grid neighbours (every setting one step away on each parameter, diagonals
                   included) are all ROI > 0, and their median ROI >= --keep (default 0.5) x the best ROI.
  P2 min-n floor : the best setting's n is above --min-n x (1 + --floor-margin) (default min-n 30, margin 0.25),
                   i.e. the winner is not sitting on the minimum-sample filter (Trujillo: winners clustered there).
  P3 deflated    : the best setting's per-bet Sharpe beats the expected max Sharpe of N=rows null trials
                   (deflated Sharpe probability >= --dsr, default 0.95).
  P4 open DD     : if open_dd is given, open_dd <= --dd-ratio x closed_dd (default 1.5) and open_dd <= --max-dd
                   (default: no cap). Missing column -> WARN (not scored), because closed-trade P&L can hide open losses.
  P5 frozen      : if a `frozen` column exists, the best setting must have frozen=1 (chosen before the held-out run).

Usage:  python3 -I scripts/plateau_check.py grid.csv --params minedge,maxprice [--min-n 30] [--json]
Self-test (planted plateau passes, planted spike / floor-hugger / many-trials fail):
        python3 -I scripts/plateau_check.py --selftest
Exit: 0 PASS, 1 FAIL, 2 bad input.
"""
import sys, csv, json, math, argparse, statistics, random

EULER = 0.5772156649015329


def norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def norm_ppf(p):
    # Acklam's rational approximation (abs err < 1.2e-9); enough for a haircut
    if p <= 0 or p >= 1:
        raise ValueError('p out of (0,1)')
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > 1 - pl:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5; r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


def expected_max_sharpe(n_trials, var_sr):
    """E[max of N iid N(0, var_sr)] (Bailey & Lopez de Prado 2014)."""
    if n_trials <= 1:
        return 0.0
    s = math.sqrt(var_sr)
    return s * ((1 - EULER) * norm_ppf(1 - 1.0 / n_trials) + EULER * norm_ppf(1 - 1.0 / (n_trials * math.e)))


def deflated_sharpe_prob(sr, n_obs, n_trials, var_sr):
    """P(true SR > SR0) where SR0 = expected max of n_trials null Sharpes; skew/kurtosis terms omitted (bets ~ symmetric)."""
    sr0 = expected_max_sharpe(n_trials, var_sr)
    if n_obs < 2:
        return 0.0, sr0
    z = (sr - sr0) * math.sqrt(n_obs - 1) / math.sqrt(1 + 0.5 * sr * sr)
    return norm_cdf(z), sr0


def load(path, params):
    rows = []
    with open(path, newline='') as f:
        for r in csv.DictReader(f):
            try:
                row = {p: float(r[p]) for p in params}
                row['n'] = int(float(r['n'])); row['roi'] = float(r['roi'])
                for k in ('sd', 'open_dd', 'closed_dd', 'frozen'):
                    if r.get(k) not in (None, ''):
                        row[k] = float(r[k])
            except (KeyError, ValueError) as e:
                raise SystemExit(f'bad row {r}: {e}')
            rows.append(row)
    if not rows:
        raise SystemExit('empty grid')
    return rows


def check(rows, params, min_n=30, floor_margin=0.25, keep=0.5, dsr_bar=0.95, dd_ratio=1.5, max_dd=None):
    levels = {p: sorted({r[p] for r in rows}) for p in params}
    idx = {p: {v: i for i, v in enumerate(levels[p])} for p in params}
    eligible = [r for r in rows if r['n'] >= min_n]
    out = {'n_settings': len(rows), 'eligible': len(eligible), 'checks': {}, 'warn': []}
    if not eligible:
        out['checks']['P0_any_eligible'] = {'pass': False, 'why': f'no setting has n >= {min_n}'}
        out['pass'] = False
        return out
    best = max(eligible, key=lambda r: r['roi'])
    out['best'] = {k: best[k] for k in best}
    # P1 plateau
    bi = {p: idx[p][best[p]] for p in params}
    nbrs = [r for r in rows if r is not best and all(abs(idx[p][r[p]] - bi[p]) <= 1 for p in params)]
    nb_roi = [r['roi'] for r in nbrs]
    if not nbrs:
        p1 = {'pass': False, 'why': 'best setting has no grid neighbours (edge of a 1-point grid): cannot show a plateau'}
    else:
        med = statistics.median(nb_roi)
        ok = best['roi'] > 0 and min(nb_roi) > 0 and med >= keep * best['roi']
        p1 = {'pass': ok, 'neighbours': len(nbrs), 'min_roi': round(min(nb_roi), 5), 'median_roi': round(med, 5),
              'best_roi': round(best['roi'], 5), 'why': 'plateau' if ok else 'spike: a neighbour is <= 0 or the median neighbour is < keep x best'}
    out['checks']['P1_plateau'] = p1
    # P2 min-n floor
    floor = min_n * (1 + floor_margin)
    out['checks']['P2_min_n_floor'] = {'pass': best['n'] > floor, 'best_n': best['n'], 'floor': floor,
                                       'why': 'ok' if best['n'] > floor else 'winner sits on the minimum-sample filter'}
    # P3 deflated Sharpe (per-bet Sharpe = roi / sd)
    # null variance of a per-bet Sharpe = sampling variance 1/n (not the cross-sectional spread of the grid, which
    # mixes in real signal differences between settings). Rows count as independent trials: conservative for grids.
    var_sr = 1.0 / max(1, statistics.median([r['n'] for r in rows]))
    sr = best['roi'] / best.get('sd', 1.0)
    prob, sr0 = deflated_sharpe_prob(sr, best['n'], len(rows), var_sr)
    out['checks']['P3_deflated_sharpe'] = {'pass': prob >= dsr_bar, 'prob': round(prob, 4), 'sr': round(sr, 5),
                                           'sr0_expected_max_null': round(sr0, 5), 'trials': len(rows)}
    # P4 open drawdown
    if 'open_dd' in best:
        cd = best.get('closed_dd')
        ok = (cd is None or best['open_dd'] <= dd_ratio * max(cd, 1e-9)) and (max_dd is None or best['open_dd'] <= max_dd)
        out['checks']['P4_open_drawdown'] = {'pass': ok, 'open_dd': best['open_dd'], 'closed_dd': cd, 'ratio_cap': dd_ratio, 'max_dd': max_dd}
    else:
        out['warn'].append('P4 not scored: no open_dd column (closed-trade P&L can hide open drawdown; add mark-to-market DD)')
    # P5 frozen before held-out
    if 'frozen' in best:
        out['checks']['P5_frozen'] = {'pass': best['frozen'] == 1}
    out['pass'] = all(c['pass'] for c in out['checks'].values())
    return out


def _grid(fn, params=('a', 'b'), steps=7, n=200, sd=1.0, seed=1):
    rnd = random.Random(seed); rows = []
    for i in range(steps):
        for j in range(steps):
            r = {'a': float(i), 'b': float(j), 'sd': sd}
            r.update(fn(i, j, rnd)); r.setdefault('n', n); rows.append(r)
    return rows


def selftest():
    res = {}
    # 1) broad plateau around (3,3), real edge 8%, n=5000 per setting -> PASS (6% on 2,000 bets x 49 tries does NOT clear the haircut)
    plat = _grid(lambda i, j, r: {'roi': 0.08 - 0.004 * ((i - 3) ** 2 + (j - 3) ** 2) + r.gauss(0, 0.002), 'n': 5000})
    res['plateau'] = check(plat, ['a', 'b'])['pass']
    # 2) lone spike at (2,5): everything ~0 except one cell -> FAIL P1
    spike = _grid(lambda i, j, r: {'roi': (0.08 if (i, j) == (2, 5) else r.gauss(-0.005, 0.01)), 'n': 2000})
    res['spike'] = check(spike, ['a', 'b'])['pass']
    # 3) plateau but the winner hugs the min-n floor (n=32 vs min 30) -> FAIL P2
    hug = _grid(lambda i, j, r: {'roi': 0.06 - 0.004 * ((i - 3) ** 2 + (j - 3) ** 2) + (0.02 if (i, j) == (3, 3) else 0), 'n': (32 if (i, j) == (3, 3) else 2000)})
    res['floor'] = check(hug, ['a', 'b'])['pass']
    # 4) pure noise, 49 tries, n=150: best looks good, deflated Sharpe must FAIL
    noise = _grid(lambda i, j, r: {'roi': r.gauss(0, 1 / math.sqrt(150)), 'n': 150}, seed=7)
    res['noise'] = check(noise, ['a', 'b'])['checks']['P3_deflated_sharpe']['pass']
    # 5) open drawdown far above closed -> FAIL P4
    dd = [dict(r, open_dd=40.0, closed_dd=5.0) for r in plat]
    res['open_dd'] = check(dd, ['a', 'b'])['pass']
    want = {'plateau': True, 'spike': False, 'floor': False, 'noise': False, 'open_dd': False}
    ok = res == want
    print(json.dumps({'selftest': 'PASS' if ok else 'FAIL', 'got': res, 'want': want}))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('csv', nargs='?'); ap.add_argument('--params')
    ap.add_argument('--min-n', type=int, default=30); ap.add_argument('--floor-margin', type=float, default=0.25)
    ap.add_argument('--keep', type=float, default=0.5); ap.add_argument('--dsr', type=float, default=0.95)
    ap.add_argument('--dd-ratio', type=float, default=1.5); ap.add_argument('--max-dd', type=float)
    ap.add_argument('--json', action='store_true'); ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.csv or not a.params:
        ap.print_usage(); return 2
    params = [p.strip() for p in a.params.split(',') if p.strip()]
    out = check(load(a.csv, params), params, a.min_n, a.floor_margin, a.keep, a.dsr, a.dd_ratio, a.max_dd)
    if a.json:
        print(json.dumps(out, indent=1))
    else:
        print(('PASS' if out['pass'] else 'FAIL') + f"  settings={out['n_settings']} eligible={out['eligible']}")
        for k, v in out['checks'].items():
            print(f"  {k}: {'PASS' if v['pass'] else 'FAIL'}  " + ', '.join(f'{x}={y}' for x, y in v.items() if x != 'pass'))
        for w in out['warn']:
            print('  WARN ' + w)
    return 0 if out['pass'] else 1


if __name__ == '__main__':
    sys.exit(main())
