#!/usr/bin/env python3
"""Score the specs registered in docs/research/ANGLES_1212.md (commit 6e7e3133eb), nothing else.
  Spec 1: "sharp moved since open", PRIMARY span (games Oct 31 to Dec 11, 2026, New York dates). The CONFIRM span (games after
          6e7e3133eb through 2027-01-09) is scored by the same code with --span confirm once it has closed.
  Spec 3: the Novig paper-quoter go/no-go registered in docs/novig_quoter_prereg.md (11/12), games 11/13 to 11/26 (UTC dates), its three
          bars, exclusion rule and go/no-go; 11/27 to 12/10 reported separately; plus the one registered totals diagnostic.
Readings taken where the registered text left a choice are listed in READINGS and printed in the output.
Usage: python3 sharp/research/angles_score_1212.py <root> <out_dir> [--span primary|confirm]"""
import os, sys, json, gzip, glob, math, re, collections, datetime as dt, zoneinfo

ET = zoneinfo.ZoneInfo('America/New_York')
REG = '6e7e3133eb'
READINGS = [
    "Spec 1 'non-watch fire': rows whose cat or src contains 'watch' are out (this also drops 'sharp watch').",
    "Spec 1 thresholds follow the unit bet_log stores with the move: unit 'pts' (no-vig probability points, moneylines and the puck/run "
    "lines whose move bet_log measures in price) uses -1.0 / +1.0; line units (points, goals, runs) use -0.5 / +0.5.",
    "Spec 1 span: game start converted to New York time, dates 2026-10-31 through 2026-12-11 inclusive.",
    "Spec 1 standard errors: game-clustered (event_id) linearised SE of each ROI ratio and of the AGAINST minus (WITH + FLAT) difference, "
    "covariance between groups in the same game included. Pushes: 0 units, stake still counted at risk.",
    "Spec 3 bar 1 lower bound: the registered tool computes it from per-game means; the text says the bound of the contract-weighted edge. "
    "Both are computed and a group passes bar 1 only if both lower bounds are above 0 (stricter).",
    "Spec 3 bar 3: per game, settled P&L minus close-expected P&L over fills that have both a settled result and a close mark; pass if the "
    "mean over games is above -2 standard errors.",
    "Spec 3 dollars a day: expected-at-close dollars over the 14 calendar days of the test period.",
    "Spec 3 totals diagnostic: the registration names no window, so it is run on the test period and on 11/13 to 12/10; totals are flagged "
    "if either window flags (stricter for any pilot).",
]
HEADLINE = ('game spread', 'game total', 'team totals', 'period lines', 'game ml')


def T(s): return dt.datetime.fromisoformat((s if len(s) > 17 else s.replace('Z', ':00Z')).replace('Z', '+00:00'))
def r(x, d=2): return None if x is None else round(x, d)
def phi(z): return 0.5 * math.erfc(-z / math.sqrt(2))


# ---------------- Spec 1 ----------------
def flat(p, won):
    if p > 0.5: risk = p / (1 - p); u = 1.0 if won == 1 else -risk if won == 0 else 0.0
    else: risk = 1.0; u = (1 - p) / p if won == 1 else -1.0 if won == 0 else 0.0
    return u, risk


def group_of(m):
    pts, unit = m.get('pts'), m.get('unit')
    if pts is None: return None
    lo, hi = (-1.0, 1.0) if unit == 'pts' else (-0.5, 0.5)
    return 'AGAINST' if pts <= lo else 'WITH' if pts >= hi else 'FLAT'


def ratio_stats(rows):
    U = sum(x[1] for x in rows); K = sum(x[2] for x in rows)
    R = U / K if K else None
    g = collections.defaultdict(float)
    for gid, u, k in rows: g[gid] += (u - R * k) / K
    G = len(g); se = math.sqrt(G / (G - 1) * sum(v * v for v in g.values())) if G > 1 else None
    return R, se, G, g


def spec1(root, span):
    B = json.load(open(os.path.join(root, 'data', 'state', 'bet_log.json')))
    reg_t = dt.datetime(2026, 12, 12, 9, 33, 33, tzinfo=dt.timezone.utc)     # commit 6e7e3133eb, 2026-12-12 04:33:33 -0500
    def in_span(b):
        st = T(b['start'])
        if span == 'primary': return dt.date(2026, 10, 31) <= st.astimezone(ET).date() <= dt.date(2026, 12, 11)
        return st > reg_t and st.astimezone(ET).date() <= dt.date(2027, 1, 9)
    cnt = collections.Counter(); rows = collections.defaultdict(list); rec = collections.defaultdict(lambda: [0, 0, 0])
    for b in B['rows']:
        if 'watch' in (b.get('cat') or '') or 'watch' in (b.get('src') or ''): continue
        if not in_span(b): continue
        cnt['non-watch fires in span'] += 1
        if b.get('counted') is False or b.get('excluded'): cnt['not counted / excluded'] += 1; continue
        p = b.get('price')
        if b.get('won') not in (0, 1, 0.5) or not isinstance(p, (int, float)) or not 0 < p < 1: cnt['not graded'] += 1; continue
        m = b.get('move_at_flag') or {}
        gname = group_of(m) if m else None
        if gname is None: cnt['graded, no move_at_flag (reported, not tested)'] += 1; continue
        u, k = flat(p, b['won'])
        rows[gname].append((str(b.get('event_id') or (b['game'] + b['start'])), u, k))
        rec[gname][{1: 0, 0: 1, 0.5: 2}[b['won']]] += 1
        cnt[f'graded {gname}'] += 1
    out = dict(span=span, bet_log_built=B['built'], counts=dict(cnt), groups={})
    for gname in ('AGAINST', 'WITH', 'FLAT'):
        R, se, G, _ = ratio_stats(rows[gname]) if rows[gname] else (None, None, 0, None)
        w, l, pu = rec[gname]
        out['groups'][gname] = dict(n=len(rows[gname]), games=G, w=w, l=l, p=pu, units=r(sum(x[1] for x in rows[gname]), 2), roi=r(100 * R) if R is not None else None,
                                    ci95=[r(100 * (R - 1.96 * se)), r(100 * (R + 1.96 * se))] if se else None)
    A = rows['AGAINST']; O = rows['WITH'] + rows['FLAT']
    Ra, _, _, ga = ratio_stats(A); Ro, seo, Go, go = ratio_stats(O)
    out['groups']['WITH + FLAT'] = dict(n=len(O), games=Go, units=r(sum(x[1] for x in O), 2), roi=r(100 * Ro), ci95=[r(100 * (Ro - 1.96 * seo)), r(100 * (Ro + 1.96 * seo))])
    z = collections.defaultdict(float)
    for k, v in ga.items(): z[k] += v
    for k, v in go.items(): z[k] -= v
    G = len(z); se_d = math.sqrt(G / (G - 1) * sum(v * v for v in z.values())); D = Ra - Ro
    pval = phi(D / se_d)
    bars = [('AGAINST ROI minus (WITH + FLAT) ROI <= -5 pts', f'{100 * D:+.2f} pts', 100 * D <= -5),
            ('one-sided p < 0.05 (game-clustered)', f'p = {pval:.4f}', pval < 0.05),
            ('AGAINST ROI < 0', f'{100 * Ra:+.2f}%', Ra < 0),
            ('AGAINST n >= 300', f'n = {len(A)}', len(A) >= 300)]
    out['difference'] = dict(pts=r(100 * D), se=r(100 * se_d), ci95=[r(100 * (D - 1.96 * se_d)), r(100 * (D + 1.96 * se_d))], p_one_sided=round(pval, 4), games=G)
    out['bars'] = [dict(bar=a, value=v, passed=bool(c)) for a, v, c in bars]
    out['span_result'] = 'PASS' if all(c for _, _, c in bars) else 'FAIL'
    return out


# ---------------- Spec 3 ----------------
def load_quoter(root):
    F = [json.loads(l) for l in open(os.path.join(root, 'data', 'state', 'novig_quoter_fills.jsonl'))]
    Q = []
    for f in sorted(glob.glob(os.path.join(root, 'data', 'novig', 'quoter', '*.jsonl.gz'))):
        for l in gzip.open(f, 'rt'): Q.append(json.loads(l))
    return F, Q


def lb90_weighted(rows):
    """contract-weighted close edge and its game-clustered (linearised) 90% lower bound"""
    xs = [(x['event'], x['e_close'] * x['c'], x['c']) for x in rows if x.get('e_close') is not None]
    R, se, G, _ = ratio_stats(xs)
    return R, (R - 1.645 * se) if se else None


def lb90_gamemeans(rows):
    g = collections.defaultdict(lambda: [0.0, 0.0])
    for x in rows:
        if x.get('e_close') is not None: g[x['event']][0] += x['e_close'] * x['c']; g[x['event']][1] += x['c']
    ms = [a / b for a, b in g.values() if b > 0]
    if len(ms) < 2: return None
    mu = sum(ms) / len(ms); sd = math.sqrt(sum((v - mu) ** 2 for v in ms) / (len(ms) - 1))
    return mu - 1.645 * sd / math.sqrt(len(ms))


def settled_gap(rows):
    g = collections.defaultdict(float); n = 0
    for x in rows:
        if x.get('won') is None or x.get('e_close') is None: continue
        g[x['event']] += (x['won'] - x['b']) * x['c'] - x['e_close'] * x['c']; n += 1
    v = list(g.values())
    if len(v) < 2: return None
    mu = sum(v) / len(v); se = math.sqrt(sum((a - mu) ** 2 for a in v) / (len(v) - 1)) / math.sqrt(len(v))
    return dict(games=len(v), fills=n, mean=r(mu), se=r(se), t=r(mu / se) if se else None, passed=bool(mu > -2 * se))


def wmean(rows, f):
    xs = [(x[f], x['c']) for x in rows if x.get(f) is not None]; c = sum(b for _, b in xs)
    return sum(a * b for a, b in xs) / c if c else None


def group_eval(rows, qrows, ndays):
    games = {x['event'] for x in rows}
    ce, lbw = lb90_weighted(rows) if rows else (None, None); lbg = lb90_gamemeans(rows); nr = wmean(rows, 'e_next'); sg = settled_gap(rows)
    sides = {q['key'] for q in qrows}; sides_f = {x['key'] for x in rows} & sides
    exp_close = sum(x['e_close'] * x['c'] for x in rows if x.get('e_close') is not None)
    st = [x for x in rows if x.get('won') is not None]
    pnl = sum((x['won'] - x['b']) * x['c'] for x in st); risk = sum(x['risk'] for x in st)
    d = dict(fills=len(rows), games=len(games), dollars_filled=round(sum(x['risk'] for x in rows)), close_edge_c=r(100 * ce) if ce is not None else None,
             close_lb90_weighted_c=r(100 * lbw) if lbw is not None else None, close_lb90_gamemeans_c=r(100 * lbg) if lbg is not None else None,
             next_reading_c=r(100 * nr) if nr is not None else None, settled_vs_close=sg, settled_pnl=r(pnl), settled_roi=r(100 * pnl / risk) if risk else None,
             expected_at_close=r(exp_close), usd_day_at_close=r(exp_close / ndays), sides_quoted=len(sides), sides_filled=len(sides_f),
             side_fill_rate=r(len(sides_f) / len(sides), 3) if sides else None)
    d['enough'] = len(rows) >= 150 and len(games) >= 40
    b1 = ce is not None and 100 * ce >= 0.40 and lbw is not None and lbw > 0 and lbg is not None and lbg > 0
    b2 = nr is not None and 100 * nr >= 0.0
    b3 = bool(sg and sg['passed'])
    d['bars'] = dict(bar1_close_edge=b1, bar2_next_reading=b2, bar3_settled_vs_close=b3)
    d['excluded_flag'] = bool((nr is not None and 100 * nr < -0.25) or (ce is not None and ce < 0))
    d['result'] = 'EXCLUDED' if d['excluded_flag'] else 'INSUFFICIENT' if not d['enough'] else 'PASS' if (b1 and b2 and b3) else 'FAIL'
    return d


def totals_diag(rows):
    by = collections.defaultdict(list)
    for x in rows:
        if x['group'] == 'game total': by[x['sport']].append(x)
    out = {sp: settled_gap(v) for sp, v in sorted(by.items())}
    flagged = [sp for sp, v in out.items() if v and v['t'] is not None and v['t'] < -2]
    return dict(by_sport=out, sports_under_minus_2se=flagged, totals_close_invalid=len(flagged) >= 2)


def spec3(root):
    F, Q = load_quoter(root)
    def window(d0, d1):
        f = [x for x in F if d0 <= x['start'][:10] <= d1]; q = [x for x in Q if d0 <= x['start'][:10] <= d1]
        nd = (dt.date.fromisoformat(d1) - dt.date.fromisoformat(d0)).days + 1
        G = {g: group_eval([x for x in f if x['group'] == g], [x for x in q if x['group'] == g], nd) for g in HEADLINE}
        props = group_eval([x for x in f if x['group'] == 'player props'], [x for x in q if x['group'] == 'player props'], nd)
        passing = [g for g in HEADLINE if G[g]['result'] == 'PASS']
        pf = [x for x in f if x['group'] in passing]; pq = [x for x in q if x['group'] in passing]
        pooled = group_eval(pf, pq, nd) if pf else None
        go = [('at least 2 groups pass', f'{len(passing)} pass: {passing}', len(passing) >= 2)]
        if pooled:
            go += [('pooled close edge >= 0.40c with 90% lower bound > 0', f"{pooled['close_edge_c']}c, LB {pooled['close_lb90_weighted_c']}c / {pooled['close_lb90_gamemeans_c']}c",
                    bool(pooled['close_edge_c'] >= 0.40 and pooled['close_lb90_weighted_c'] > 0 and pooled['close_lb90_gamemeans_c'] > 0)),
                   ('pooled >= $10 a day expected at the close', f"${pooled['usd_day_at_close']}/day", pooled['usd_day_at_close'] >= 10),
                   ('side fill rate >= 10% in the passing groups', f"{pooled['side_fill_rate']}", pooled['side_fill_rate'] is not None and pooled['side_fill_rate'] >= 0.10)]
        return dict(first=d0, last=d1, days=nd, fills=len(f), quotes=len(q), groups=G, player_props_reported=props, passing=passing, pooled=pooled,
                    go_checks=[dict(check=a, value=v, passed=bool(c)) for a, v, c in go],
                    decision='GO' if all(c for _, _, c in go) and len(go) == 4 else 'NO-GO', totals_diagnostic=totals_diag(f))
    test = window('2026-11-13', '2026-11-26'); later = window('2026-11-27', '2026-12-10')
    full = dict(totals_diagnostic=totals_diag([x for x in F if '2026-11-13' <= x['start'][:10] <= '2026-12-10']))
    flag = test['totals_diagnostic']['totals_close_invalid'] or full['totals_diagnostic']['totals_close_invalid']
    return dict(test_period=test, second_window_reported_only=later, totals_diag_11_13_to_12_10=full, totals_keep_out_of_pilot=flag)


def md(o):
    L = ['# Angles 12/12: registered specs scored', '', f'Registration: `{REG}` (docs/research/ANGLES_1212.md). Readings where the text left a choice:', '']
    L += [f'- {x}' for x in READINGS]
    s = o['spec1']; L += ['', f"## Spec 1: sharp moved since open, {s['span']} span (bet_log built {s['bet_log_built']})", '',
                          '| Group | n | Games | W-L-P | Units | ROI at our price | 95% CI |', '|---|---|---|---|---|---|---|']
    for g, v in s['groups'].items():
        L.append(f"| {g} | {v['n']} | {v['games']} | {v.get('w', '')}-{v.get('l', '')}-{v.get('p', '')} | {v['units']:+.2f}u | {v['roi']:+.2f}% | {v['ci95'][0]:+.2f} to {v['ci95'][1]:+.2f} |"
                 if 'w' in v else f"| {g} | {v['n']} | {v['games']} |  | {v['units']:+.2f}u | {v['roi']:+.2f}% | {v['ci95'][0]:+.2f} to {v['ci95'][1]:+.2f} |")
    d = s['difference']
    L += ['', f"AGAINST minus (WITH + FLAT): {d['pts']:+.2f} pts (SE {d['se']}, 95% CI {d['ci95'][0]:+.2f} to {d['ci95'][1]:+.2f}, one-sided p {d['p_one_sided']}, {d['games']} games).", '',
          '| Registered bar | Value | Result |', '|---|---|---|'] + [f"| {b['bar']} | {b['value']} | {'PASS' if b['passed'] else 'FAIL'} |" for b in s['bars']]
    L += ['', f"**{s['span']} span: {s['span_result']}.** The registered pass needs both spans; the confirm span (games after the registration through 2027-01-09) stays open.",
          '', 'Rows: ' + ', '.join(f'{k} {v}' for k, v in s['counts'].items()) + '.']
    t = o['spec3']
    for name, w in (('Spec 3: Novig paper quoter, registered test period', t['test_period']), ('Second window, reported only (not part of the decision)', t['second_window_reported_only'])):
        L += ['', f"## {name}: games {w['first']} to {w['last']} ({w['fills']} fills, {w['quotes']} quotes)", '',
              '| Group | Fills | Games | Close edge | 90% LB (weighted / game means) | Next reading | Settled minus close-expected per game (t) | Settled ROI | $/day at close | Side fill | Bar 1 | Bar 2 | Bar 3 | Result |',
              '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
        for g in list(HEADLINE) + ['player props (reported)']:
            v = w['groups'][g] if g in w['groups'] else w['player_props_reported']; sv = v['settled_vs_close'] or {}
            bb = v['bars']; pf = lambda x: 'PASS' if x else 'FAIL'
            L.append(f"| {g} | {v['fills']} | {v['games']} | {v['close_edge_c']}c | {v['close_lb90_weighted_c']} / {v['close_lb90_gamemeans_c']}c | {v['next_reading_c']}c | "
                     f"${sv.get('mean')} (t {sv.get('t')}) | {v['settled_roi']}% | ${v['usd_day_at_close']} | {v['side_fill_rate']} | {pf(bb['bar1_close_edge'])} | {pf(bb['bar2_next_reading'])} | {pf(bb['bar3_settled_vs_close'])} | {v['result'] if g in w['groups'] else 'not tested'} |")
        L += ['', '| Go / no-go check | Value | Result |', '|---|---|---|'] + [f"| {c['check']} | {c['value']} | {'PASS' if c['passed'] else 'FAIL'} |" for c in w['go_checks']]
        L += ['', f"**Decision: {w['decision']}.**" if name.startswith('Spec 3') else f"(Second window would read: {w['decision']}.)"]
        td = w['totals_diagnostic']; L += ['', 'Totals diagnostic (game totals, settled minus close-expected per game, by sport):', '',
                                           '| Sport | Games | Fills | Mean per game | SE | t |', '|---|---|---|---|---|---|']
        L += [f"| {sp} | {v['games']} | {v['fills']} | ${v['mean']} | {v['se']} | {v['t']} |" for sp, v in td['by_sport'].items() if v]
        L += ['', f"Sports under -2 SE: {td['sports_under_minus_2se'] or 'none'}. Two or more flags the total close: {'FLAGGED' if td['totals_close_invalid'] else 'not flagged'}."]
    td = t['totals_diag_11_13_to_12_10']['totals_diagnostic']
    L += ['', '## Totals diagnostic, 11/13 to 12/10', '', '| Sport | Games | Fills | Mean per game | SE | t |', '|---|---|---|---|---|---|']
    L += [f"| {sp} | {v['games']} | {v['fills']} | ${v['mean']} | {v['se']} | {v['t']} |" for sp, v in td['by_sport'].items() if v]
    L += ['', f"Sports under -2 SE: {td['sports_under_minus_2se'] or 'none'}. Keep game totals out of any pilot: {'YES' if t['totals_keep_out_of_pilot'] else 'no'}.", '']
    return '\n'.join(L)


def main():
    root, outd = sys.argv[1], sys.argv[2]
    span = sys.argv[sys.argv.index('--span') + 1] if '--span' in sys.argv else 'primary'
    o = dict(registration=REG, readings=READINGS, spec1=spec1(root, span), spec3=spec3(root))
    os.makedirs(outd, exist_ok=True)
    json.dump(o, open(os.path.join(outd, f'angles_score_1212_{span}.json'), 'w'), indent=1, sort_keys=True)
    open(os.path.join(outd, f'angles_score_1212_{span}.md'), 'w').write(md(o))
    print(o['spec1']['span_result'], o['spec3']['test_period']['decision'], 'totals out:', o['spec3']['totals_keep_out_of_pilot'])


if __name__ == '__main__':
    main()
