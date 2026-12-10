#!/usr/bin/env python3
"""Props search 12/10, step 1: per-bet rows as numpy arrays (bar: docs/research/PROPS_SEARCH_PREREG_1210.md). Data prep only: no scoring.

For every snapshot file of a sport (T-10 and the early ones) and every game x player x market:
  PIN rows   every Pinnacle two-way line x side: Pinnacle proportional + power no-vig, FD / DK / Caesars price at the same line, result.
             main = the line whose no-vig is nearest 50% (the search unit); the other lines are alt rows (driver 3, forward check).
  CONS rows  player x market with no Pinnacle two-way quote: the modal two-way line across US books; fair per bet book = median
             proportional no-vig of the OTHER US books at that line (at least 2).
  LG rows    T-10 only: a book's single two-way line differs from Pinnacle's single two-way line; the side the gap favours.
Every row carries null_over = the books' own median no-vig for the OVER at that line (control N1), pin_over (N3), a prop id (one random
draw per game x player x market in the controls), the T-10 Pinnacle close for early rows (CLV) and the driver context.
Non-US books are never read for a fair or a price. Usage: python3 sharp/research/props_search_build.py <sport> <repo_root> <out_dir>"""
import os, sys, json, pickle, collections, statistics, datetime as dt
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
from sharp.props_test import nm, fuzzy
from sharp.gzlines import lines
from sharp.research.props_dive_build import stat_x, ts, power_fair, load_box, find_box, team_totals, recent_role

BET = ('fanduel', 'draftkings', 'williamhill_us')
NOT_US = ('pinnacle', 'bovada', 'betonlineag')          # never used for a consensus fair or a price
TIMINGS = {'T10': ('props',), 'T60': ('props_t60m', 'props_core_t60m'), 'T180': ('props_t180m',), 'T360': ('props_t360m',)}
EXTRA = ('props_extra',)                                 # alternates / never-pulled markets, T-10
TORD = ('T10', 'T60', 'T180', 'T360')


def stat_y(sp, mk, p):
    return stat_x(sp, mk, p)


SNAP_TEAM = {'LAR': 'LA', 'WSH': 'WAS'}          # ESPN box abbreviation -> nflverse
SNAP_TEAM_INV = {v: k for k, v in SNAP_TEAM.items()}


def load_snaps(snap_dir, BOX):
    """Sean's 12/10 rule for NFL props with no box-score line: nflverse snap counts decide. -> {box event_id: {nm(player): team}} for every
    player with at least one snap (offense + defense + special teams). A box game missing from the map has no snap coverage.
    Games are matched on season + away + home; a regular-season and a playoff meeting of the same pair are paired in date / week order."""
    import csv, glob
    G = collections.defaultdict(dict); order = {}
    for f in sorted(glob.glob(os.path.join(snap_dir, 'snap_counts_*.csv'))):
        for r in csv.DictReader(open(f)):
            if float(r['offense_snaps'] or 0) + float(r['defense_snaps'] or 0) + float(r['st_snaps'] or 0) <= 0: continue
            se, wk, aw, ho = r['game_id'].split('_')
            G[(int(se), aw, ho, int(wk))][nm(r['player'])] = r['team']; order[(int(se), aw, ho, int(wk))] = int(wk)
    by = collections.defaultdict(list)
    for (se, aw, ho, wk) in G: by[(se, aw, ho)].append(wk)
    boxes = collections.defaultdict(list)
    for eid, B in BOX.items():
        m = B['_meta']; st = m['start']; se = st.year if st.month >= 8 else st.year - 1
        boxes[(se, SNAP_TEAM.get(m['away'], m['away']), SNAP_TEAM.get(m['home'], m['home']))].append((st, eid))
    out = {}
    for k, L in boxes.items():
        for (st, eid), wk in zip(sorted(L), sorted(by.get(k, []))): out[eid] = G[(k[0], k[1], k[2], wk)]
    return out


NFL_ZERO = ('player_pass_yds', 'player_pass_tds', 'player_pass_interceptions', 'player_pass_completions', 'player_pass_attempts', 'player_rush_yds',
            'player_rush_attempts', 'player_receptions', 'player_reception_yds', 'player_anytime_td', 'player_rush_reception_yds', 'player_pass_rush_yds')


def quotes(d):
    """(market, player) -> book -> {(side, line): price}; yes/no markets become over/under 0.5"""
    Q = collections.defaultdict(lambda: collections.defaultdict(dict)); desc = {}
    for b in d.get('bookmakers') or []:
        for m in b.get('markets') or []:
            for o in m.get('outcomes') or []:
                name, pt = o.get('name'), o.get('point')
                if name in ('Yes', 'No') and pt is None: name, pt = ('Over' if name == 'Yes' else 'Under'), 0.5
                if pt is None or name not in ('Over', 'Under') or not o.get('price') or o['price'] <= 1: continue
                k = (m['key'], nm(o.get('description'))); desc[k] = o.get('description')
                Q[k][b['key']][(name.lower(), float(pt))] = float(o['price'])
    return Q, desc


def two_way(B): return sorted({ln for (s, ln) in B if s == 'over' and ('under', ln) in B})
def nv(B, ln): a, b = 1 / B[('over', ln)], 1 / B[('under', ln)]; return a / (a + b)


def us_over(books, ln, skip=None):
    """median proportional no-vig OVER prob across US books quoting both sides at ln (optionally leaving one book out)"""
    v = [nv(B, ln) for bk, B in books.items() if bk not in NOT_US and bk != skip and ('over', ln) in B and ('under', ln) in B]
    return v


def main():
    sp, root, out = sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
    snap_dir = sys.argv[4] if len(sys.argv) > 4 else None          # NFL only: grade-or-void by snap counts (Sean 12/10)
    D = os.path.join(root, 'data', 'oddsapi', 'derivs')
    # props_dive_build helpers read <root>/box/<sp>.jsonl.gz and <root>/derivs/..: give them a shim root
    shim = os.path.join(out, '_shim'); os.makedirs(shim, exist_ok=True)
    for a, b in (('box', os.path.join(root, 'data', 'boxscores')), ('derivs', D)):
        if not os.path.exists(os.path.join(shim, a)): os.symlink(b, os.path.join(shim, a))
    BOX, BYDAY, HIST, TEAMDAYS = load_box(sp, shim); TT = team_totals(sp, shim)
    SNAPS = load_snaps(snap_dir, BOX) if (snap_dir and sp == 'nfl') else None
    G = {}; PID = {}; MK = {}
    def idx(tab, k):
        if k not in tab: tab[k] = len(tab)
        return tab[k]
    R = collections.defaultdict(list); LG = collections.defaultdict(list); nb = collections.Counter()
    closes = {}; f60 = {}; seen = set(); gamebox = {}; files = {}; mkts_in = collections.defaultdict(set)

    def read(timing, tag, extra=False):
        p_ = os.path.join(D, f'{sp}_{tag}.jsonl.gz')
        if not os.path.exists(p_): return
        n = 0
        for l in lines(p_):
            try: d = json.loads(l)
            except Exception: continue
            n += 1
            Q, desc = quotes(d)
            for (mk, pl) in Q: mkts_in[timing].add(mk)
            eid = gamebox.get(d['game_id']) or find_box(d, BOX, BYDAY)
            if not eid: nb[f'{timing} game without a box score'] += 1; continue
            gamebox[d['game_id']] = eid
            box = BOX[eid]; st = ts(d['start']); meta = box['_meta']; tt = TT.get(d['game_id'])
            g = idx(G, d['game_id']); day = d['start'][:10]
            for (mk, pl), books in Q.items():
                p = box.get(pl) or fuzzy({k: v for k, v in box.items() if k != '_meta'}, desc.get((mk, pl)))
                if SNAPS is None:
                    if p is None: nb[f'{timing} player not in box (void)'] += 1; continue
                    v = stat_y(sp, mk, p)
                    if v is None: nb[f'{timing} no stat: {mk}'] += 1; continue
                else:
                    # snap rule: 0 snaps = void; any snap = grade, and a missing stat line means 0 for that stat
                    sg = SNAPS.get(eid); team = None if sg is None else sg.get(pl)
                    if p is None:
                        if sg is None: nb[f'{timing} player not in box, game has no snap data (void)'] += 1; continue
                        if team is None: nb[f'{timing} player not in box, 0 snaps (void)'] += 1; continue
                        if mk not in NFL_ZERO: nb[f'{timing} no stat: {mk}'] += 1; continue
                        p = dict(_name=desc.get((mk, pl)) or pl, team=SNAP_TEAM_INV.get(team, team)); v = 0.0
                        nb[f'{timing} MOVED void -> graded 0 (snaps, no box line): {mk}'] += 1
                    else:
                        v = stat_y(sp, mk, p)
                        if v is None:
                            if mk not in NFL_ZERO: nb[f'{timing} no stat: {mk}'] += 1; continue
                            if sg is None: nb[f'{timing} no stat, game has no snap data (void): {mk}'] += 1; continue
                            v = 0.0; nb[f'{timing} MOVED void -> graded 0 ({"snaps" if team else "box line, not in snap file"}, no stat line): {mk}'] += 1
                pid = idx(PID, (d['game_id'], pl, mk)); m = idx(MK, mk)
                team = p.get('team'); home = team == meta['home']
                md = recent_role(sp, HIST, nm(p['_name']), st)
                b2b = ((st - dt.timedelta(hours=10)).date() - dt.timedelta(days=1)) in TEAMDAYS.get(team, ())
                own = opp = np.nan
                if tt:
                    o1 = tt.get(d['home'] if home else d['away']); o2 = tt.get(d['away'] if home else d['home'])
                    if o1 is not None and o2 is not None: own, opp = o1, o2
                ctx = (np.nan if md is None else md, float(b2b), own, opp, float(home))
                P = books.get('pinnacle'); pls = two_way(P) if P else []
                if pls:
                    main_ln = min(pls, key=lambda ln: abs(nv(P, ln) - 0.5))
                    for ln in pls:
                        key = (timing, d['game_id'], mk, pl, ln)
                        if key in seen: nb[f'{timing} duplicate snapshot row'] += 1; continue
                        seen.add(key)
                        po, pu = P[('over', ln)], P[('under', ln)]; fo = nv(P, ln); wo, wu = power_fair(po, pu)
                        if timing == 'T10': closes[(d['game_id'], mk, pl, ln)] = fo
                        if timing == 'T60': f60[(d['game_id'], mk, pl, ln)] = fo
                        uo = us_over(books, ln); null_over = statistics.median(uo) if uo else np.nan
                        for s, side in enumerate(('over', 'under')):
                            pr = [books.get(bk, {}).get((side, ln), np.nan) for bk in BET]
                            if all(x != x for x in pr): continue
                            f = fo if s == 0 else 1 - fo
                            res = 0.5 if v == ln else 1.0 if (v > ln) == (s == 0) else 0.0
                            R[timing].append((0, g, day, m, s, ln, pr[0], pr[1], pr[2], f, f, f, wo if s == 0 else wu, res, null_over, fo, pid,
                                              float(ln == main_ln), float(extra)) + ctx)
                    if timing == 'T10' and len(pls) == 1 and not extra:
                        ln0 = pls[0]
                        for b_i, bk in enumerate(BET):
                            B = books.get(bk)
                            if not B: continue
                            bl = two_way(B)
                            if len(bl) != 1 or bl[0] == ln0: continue
                            s = 0 if bl[0] < ln0 else 1
                            res = 0.5 if v == bl[0] else 1.0 if (v > bl[0]) == (s == 0) else 0.0
                            LG['T10'].append((g, day, m, s, b_i, abs(bl[0] - ln0), B[(('over', 'under')[s], bl[0])], res, nv(B, bl[0]), pid, bl[0]))
                elif not extra:
                    # CONS: no Pinnacle two-way for this player x market. Modal two-way line across US books.
                    cnt = collections.Counter(ln for bk, B in books.items() if bk not in NOT_US for ln in two_way(B))
                    if not cnt: continue
                    top = max(cnt.values()); ln = sorted(k for k, c in cnt.items() if c == top)[0]
                    key = (timing, d['game_id'], mk, pl, 'cons')
                    if key in seen: continue
                    seen.add(key)
                    uo = us_over(books, ln); null_over = statistics.median(uo) if uo else np.nan
                    fb = []
                    for bk in BET:
                        o = us_over(books, ln, skip=bk); fb.append(statistics.median(o) if len(o) >= 2 else np.nan)
                    for s, side in enumerate(('over', 'under')):
                        pr = [books.get(bk, {}).get((side, ln), np.nan) for bk in BET]
                        fr = [x if s == 0 else 1 - x for x in fb]
                        if all((a != a) or (b != b) for a, b in zip(pr, fr)): continue
                        res = 0.5 if v == ln else 1.0 if (v > ln) == (s == 0) else 0.0
                        R[timing].append((1, g, day, m, s, ln, pr[0], pr[1], pr[2], fr[0], fr[1], fr[2], np.nan, res, null_over, np.nan, pid, 1.0, 0.0) + ctx)
        files[tag] = n

    for timing in TORD:
        for tag in TIMINGS[timing]: read(timing, tag)
    for tag in EXTRA: read('T10', tag, extra=True)
    inv = lambda tab: [k for k, _ in sorted(tab.items(), key=lambda x: x[1])]
    gids = inv(G); pids = inv(PID)
    cols = ('fair_src', 'g', 'day', 'mk', 'side', 'ln', 'p_fd', 'p_dk', 'p_cz', 'f_fd', 'f_dk', 'f_cz', 'fairw', 'res', 'null_over', 'pin_over', 'pid',
            'main', 'extra', 'mins_delta', 'b2b', 'own_tt', 'opp_tt', 'home')
    OUT = dict(sport=sp, gids=gids, markets=inv(MK), nb=dict(nb), files=files, mkts_in={k: sorted(v) for k, v in mkts_in.items()}, tables={}, lg=None)
    for timing, rows in R.items():
        T = {}
        for i, c in enumerate(cols):
            col = [r[i] for r in rows]
            T[c] = np.array(col) if c == 'day' else np.array(col, dtype=np.int32 if c in ('fair_src', 'g', 'mk', 'side', 'pid') else np.float64)
        key = [(gids[r[1]], OUT['markets'][r[3]], pids[r[16]][1], r[5]) for r in rows]
        if timing != 'T10':
            c = [closes.get(k, np.nan) for k in key]
            T['close'] = np.where(T['side'] == 0, np.array(c), 1 - np.array(c))
        else:
            c = np.array([f60.get(k, np.nan) for k in key])
            f10 = T['pin_over']; T['move'] = np.where(T['side'] == 0, f10 - c, c - f10)        # Pinnacle fair change T-60 -> T-10 for our side
        OUT['tables'][timing] = T
    if LG['T10']:
        lc = ('g', 'day', 'mk', 'side', 'book', 'gap', 'price', 'res', 'null_over', 'pid', 'ln')
        OUT['lg'] = {c: (np.array([r[i] for r in LG['T10']]) if c == 'day' else
                         np.array([r[i] for r in LG['T10']], dtype=np.int32 if c in ('g', 'mk', 'side', 'book', 'pid') else np.float64)) for i, c in enumerate(lc)}
    os.makedirs(out, exist_ok=True)
    pickle.dump(OUT, open(os.path.join(out, f'rows_{sp}.pkl'), 'wb'), protocol=4)
    print(sp, {t: len(r) for t, r in R.items()}, 'lg', len(LG['T10']), 'games', len(G), 'files', files)
    for k, v in sorted(nb.items()): print('   ', k, v)


if __name__ == '__main__':
    main()
