#!/usr/bin/env python3
"""Props search 12/10, step 3: calls, forward check, drivers, reconcile and the write-up (bar: docs/research/PROPS_SEARCH_PREREG_1210.md).

Reads <rows_dir>/rows_<sport>.pkl, <rows_dir>/props_search_cells.json and the control files written by props_search_score.py.
Writes data/research/props_search_1210.json and data/research/props_search_1210.md under <repo_root>.
Usage: python3 sharp/research/props_search_report.py <rows_dir> <repo_root> <data_commit>"""
import os, sys, json, math, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
from sharp.research import props_search_score as S

LANES = {'nhl_assists_gap': ('nhl', 'player_assists', 'both', 4), 'nba_points_under_gap': ('nba', 'player_points', 'under', 2),
         'nfl_pass_td_gap': ('nfl', 'player_pass_tds', 'both', 2)}
EARLY = ('T60', 'T180', 'T360')


def rows_for(D, timing, fair, mk, side, bs, thr, main_only=True, power=False):
    """Row-level arrays for one GAP cell (same selection as the scorer; main_only=False = every Pinnacle line, the live lanes' unit)."""
    T = D['tables'].get(timing)
    if T is None: return None
    d, f, ev = S.pick(T, bs)
    if power: ev = T['fairw'] * d - 1
    sel = (T['fair_src'] == S.FAIRS.index(fair)) & (T['extra'] == 0) & (ev >= thr / 100 - 1e-12)
    if main_only: sel &= T['main'] == 1
    if mk != 'ALL': sel &= T['mk'] == D['markets'].index(mk)
    if side != 'both': sel &= T['side'] == S.SIDES.index(side)
    out = dict(g=T['g'][sel], day=T['day'][sel], dec=d[sel], res=T['res'][sel], idx=np.nonzero(sel)[0])
    if 'close' in T: out['clv'] = T['close'][sel] - 1 / d[sel]
    return out


def stat(R, half, h, extra_mask=None):
    """n, ROI net / raw, clustered SE and CI for the rows of one half (h: 0 train, 1 test, 2 fresh)."""
    m = (half[R['g']] == h) & (R['res'] != 0.5)
    if extra_mask is not None: m &= extra_mask
    n = int(m.sum())
    if n == 0: return dict(n=0)
    pn = S.profit(R['res'][m], S.net_dec(R['dec'][m])); pr = S.profit(R['res'][m], R['dec'][m]); g = R['g'][m]
    r = pn.mean(); ug, inv = np.unique(g, return_inverse=True); G = len(ug)
    sg = np.bincount(inv, weights=pn - r); v = (sg ** 2).sum() / n ** 2 * (G / (G - 1) if G > 1 else 1); se = math.sqrt(v)
    mon = sorted({d[:7] for d in R['day'][m]})
    out = dict(n=n, games=G, roi=round(float(100 * r), 2), roi_raw=round(float(100 * pr.mean()), 2), se=round(100 * se, 2), t=round(float(r / se), 2) if se else 0.0,
               ci=[round(float(100 * (r - 1.96 * se)), 1), round(float(100 * (r + 1.96 * se)), 1)], months=len(mon), per_month=round(n / len(mon), 1),
               u_per_month=round(float(n / len(mon) * 0.25 * r), 2), first=str(min(R['day'][m])), last=str(max(R['day'][m])), avg_dec=round(float(R['dec'][m].mean()), 3))
    if 'clv' in R:
        c = R['clv'][m]; c = c[~np.isnan(c)]
        if len(c): out.update(clv=round(100 * float(c.mean()), 2), clv_n=int(len(c)), beat=round(100 * float((c > 0).mean()), 1))
    return out


def clv_for(cells_by, key):
    """Bar 5: the cell's own CLV (early cells) or the same cell at the nearest early timing held (T10 cells)."""
    fam, sp, tm, fair, mk, side, bs, lv = key
    if fam != 'gap': return None
    for t in ((tm,) if tm != 'T10' else EARLY):
        c = cells_by.get((fam, sp, t, fair, mk, side, bs, lv))
        if c and c.get('clv') and c['clv']['n'] >= 30: return dict(timing=t, **c['clv'])
    return None


def call(c, clv, controls_ok):
    te = c['test']
    if not (c['bar2'] and c['plateau']):
        return 'DEAD', ('test n under 100' if te['n'] < S.MIN_N else 'edge smaller than the exchange fee' if te['roi'] <= 0 < te['roi_raw'] else 'test ROI not above 0 net of fee' if not c['bar2'] else 'no plateau')
    corr = c['survivor']
    clv_ok = clv is not None and clv['mean'] > 0 and clv['beat'] > 0.5
    if corr and clv_ok and controls_ok: return 'PROMOTE LIVE', 'all bars pass'
    why = []
    if not c['bar1']: why.append('train fails')
    if not corr: why.append('fails the correction' if c['bar1'] else 'fails the correction')
    if clv is None: why.append('CLV n/a')
    elif not clv_ok: why.append('CLV not positive')
    if not controls_ok: why.append('control failed')
    return 'PAPER', ', '.join(dict.fromkeys(why)) or 'paper'


def drivers(DATA):
    """Splits of the base cells (EV >= 2%, best3, PIN, T10, per market x side). Own BH family on the test-span p."""
    out = []
    for sp, D in DATA.items():
        half, cut, _ = S.game_half(D); T = D['tables'].get('T10')
        if T is None: continue
        for mk in D['markets']:
            for side in ('over', 'under'):
                base = rows_for(D, 'T10', 'PIN', mk, side, 'best3', 2)
                alt = rows_for(D, 'T10', 'PIN', mk, side, 'best3', 2, main_only=False)
                if base is None or len(base['g']) < 200: continue
                i = base['idx']; x = lambda c: T[c][i]
                spread = x('own_tt') - x('opp_tt'); tt = x('own_tt'); ok = ~np.isnan(tt)
                q1, q2 = (np.quantile(tt[ok], [1 / 3, 2 / 3]) if ok.sum() > 30 else (np.nan, np.nan))
                role = 4 if sp in ('nba', 'wnba') else 2
                splits = {
                    'line move T60 to T10': {'with us (1+ pt)': x('move') >= 0.01, 'flat': np.abs(x('move')) < 0.01, 'against (1+ pt)': x('move') <= -0.01},
                    'role (last 3 vs prior 10 minutes)': {'up': x('mins_delta') >= role, 'flat': np.abs(x('mins_delta')) < role, 'down': x('mins_delta') <= -role},
                    'back-to-back': {'yes': x('b2b') == 1, 'no': x('b2b') == 0},
                    'own team total tercile': {'low': tt <= q1, 'mid': (tt > q1) & (tt <= q2), 'high': tt > q2},
                    'implied spread': {'favored': spread > 0, 'underdog': spread < 0},
                    'home / away': {'home': x('home') == 1, 'away': x('home') == 0},
                }
                for dname, lv in splits.items():
                    for lname, mask in lv.items():
                        tr, te = stat(base, half, 0, mask), stat(base, half, 1, mask)
                        out.append(dict(sport=sp, market=mk, side=side, driver=dname, level=lname, train=tr, test=te))
                am = T['main'][alt['idx']] == 0
                out.append(dict(sport=sp, market=mk, side=side, driver='alt lines', level='non-main Pinnacle line', train=stat(alt, half, 0, am), test=stat(alt, half, 1, am)))
                out.append(dict(sport=sp, market=mk, side=side, driver='alt lines', level='main line', train=stat(base, half, 0), test=stat(base, half, 1)))
    ps = [S.norm_sf(d['test']['t']) if d['test'].get('n', 0) >= S.MIN_N else 1.0 for d in out]
    q = S.bh_q(ps, len(ps)) if ps else []
    for d, p, qq in zip(out, ps, q):
        d['p'] = p; d['q'] = float(qq)
        d['pass'] = bool(d['train'].get('n', 0) >= S.MIN_N and d['train']['roi'] > 0 and d['test'].get('n', 0) >= S.MIN_N and d['test']['roi'] > 0 and qq <= S.BH_Q)
    return out


def reconcile(DATA, repo):
    """Replay sharp/props_paper_lanes.flag() on the same T-10 snapshots and compare row counts with the forward-check rows."""
    from sharp import props_paper_lanes as PL
    from sharp.gzlines import lines
    from sharp.props_test import nm
    import datetime as dt
    out = {}
    for lane, (sp, mk, side, thr) in LANES.items():
        D = DATA[sp]; graded = collections.Counter(); flagged = 0; seen = set()
        pidset = set(D['pids']) if 'pids' in D else None
        gset = set(D['gids'])
        mine = rows_for(D, 'T10', 'PIN', mk, side, 'best3', thr, main_only=False)
        for l in lines(os.path.join(repo, 'data', 'oddsapi', 'derivs', f'{sp}_props.jsonl.gz')):
            try: d = json.loads(l)
            except Exception: continue
            e = dict(id=d['game_id'], commence_time=d['start'], home_team=d.get('home'), away_team=d.get('away'), bookmakers=d.get('bookmakers'))
            for r in PL.flag(sp, e, dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc), seen):
                if r['lane'] != lane: continue
                flagged += 1
                if d['game_id'] in gset: graded['game has a box score'] += 1
        n_mine = int(len(mine['g']))
        out[lane] = dict(flag_rows_all_snapshots=flagged, flag_rows_in_games_with_box=graded['game has a box score'], search_rows=n_mine,
                         diff_pct=round(100 * (n_mine - graded['game has a box score']) / max(graded['game has a box score'], 1), 2),
                         note='search rows also drop players with no box line (did not play = void)')
    return out


def fmt(x, nd=1, pct=True):
    if x is None or (isinstance(x, float) and x != x): return 'n/a'
    return f"{x:+.{nd}f}{'%' if pct else ''}"


def main():
    rows_dir, repo, commit = sys.argv[1], sys.argv[2], sys.argv[3]
    DATA = S.load(rows_dir); J = json.load(open(os.path.join(rows_dir, 'props_search_cells.json')))
    cells = J['cells']
    for c in cells: c['key'] = tuple(c['key'])
    by = {c['key']: c for c in cells}
    ctrl = {}
    for m in ('N1', 'N2', 'N2b', 'N3'):
        f = os.path.join(rows_dir, f'props_search_control_{m}.json')
        if os.path.exists(f): ctrl[m] = json.load(open(f))
    real_surv = sum(1 for c in cells if c['family'] == 'discover' and c['survivor'])
    gate = lambda r: r['mean'] < 1 and (real_surv == 0 or real_surv > r['p95'])
    controls_ok = all(gate(ctrl[m]) for m in ('N1', 'N2') if m in ctrl) and 'N1' in ctrl and 'N2' in ctrl
    halves = {sp: S.game_half(D)[0] for sp, D in DATA.items()}
    # ---- ranked table + calls
    ranked = []
    for c in cells:
        clv = clv_for(by, c['key']); verdict, why = call(c, clv, controls_ok)
        c['clv_used'] = clv; c['call'] = verdict; c['why'] = why
        if c['bar2']: ranked.append(c)
    ranked.sort(key=lambda c: -c['test']['t'])
    def detail(c):
        fam, sp, tm, fair, mk, side, bs, lv = c['key']
        if fam != 'gap': return {}
        R = rows_for(DATA[sp], tm, fair, mk, side, bs, lv); h = halves[sp]
        out = dict(train=stat(R, h, 0), test=stat(R, h, 1), fresh=stat(R, h, 2))
        if fair == 'PIN':
            Rp = rows_for(DATA[sp], tm, fair, mk, side, bs, lv, power=True); out['test_power_fair'] = stat(Rp, h, 1)
        return out
    top = ranked[:60]
    for c in top: c['detail'] = detail(c)
    confirm = [c for c in cells if c['family'] == 'confirm']
    for c in confirm: c['detail'] = detail(c)
    # one line per sport x market x side x timing x fair for Sean: the best-t cell among those that are not DEAD
    groups = {}
    for c in ranked:
        if c['call'] == 'DEAD': continue
        k = (c['key'][0], c['key'][1], c['key'][2], c['key'][3], c['key'][4], c['key'][5])
        if k not in groups or c['test']['t'] > groups[k]['test']['t']: groups[k] = c
    cands = sorted(groups.values(), key=lambda c: (not c['bar1'], -c['test']['t']))
    for c in cands:
        if 'detail' not in c: c['detail'] = detail(c)
    # ---- forward check
    fwd = {}
    for lane, (sp, mk, side, thr) in LANES.items():
        D = DATA[sp]; h = halves[sp]
        R = rows_for(D, 'T10', 'PIN', mk, side, 'best3', thr, main_only=False)
        x = dict(rule=f'{sp} {mk} {side} EV>={thr}%, every Pinnacle line, best of FD/DK/Caesars', train=stat(R, h, 0), test=stat(R, h, 1), fresh=stat(R, h, 2),
                 main_line_cell={k: by.get(('gap', sp, 'T10', 'PIN', mk, side, 'best3', thr), {}).get(k) for k in ('train', 'test', 'fresh', 'p', 'plateau')})
        for t in EARLY:
            Re = rows_for(D, t, 'PIN', mk, side, 'best3', thr, main_only=False)
            if Re is not None and len(Re['g']): x[f'early_{t}'] = dict(test=stat(Re, h, 1), fresh=stat(Re, h, 2), train=stat(Re, h, 0))
        fwd[lane] = x
    rec = reconcile(DATA, repo)
    drv = drivers(DATA)
    cov = {sp: dict(cut=S.game_half(D)[1], fresh_from=S.FRESH_FROM[sp], games=len(D['gids']), rows={t: int(len(T['g'])) for t, T in D['tables'].items()},
                    last_day={t: str(max(T['day'])) for t, T in D['tables'].items()}, dropped=D['nb']) for sp, D in DATA.items()}
    slim = lambda c: {k: c.get(k) for k in ('key', 'family', 'train', 'test', 'fresh', 'p', 'q', 'bh', 'holm', 'bar1', 'bar2', 'plateau', 'survivor', 'clv', 'clv_used', 'call', 'why', 'detail')}
    OUT = dict(data_commit=commit, m=J['m'], cells_with_bets=J['cells_with_bets'], cells_test_n100=len(cells), real_discover_survivors=real_surv,
               controls=ctrl, controls_ok=controls_ok, coverage=cov, confirm=[slim(c) for c in confirm], ranked_top=[slim(c) for c in top],
               candidates=[slim(c) for c in cands], calls=dict(collections.Counter(c.get('call', 'DEAD') for c in cells)),
               forward=fwd, reconcile=rec, drivers=drv)
    os.makedirs(os.path.join(repo, 'data', 'research'), exist_ok=True)
    json.dump(OUT, open(os.path.join(repo, 'data', 'research', 'props_search_1210.json'), 'w'), separators=(',', ':'), default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    # ---- markdown
    L = []; A = L.append
    A('# Props search 12/10: results\n')
    A(f'Bar: docs/research/PROPS_SEARCH_PREREG_1210.md. Data snapshot: main `{commit}`. Research only. Rerun: see the bottom.\n')
    A(f'- Cells in the universe m = {J["m"]:,} (with at least one bet {J["cells_with_bets"]:,}; test n >= 100: {len(cells):,}).')
    A(f'- Discover-family survivors (bars 1-3, BH q <= 0.10): **{real_surv}**. Best test t among cells with n >= 100: {max(c["test"]["t"] for c in cells):.2f}.')
    for m_, r in ctrl.items():
        A(f'- Control {m_} ({r["runs"]} runs): survivors mean {r["mean"]:.2f}, 95th pct {r["p95"]:.0f}, max {r["max"]}; best test t mean {r["best_t_mean"]:.2f}, 95th pct {r["best_t_p95"]:.2f}.' + (' Not a gate.' if m_ in ('N3', 'N2b') else f' Gate {"PASS" if gate(r) else "FAIL"}.'))
    A(f'- Controls gate overall: {"PASS" if controls_ok else "FAIL (nothing can be promoted)"}.\n')
    A('## Confirm family (Holm across 4; T-10, Pinnacle fair, best of FD / DK / Caesars, main line)\n')
    A('| Lane | train n | train ROI net | test n | test ROI net | raw | 95% CI | p | Holm | plateau | CLV (timing) | fresh n | fresh ROI net | Call |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for c in sorted(confirm, key=lambda c: c['p']):
        d = c['detail']; te = d['test']; fr = d['fresh']; cl = c.get('clv_used')
        A(f"| {c['key'][1]} {c['key'][4]} {c['key'][5]} EV>={c['key'][7]}% | {d['train'].get('n', 0)} | {fmt(d['train'].get('roi'))} | {te.get('n', 0)} | {fmt(te.get('roi'))} | {fmt(te.get('roi_raw'))} | "
          f"{te.get('ci')} | {c['p']:.3f} | {'yes' if c['holm'] else 'no'} | {'yes' if c['plateau'] else 'no'} | "
          f"{(fmt(100 * cl['mean'], 2, False) + ' pts, beat ' + format(100 * cl['beat'], '.0f') + '%, n ' + str(cl['n']) + ' (' + cl['timing'] + ')') if cl else 'n/a'} | "
          f"{fr.get('n', 0)} | {fmt(fr.get('roi'))} | {c.get('call', 'DEAD')}: {c.get('why', '')} |")
    A('\n## Ranked table: top cells by test t (test n >= 100, test ROI net > 0)\n')
    A('| # | Sport | Market | Side | EV>= / gap | Book | Timing | Fair | train n | train ROI | test n | test ROI net | raw | 95% CI | t | CLV, beat | BH | Holm | Plateau | Months | Bets/mo | u/mo at 0.25u | Call |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for i, c in enumerate(top[:40], 1):
        fam, sp, tm, fair, mk, side, bs, lv = c['key']; te = c['test']; d = c.get('detail', {}).get('test', {}); cl = c.get('clv_used')
        ci = d.get('ci') or [round(100 * (te['roi'] - 1.96 * te['se']), 1), round(100 * (te['roi'] + 1.96 * te['se']), 1)]
        A(f"| {i} | {sp} | {mk.replace('player_', '').replace('pitcher_', 'P ').replace('batter_', 'B ')}{' (line gap)' if fam == 'linegap' else ''} | {side} | {lv} | {bs} | {tm} | {fair} | {c['train']['n']} | {fmt(100 * c['train']['roi'])} | {te['n']} | "
          f"{fmt(100 * te['roi'])} | {fmt(100 * te['roi_raw'])} | {ci} | {te['t']:.2f} | {(fmt(100 * cl['mean'], 2, False) + ', ' + format(100 * cl['beat'], '.0f') + '% (' + cl['timing'] + ')') if cl else 'n/a'} | "
          f"{'y' if c.get('bh') else 'n'} | {'y' if c.get('holm') else 'n'} | {'y' if c['plateau'] else 'n'} | {d.get('months', '')} | {d.get('per_month', '')} | {d.get('u_per_month', '')} | {c['call']} |")
    A('\n## Candidate list (best cell per sport x market x side x timing x fair that is not DEAD; cells whose train span also passes come first)\n')
    A('| Call | Cell | test n | test ROI net (raw) | 95% CI | train ROI | CLV | fresh n, ROI net | power-fair test ROI | Why |')
    A('|---|---|---|---|---|---|---|---|---|---|')
    for c in cands[:45]:
        fam, sp, tm, fair, mk, side, bs, lv = c['key']; d = c['detail']; te = d.get('test', {}); fr = d.get('fresh', {}); cl = c.get('clv_used'); pw = d.get('test_power_fair', {})
        A(f"| {c['call']} | {sp} {mk} {side} {'EV>=' + str(lv) + '%' if fam == 'gap' else 'line gap ' + str(lv)} {bs} {tm} {fair} | {c['test']['n']} | {fmt(100 * c['test']['roi'])} ({fmt(100 * c['test']['roi_raw'])}) | {te.get('ci', '')} | "
          f"{fmt(100 * c['train']['roi'])} (n {c['train']['n']}) | {(fmt(100 * cl['mean'], 2, False) + ' pts, ' + format(100 * cl['beat'], '.0f') + '%') if cl else 'n/a'} | {fr.get('n', 0)}, {fmt(fr.get('roi'))} | {fmt(pw.get('roi'))} (n {pw.get('n', 0)}) | {c['why']} |")
    A(f"\nCalls across all cells with test n >= 100: {dict(collections.Counter(c.get('call', 'DEAD') for c in cells))}.\n")
    A('## Forward check: the 3 lanes live from 12/10 (live rule unit: every Pinnacle line, best of FD / DK / Caesars, net of the Novig fee)\n')
    A('| Lane | Span | n | ROI net | raw | 95% CI | t | CLV | months | bets/mo |')
    A('|---|---|---|---|---|---|---|---|---|---|')
    for lane, x in fwd.items():
        for span in ('train', 'test', 'fresh'):
            s = x[span]
            A(f"| {lane} | {span} {s.get('first', '')}..{s.get('last', '')} | {s.get('n', 0)} | {fmt(s.get('roi'))} | {fmt(s.get('roi_raw'))} | {s.get('ci', '')} | {s.get('t', '')} | n/a at T-10 | {s.get('months', '')} | {s.get('per_month', '')} |")
        for t in EARLY:
            e = x.get(f'early_{t}')
            if e:
                for span in ('test', 'fresh'):
                    s = e[span]
                    if s.get('n'): A(f"| {lane} | same rule at {t}, {span} | {s['n']} | {fmt(s.get('roi'))} | {fmt(s.get('roi_raw'))} | {s.get('ci', '')} | {s.get('t', '')} | {fmt(s.get('clv'), 2, False)} pts, beat {s.get('beat', 'n/a')}%, n {s.get('clv_n', 0)} | {s.get('months', '')} | {s.get('per_month', '')} |")
    A('\nReconcile vs sharp/props_paper_lanes.flag() replayed on the same T-10 snapshots:\n')
    A('| Lane | flag() rows, all snapshots | flag() rows in games with a box score | search rows (graded) | diff |')
    A('|---|---|---|---|---|')
    for lane, r in rec.items(): A(f"| {lane} | {r['flag_rows_all_snapshots']} | {r['flag_rows_in_games_with_box']} | {r['search_rows']} | {r['diff_pct']}% |")
    A('\n## Drivers (base: EV >= 2%, best3, Pinnacle fair, T-10; own BH family)\n')
    npass = sum(1 for d in drv if d['pass'])
    A(f'{len(drv)} driver cells, {npass} pass bars 1-2 with BH q <= 0.10. Largest test-span gaps between levels (both levels test n >= 100):\n')
    gaps = []
    G = collections.defaultdict(list)
    for d in drv: G[(d['sport'], d['market'], d['side'], d['driver'])].append(d)
    for k, lv in G.items():
        ok = [d for d in lv if d['test'].get('n', 0) >= S.MIN_N]
        if len(ok) < 2: continue
        hi = max(ok, key=lambda d: d['test']['roi']); lo = min(ok, key=lambda d: d['test']['roi'])
        se = math.hypot(hi['test']['se'], lo['test']['se'])
        trd = (hi['train'].get('roi'), lo['train'].get('roi'))
        gaps.append((hi['test']['roi'] - lo['test']['roi'], (hi['test']['roi'] - lo['test']['roi']) / se if se else 0, k, hi, lo, trd))
    gaps.sort(key=lambda x: -x[1])
    A('| Sport | Market | Side | Driver | Best level (test n, ROI net) | Worst level (test n, ROI net) | Gap | z of gap | Same direction in train? |')
    A('|---|---|---|---|---|---|---|---|---|')
    for gap, z, k, hi, lo, trd in gaps[:20]:
        same = 'n/a' if None in trd else ('yes' if trd[0] > trd[1] else 'no')
        A(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {hi['level']} ({hi['test']['n']}, {fmt(hi['test']['roi'])}) | {lo['level']} ({lo['test']['n']}, {fmt(lo['test']['roi'])}) | {gap:.1f} pts | {z:.2f} | {same} |")
    A('\n## Rerun\n')
    A('```')
    A(f'git checkout {commit} -- data/oddsapi/derivs data/boxscores          # the data snapshot')
    A('for y in 2023 2024 2025 2026; do curl -sL -o /tmp/snaps/snap_counts_$y.csv https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_$y.csv; done')
    A('for s in nba nhl mlb wnba; do python3 sharp/research/props_search_build.py $s . /tmp/ps; done')
    A('python3 sharp/research/props_search_build.py nfl . /tmp/ps /tmp/snaps          # NFL: grade-or-void by snap counts (Sean 12/10)')
    A('python3 sharp/research/props_search_score.py /tmp/ps --count')
    A('python3 sharp/research/props_search_score.py /tmp/ps --out /tmp/ps')
    A('python3 sharp/research/props_search_score.py /tmp/ps --control N1 50 --out /tmp/ps      # also N2 20, N2b 20, N3 10')
    A(f'python3 sharp/research/props_search_report.py /tmp/ps . {commit}')
    A('```')
    A('\n## Coverage used\n')
    A('| Sport | train/test cut | fresh from | games | rows by timing | last day by timing |')
    A('|---|---|---|---|---|---|')
    for sp, c in cov.items(): A(f"| {sp} | {c['cut']} | {c['fresh_from']} | {c['games']} | {c['rows']} | {c['last_day']} |")
    open(os.path.join(repo, 'data', 'research', 'props_search_1210.md'), 'w').write('\n'.join(L) + '\n')
    print('wrote data/research/props_search_1210.{json,md}; survivors', real_surv, 'controls ok', controls_ok)


if __name__ == '__main__':
    main()
