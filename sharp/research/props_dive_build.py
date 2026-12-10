#!/usr/bin/env python3
"""Props deep dive 12/9, step 1: per-bet rows from the stored prop snapshots (bar: docs/research/PROPS_DIVE_PREREG_1209.md).

For every game x player x market x Pinnacle two-way line x side: Pinnacle proportional and power no-vig, every book's price at the same line,
the box-score result, the player's team, rest days and recent minutes, the team totals of the game. Books whose single main line differs from
Pinnacle's single main line also give line-gap rows. Earlier snapshots (T-60/T-180/T-360) give rows with the T-15 Pinnacle no-vig at the same
line as the close (CLV).

Usage: python3 sharp/research/props_dive_build.py <sport> [data_root] -> <data_root>/rows_<sport>.pkl
data_root holds derivs/<sport>_props*.jsonl.gz, derivs/<sport>_full.jsonl.gz and box/<sport>.jsonl.gz (copied out of the repo's data/)."""
import os, sys, json, re, pickle, collections, unicodedata, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
from sharp.props_test import stat, nm, fuzzy
from sharp.gzlines import _member_lines as lines

BOOKS = ('fanduel', 'draftkings', 'williamhill_us', 'betrivers', 'betmgm', 'bovada', 'betonlineag')
EARLY = {'nba': ('t60m', 't180m'), 'nhl': ('t60m',), 'nfl': ('t180m', 't360m'), 'mlb': ()}


def stat_x(sp, mk, p):
    """props_test.stat plus NHL anytime goal (forwards/defense goals; props_test never graded it)"""
    if sp == 'nhl' and mk == 'player_goal_scorer_anytime':
        for k in ('forwards.goals', 'defenses.goals'):
            if k in p:
                try: return float(p[k])
                except Exception: return None
        return None
    return stat(sp, mk, p)


def ts(t):
    t = t.replace('Z', '+00:00') if len(t) > 17 else t.replace('Z', ':00+00:00')
    return dt.datetime.fromisoformat(t)


def power_fair(po, pu):
    a, b = 1 / po, 1 / pu; lo, hi = 0.5, 3.0
    for _ in range(60):
        k = (lo + hi) / 2
        if a ** k + b ** k > 1: lo = k
        else: hi = k
    k = (lo + hi) / 2; return a ** k, b ** k


def minutes(sp, p):
    try:
        if sp == 'nba': return float(p.get('minutes') or 'x')
        if sp == 'nhl':
            t = p.get('forwards.timeOnIce') or p.get('defenses.timeOnIce') or p.get('goalies.timeOnIce')
            m, s = str(t).split(':'); return int(m) + int(s) / 60
    except Exception: return None
    return None


def load_box(sp, root):
    BOX = {}; BYDAY = collections.defaultdict(list); HIST = collections.defaultdict(list); TEAMDAYS = collections.defaultdict(set)
    for l in lines(os.path.join(root, 'box', f'{sp}.jsonl.gz')):
        try: d = json.loads(l)
        except Exception: continue
        eid = str(d['event_id']); st = ts(d['start'])
        B = {nm(k): dict(v, _name=k) for k, v in d['players'].items()}; B['_meta'] = dict(home=d.get('home'), away=d.get('away'), start=st)
        BOX[eid] = B; BYDAY[d['start'][:10]].append((eid, st))
        for k, v in d['players'].items():
            HIST[nm(k)].append((st, minutes(sp, v)))
            if v.get('team'): TEAMDAYS[v['team']].add((st - dt.timedelta(hours=10)).date())
    for k in HIST: HIST[k].sort()
    return BOX, BYDAY, HIST, TEAMDAYS


def find_box(d, BOX, BYDAY):
    st = ts(d['start']); best = None
    names = {nm(o.get('description')) for b in d.get('bookmakers') or [] for m in b['markets'] for o in m['outcomes'] if o.get('description')}
    for day in {(st + dt.timedelta(days=x)).date().isoformat() for x in (-1, 0, 1)}:
        for eid, bst in BYDAY.get(day, []):
            if abs((bst - st).total_seconds()) > 3600: continue
            hit = sum(1 for n in names if n in BOX[eid])
            if hit >= 3 and (best is None or hit > best[0]): best = (hit, eid)
    return best[1] if best else None


def quotes(d):
    Q = collections.defaultdict(lambda: collections.defaultdict(dict)); desc = {}
    for b in d.get('bookmakers') or []:
        for m in b['markets']:
            for o in m['outcomes']:
                if m['key'] == 'player_goal_scorer_anytime' and o['name'] in ('Yes', 'No'):
                    o = dict(o, name='Over' if o['name'] == 'Yes' else 'Under', point=0.5)
                if o.get('point') is None or o['name'] not in ('Over', 'Under'): continue
                k = (m['key'], nm(o.get('description'))); desc[k] = o.get('description')
                Q[k][b['key']][(o['name'].lower(), float(o['point']))] = o['price']
    return Q, desc


def two_way(B):
    return sorted({ln for (s, ln) in B if ('over', ln) in B and ('under', ln) in B})


def team_totals(sp, root):
    """game_id -> {team full name: median team-total line across books}"""
    out = {}; p = os.path.join(root, 'derivs', f'{sp}_full.jsonl.gz')
    if not os.path.exists(p): return out
    for l in lines(p):
        try: d = json.loads(l)
        except Exception: continue
        T = collections.defaultdict(list)
        for b in d.get('bookmakers') or []:
            for m in b['markets']:
                if m['key'] != 'team_totals': continue
                for o in m['outcomes']:
                    if o['name'] == 'Over' and o.get('point') is not None: T[o.get('description')].append(o['point'])
        if len(T) == 2: out[d['game_id']] = {k: sorted(v)[len(v) // 2] for k, v in T.items()}
    return out


def recent_role(sp, HIST, pl, st):
    h = [m for (t, m) in HIST.get(pl, []) if t < st - dt.timedelta(hours=6) and m is not None]
    if len(h) < 8: return None
    last3 = sum(h[-3:]) / 3; prior = sum(h[-13:-3]) / len(h[-13:-3])
    return round(last3 - prior, 2)


def main():
    sp = sys.argv[1]; root = sys.argv[2] if len(sys.argv) > 2 else '/tmp/propsdive/data'
    BOX, BYDAY, HIST, TEAMDAYS = load_box(sp, root); TT = team_totals(sp, root)
    rows = []; lg = []; closes = {}; nb = collections.Counter(); gamebox = {}
    for l in lines(os.path.join(root, 'derivs', f'{sp}_props.jsonl.gz')):
        try: d = json.loads(l)
        except Exception: continue
        eid = find_box(d, BOX, BYDAY)
        if not eid: nb['no box'] += 1; continue
        gamebox[d['game_id']] = eid
        box = BOX[eid]; st = ts(d['start']); mts = (st - ts(d['snap'])).total_seconds() / 60
        meta = box['_meta']; tt = TT.get(d['game_id'])
        Q, desc = quotes(d)
        for (mk, pl), books in Q.items():
            p = box.get(pl) or fuzzy({k: v for k, v in box.items() if k != '_meta'}, desc.get((mk, pl)))
            if p is None: nb['player not in box'] += 1; continue
            v = stat_x(sp, mk, p)
            if v is None: nb['no stat ' + mk] += 1; continue
            P = books.get('pinnacle')
            if not P: continue
            team = p.get('team'); home = team == meta['home']
            ctx = dict(team=team, home=home, mins_delta=recent_role(sp, HIST, nm(p['_name']), st),
                       b2b=((st - dt.timedelta(hours=10)).date() - dt.timedelta(days=1)) in TEAMDAYS.get(team, ()))
            if tt:
                own = tt.get(d['home'] if home else d['away']); opp = tt.get(d['away'] if home else d['home'])
                if own is not None and opp is not None: ctx.update(own_tt=own, opp_tt=opp)
            pls = two_way(P)
            if not pls: continue
            main_ln = min(pls, key=lambda ln: abs((1 / P[('over', ln)]) / (1 / P[('over', ln)] + 1 / P[('under', ln)]) - 0.5))
            for ln in pls:
                po, pu = P[('over', ln)], P[('under', ln)]; fo = (1 / po) / (1 / po + 1 / pu); wo, wu = power_fair(po, pu)
                closes[(d['game_id'], mk, pl, ln)] = fo
                for side, f, fw in (('over', fo, wo), ('under', 1 - fo, wu)):
                    res = 0.5 if v == ln else 1.0 if (v > ln) == (side == 'over') else 0.0
                    pr = {bk: books[bk].get((side, ln)) for bk in BOOKS if bk in books and books[bk].get((side, ln))}
                    if not pr: continue
                    rows.append(dict(gid=d['game_id'], start=d['start'], mts=round(mts, 1), mk=mk, pl=pl, ln=ln, side=side, main=ln == main_ln,
                                     npin=len(pls), fair=f, fairw=fw, pin=po if side == 'over' else pu, pr=pr, res=res, v=v, **ctx))
            if len(pls) == 1:
                ln0 = pls[0]
                for bk in BOOKS:
                    B = books.get(bk)
                    if not B: continue
                    bl = two_way(B)
                    if len(bl) != 1 or bl[0] == ln0: continue
                    side = 'over' if bl[0] < ln0 else 'under'; gap = abs(bl[0] - ln0)
                    res = 0.5 if v == bl[0] else 1.0 if (v > bl[0]) == (side == 'over') else 0.0
                    lg.append(dict(gid=d['game_id'], start=d['start'], mk=mk, pl=pl, bk=bk, side=side, gap=gap, price=B[(side, bl[0])], res=res))
    early = []
    for tag in EARLY[sp]:
        p_ = os.path.join(root, 'derivs', f'{sp}_props_{tag}.jsonl.gz')
        if not os.path.exists(p_): continue
        for l in lines(p_):
            try: d = json.loads(l)
            except Exception: continue
            eid = gamebox.get(d['game_id']) or find_box(d, BOX, BYDAY)
            if not eid: continue
            box = BOX[eid]; Q, desc = quotes(d)
            for (mk, pl), books in Q.items():
                p = box.get(pl) or fuzzy({k: v for k, v in box.items() if k != '_meta'}, desc.get((mk, pl)))
                if p is None: continue
                v = stat_x(sp, mk, p)
                if v is None: continue
                P = books.get('pinnacle')
                if not P: continue
                for ln in two_way(P):
                    po, pu = P[('over', ln)], P[('under', ln)]; fo = (1 / po) / (1 / po + 1 / pu)
                    cf = closes.get((d['game_id'], mk, pl, ln))
                    for side, f in (('over', fo), ('under', 1 - fo)):
                        res = 0.5 if v == ln else 1.0 if (v > ln) == (side == 'over') else 0.0
                        pr = {bk: books[bk].get((side, ln)) for bk in BOOKS if bk in books and books[bk].get((side, ln))}
                        if not pr: continue
                        early.append(dict(tag=tag, gid=d['game_id'], start=d['start'], mk=mk, pl=pl, ln=ln, side=side, fair=f, pr=pr, res=res,
                                          close=None if cf is None else (cf if side == 'over' else 1 - cf)))
    out = os.path.join(root, f'rows_{sp}.pkl')
    pickle.dump(dict(rows=rows, lg=lg, early=early, nb=dict(nb)), open(out, 'wb'))
    print(sp, 'rows', len(rows), 'line-gap', len(lg), 'early', len(early), 'early with close', sum(1 for e in early if e['close'] is not None), dict(nb))


if __name__ == '__main__':
    main()
