#!/usr/bin/env python3
"""Tier recheck against the stricter promotion bar (Sean via Kirk, 12/8). Recommend only: nothing here changes a tier, size or schedule.

Population: every bet_log row the board called a real-money bet (board_status 'bet'), graded, as it was placed. Rows from rules that were
later demoted stay in (no hindsight filtering). Every such row was logged forward, after the rule's evidence was fixed (Bet Labs backtest or
earlier paper rows), so it is out of sample for the decision that made it a bet.

Lanes (everything the board sizes above zero; sharp/bet_log.py size_units):
  tracker system A / system B / lean C (system and curve rows, minus the Bet Labs screens), Bet Labs live systems (TIER_1125_RULES),
  soccer sharp A/B, NBA sharp B, tennis (serve dog; paused since 12/2), props lane, MMA lean C. Expert tails are not in this repo.

Per lane and per rule: n graded, record, units at the board's size (fee-inclusive price, loss cap as in bet_log), ROI = units / risk
(favourites to win the size, plus money risks it), ROI t (per-row return units/risk, standard error clustered by game), CLV vs the Pinnacle
no-vig close (clv_nv, points; rows that have it), CLV t.
Trials: 167 counted through 12/5 (docs/research/JOINT_SIGNALS_2026-12-05.md) + 2 tests (ROI, CLV) per lane and per rule here.
Deflated p = min(1, trials x one-sided p of the larger t).

Verdict (fixed before running):
  PASS  n >= 100, ROI > 0, ROI t >= 3 or CLV t >= 3, and deflated p <= 0.05
  FAIL  n >= 100 and ROI <= 0, or ROI t <= -2 at any n          -> recommend paper (Sean decides)
  (12/8, after the first run and before any verdict was used: no t is computed under 10 rows, so the 'ROI t <= -2' arm needs 10+ rows.
  The first run printed t-stats in the thousands for all-loss runs of 2-4 bets.)
  WATCH anything else (n < 100, or positive but short of t 3)     -> keep, re-read at 100
Usage: python3 sharp/research/tier_recheck.py BET_LOG.json OUT.json OUT.md [--all-closes]
12/8: CLV reads Pinnacle closes only by default (sharp/research/closes.py). The 12/8 table used every close: re-run it with --all-closes."""
import collections, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
PRIOR_TRIALS = 167
MIN_T = 10


def bl_constants():
    from sharp import bet_log as B
    return B.TIER_1125_RULES, B.TIER_1125_FROM, B.SOCCER_SHARP_LIVE_FROM, B.NBA_SHARP_B_LIVE_FROM, B.TENNIS_PAUSED_FROM


def lane(r, labs):
    src, cat, sp = r.get('src'), r.get('cat') or '', r.get('sport')
    if src in ('system', 'curve'):
        if r.get('rule') in labs: return 'Bet Labs live systems'
        return {'system A': 'Tracker system A', 'system B': 'Tracker system B', 'lean C': 'Tracker lean C'}.get(cat, f'Tracker {cat}')
    if src == 'sharp':
        if sp == 'soccer': return 'Soccer sharp A/B'
        if sp == 'nba' and cat == 'sharp B': return 'NBA sharp B'
        return 'Sharp flags, other sports (before the 11/10 paper switch)'
    if src == 'tennis': return 'Tennis (serve dog)'
    if src == 'props': return 'Props lane'
    if src == 'mma': return 'MMA lean C'
    return f'other ({src})'


def risk(r):
    p, s = r['price'], r.get('size') or 0
    return s * p / (1 - p) if p > 0.5 else s


def tstat(vals, groups):
    n = len(vals)
    if n < 2: return (sum(vals) / n if n else None), None
    m = sum(vals) / n
    if n < MIN_T: return m, None          # too few rows for a clustered t (an all-loss run of 3 gives a t in the thousands)
    G = collections.defaultdict(float)
    for v, g in zip(vals, groups): G[g] += v - m
    k = len(G)
    if k < 2: return m, None
    se = math.sqrt(sum(x * x for x in G.values()) * k / (k - 1)) / n
    return m, (m / se if se > 0 else None)


def stats(L):
    L = [r for r in L if r.get('units') is not None and r.get('won') in (0, 0.5, 1) and isinstance(r.get('price'), (int, float)) and risk(r) > 0]
    if not L: return dict(n=0)
    u = sum(r['units'] for r in L); rk = sum(risk(r) for r in L)
    m, t = tstat([r['units'] / risk(r) for r in L], [r.get('event_id') for r in L])
    C = [r for r in L if isinstance(r.get('clv_nv'), (int, float))]
    cm, ct = tstat([r['clv_nv'] for r in C], [r.get('event_id') for r in C]) if C else (None, None)
    w = sum(1 for r in L if r['won'] == 1); l = sum(1 for r in L if r['won'] == 0)
    return dict(n=len(L), record=f'{w}-{l}' + (f'-{len(L) - w - l}' if len(L) - w - l else ''), units=round(u, 2), risk=round(rk, 2), roi=round(100 * u / rk, 1),
                roi_t=round(t, 2) if t is not None else None, clv_n=len(C), clv=round(cm, 2) if cm is not None else None, clv_t=round(ct, 2) if ct is not None else None,
                first=min(r['start'] for r in L)[:10], last=max(r['start'] for r in L)[:10])


def p_one(t): return 0.5 * math.erfc(t / math.sqrt(2)) if t is not None else 1.0


def verdict(s, trials):
    if not s.get('n'): return 'NO DATA', None
    tbest = max([x for x in (s['roi_t'], s['clv_t']) if x is not None], default=None)
    dp = min(1.0, trials * p_one(tbest)) if tbest is not None else 1.0
    if s['n'] >= 100 and s['roi'] > 0 and tbest is not None and tbest >= 3 and dp <= 0.05: v = 'PASS'
    elif (s['n'] >= 100 and s['roi'] <= 0) or (s['roi_t'] is not None and s['roi_t'] <= -2): v = 'FAIL'
    else: v = 'WATCH'
    return v, round(dp, 4)


def main():
    from sharp.research.closes import all_closes, scrub
    use_all = all_closes()
    blp, outj, outm = sys.argv[1:4]
    labs, labs_from, soc_from, nba_from, ten_pause = bl_constants()
    D = json.load(open(blp)); R = [r for r in scrub(D['rows'], use_all) if r.get('board_status') == 'bet']
    by_lane = collections.defaultdict(list); by_rule = collections.defaultdict(list)
    for r in R:
        ln = lane(r, labs); by_lane[ln].append(r)
        if ln.startswith(('Tracker', 'Bet Labs', 'Props', 'MMA')): by_rule[(ln, r.get('rule'))].append(r)
    LS = {k: stats(v) for k, v in by_lane.items()}; RS = {k: stats(v) for k, v in by_rule.items()}
    trials = PRIOR_TRIALS + 2 * (sum(1 for s in LS.values() if s.get('n')) + sum(1 for s in RS.values() if s.get('n')))
    for s in list(LS.values()) + list(RS.values()): s['verdict'], s['deflated_p'] = verdict(s, trials)
    live_now = {'Tracker system A': 'yes', 'Tracker system B': 'yes', 'Tracker lean C': 'yes', 'Bet Labs live systems': f'yes (tier C from 11/19; Bet Labs tiers from {labs_from[:10]})',
                'Soccer sharp A/B': f'yes (from {soc_from[:10]})', 'NBA sharp B': f'yes (from {nba_from[:10]})',
                'Tennis (serve dog)': f'paused from {ten_pause[:10]}' if ten_pause else 'yes', 'Props lane': 'yes', 'MMA lean C': 'yes',
                'Sharp flags, other sports (before the 11/10 paper switch)': 'no (paper)'}
    out = dict(bet_log_built=D['built'], bet_rows=len(R), trials=trials, lanes={k: dict(v, live_now=live_now.get(k, '?')) for k, v in sorted(LS.items())},
               rules={f'{k[0]} / {k[1]}': v for k, v in sorted(RS.items(), key=lambda x: (x[0][0], -x[1].get('n', 0)))})
    json.dump(out, open(outj, 'w'), indent=1, sort_keys=True)
    hdr = '| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |'
    lines = [f'Input: bet_log.json built {D["built"]}; {len(R)} rows the board called bets. Trials counted: {trials}.', '',
             hdr.format('Lane', 'Live now', 'n', 'Record', 'Units', 'ROI', 'ROI t', 'CLV pts (n)', 'CLV t', 'Verdict (deflated p)'), '|' + '---|' * 10]
    order = ['Tracker system A', 'Tracker system B', 'Tracker lean C', 'Bet Labs live systems', 'Soccer sharp A/B', 'NBA sharp B', 'Tennis (serve dog)', 'Props lane', 'MMA lean C']
    for k in order + sorted(set(LS) - set(order)):
        s = LS.get(k, dict(n=0, verdict='NO DATA'))
        if not s.get('n'): lines.append(hdr.format(k, live_now.get(k, '?'), 0, '', '', '', '', '', '', 'NO DATA')); continue
        lines.append(hdr.format(k, live_now.get(k, '?'), s['n'], s['record'], f"{s['units']:+.2f}", f"{s['roi']:+.1f}%", s['roi_t'], f"{s['clv']:+.2f} ({s['clv_n']})" if s['clv'] is not None else '',
                                s['clv_t'] if s['clv_t'] is not None else '', f"{s['verdict']} ({s['deflated_p']})"))
    lines.append(hdr.format('Expert tails', 'not in this repo', '', '', '', '', '', '', '', 'NOT TESTED HERE'))
    lines += ['', 'Rules inside the tracker, Bet Labs, props and MMA lanes:', '', hdr.format('Lane / rule', 'First-last', 'n', 'Record', 'Units', 'ROI', 'ROI t', 'CLV pts (n)', 'CLV t', 'Verdict'), '|' + '---|' * 10]
    for k, s in out['rules'].items():
        if not s.get('n'): continue
        lines.append(hdr.format(k, f"{s['first']} to {s['last']}", s['n'], s['record'], f"{s['units']:+.2f}", f"{s['roi']:+.1f}%", s['roi_t'],
                                f"{s['clv']:+.2f} ({s['clv_n']})" if s['clv'] is not None else '', s['clv_t'] if s['clv_t'] is not None else '', s['verdict']))
    open(outm, 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines[:17]))


if __name__ == '__main__':
    main()
