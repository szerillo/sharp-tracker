#!/usr/bin/env python3
"""Prop segment search (copy of prop_edge_1217/extract.py; adds home-team abbreviation + player team at the end of each row). Prop edge hunt, stage A (Dec 17): build one row per game / stat / player / line where Pinnacle hangs a two-way price at T-60 or at
the late look (T-15), with every book's prices at both looks, the graded box-score value and game context.
Usage: python3 -I extract.py <sharp-tracker repo> <datadir> <sport>   -> <datadir>/rows_<sport>.jsonl.gz"""
import sys, os, gzip, json, glob, datetime as dt
REPO, D, SP = sys.argv[1:4]
sys.path.insert(0, REPO); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # only change vs research/process/prop_seg_1217/extract2.py: gzread lives next to this file
from sharp.props_test import stat, nm
from gzread import lines

ZERO_NFL = {'player_rush_yds', 'player_rush_attempts', 'player_receptions', 'player_reception_yds', 'player_rush_tds', 'player_reception_tds', 'player_anytime_td'}
YESNO = {'player_double_double', 'player_anytime_td', 'player_goal_scorer_anytime', 'pitcher_record_a_win'}


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if len(s) > 17 else dt.datetime.fromisoformat(s.replace('Z', ':00+00:00'))
def season(st): d = ts(st); return d.year if d.month >= 7 else d.year - 1
def etday(st, plus=0): return (ts(st) - dt.timedelta(hours=5) + dt.timedelta(days=plus)).strftime('%Y-%m-%d')
def base(mk): return mk[:-len('_alternate')] if mk.endswith('_alternate') else mk


def value(sp, mk, p):
    g = lambda *ks: next((float(p[k]) for k in ks if k in p and str(p[k]).replace('.', '', 1).lstrip('-').isdigit()), None)
    if sp == 'nba':
        if mk == 'player_blocks_steals':
            b, s = g('blocks'), g('steals'); return None if None in (b, s) else b + s
        if mk == 'player_turnovers': return g('turnovers')
        if mk == 'player_double_double':
            v = [stat(sp, k, p) for k in ('player_points', 'player_rebounds', 'player_assists')] + [g('blocks'), g('steals')]
            return None if None in v[:3] else float(sum(1 for x in v if x is not None and x >= 10) >= 2)
    if sp == 'nhl':
        if mk in ('player_goals', 'player_goal_scorer_anytime'): return g('forwards.goals', 'defenses.goals')
    if sp == 'nfl':
        M = {'player_rush_tds': ('rushing.rushingTouchdowns',), 'player_reception_tds': ('receiving.receivingTouchdowns',),
             'player_tackles_assists': ('defensive.totalTackles',), 'player_sacks': ('defensive.sacks',)}
        if mk in M:
            x = g(*M[mk]); return 0.0 if x is None and p and mk in ZERO_NFL else x
    if sp == 'mlb':
        if mk == 'batter_total_bases':   # only the 0.5 line is gradeable (no doubles/triples in the ESPN box); caller drops other lines
            if 'atBats' not in p or 'fullInnings.partInnings' in p: return None
            return g('hits')
        if mk == 'pitcher_record_a_win': return None
    v = stat(sp, mk, p)
    if v is None and sp == 'nfl' and p and mk in ZERO_NFL: return 0.0   # Dec 17 fix: in the box but no rushing/receiving line = 0, not void
    return None if v is None else float(v)


# ---------- box scores ----------
BOX, TEAMDAY = {}, set()
for l in gzip.open(os.path.join(D, f'data_boxscores_{SP}.jsonl.gz'), 'rt'):
    try: b = json.loads(l)
    except Exception: continue
    day = etday(b['start']); b['_P'] = None; BOX.setdefault(day, []).append(b)
    TEAMDAY.add((b.get('home'), day)); TEAMDAY.add((b.get('away'), day))


def box_player(st, player):
    """Dec 17 review fix: only box games starting within 6h of this game's start (the same game); a player not in it = void."""
    n = nm(player); t0 = ts(st); hit = []
    for dd in (0, -1, 1):
        for b in BOX.get(etday(st, dd), []):
            if abs((ts(b['start']) - t0).total_seconds()) > 6 * 3600: continue
            if b['_P'] is None: b['_P'] = {nm(k): v for k, v in b['players'].items()}
            if n in b['_P']: hit.append((abs((ts(b['start']) - t0).total_seconds()), b))
    if not hit: return None, None
    hit.sort(key=lambda x: x[0]); b = hit[0][1]
    return b, b['_P'][n]


# ---------- game lines (Pinnacle at ~T-60 from pull 2) ----------
GL = {}
for f in glob.glob(os.path.join(D, f'data_archive_{SP}_p2_eu_{SP}_*.jsonl.gz')):
    best = {}
    for l in gzip.open(f, 'rt'):
        try: r = json.loads(l)
        except Exception: continue
        p = (r.get('books') or {}).get('pinnacle') or {}
        if 'sp' not in p and 'tot' not in p: continue
        mins = (ts(r['start']) - ts(r['t'])).total_seconds() / 60
        if mins < 50: continue          # nothing later than ~T-50 (no look-ahead past the T-60 bet time)
        k = r['id']
        if k not in best or mins < best[k][0]: best[k] = (mins, p.get('sp'), p.get('tot'), r['home'], r['away'], etday(r['start']))
    for k, (m, spd, tot, h, a, day) in best.items():
        GL[k] = (spd[0] if spd else None, tot[0] if tot else None); GL[(h, a, day)] = GL[k]


# ---------- quotes ----------
def quotes(d, snap_ts):
    """{(stat, player, line): {book: [over, under, alt, age_min]}}; Yes/No -> over/under 0.5"""
    Q = {}
    for b in d.get('bookmakers') or []:
        for m in b.get('markets') or []:
            mk = m['key']; st = base(mk); alt = 1 if mk.endswith('_alternate') else 0
            lu = m.get('last_update') or b.get('last_update')
            age = round((snap_ts - ts(lu)).total_seconds() / 60, 1) if lu else None
            for o in m.get('outcomes') or []:
                nmz = o.get('name')
                if st in YESNO or nmz in ('Yes', 'No'):
                    if nmz not in ('Yes', 'No'): continue
                    side, ln = (0 if nmz == 'Yes' else 1), 0.5
                else:
                    if o.get('point') is None or nmz not in ('Over', 'Under'): continue
                    side, ln = (0 if nmz == 'Over' else 1), float(o['point'])
                q = Q.setdefault((st, o.get('description'), ln), {})
                cur = q.get(b['key'])
                if cur is not None and cur[2] == 0 and alt == 1: continue      # prefer the main market at the same line
                if cur is None or (cur[2] == 1 and alt == 0): cur = [None, None, alt, age]; q[b['key']] = cur
                cur[side] = o['price']
    return Q


def pin_two_way(q): p = q.get('pinnacle'); return p is not None and p[0] and p[1]


def pack(Q, keep):
    return {f'{k[0]}|{k[1]}|{k[2]}': v for k, v in Q.items() if keep(k, v)}


LATE = {}
late_files = sorted(glob.glob(os.path.join(D, f'data_oddsapi_derivs_{SP}_props*.jsonl.gz')))
for f in late_files:
    for l in lines(f):
        try: d = json.loads(l)
        except Exception: continue
        if d.get('status') != 'ok' or not d.get('bookmakers'): continue
        Q = quotes(d, ts(d['snap']))
        P = pack(Q, lambda k, v: pin_two_way(v))
        if P:
            old = json.loads(LATE.get(d['game_id'], '{}')); P.update(old)      # first-seen snapshot wins
            LATE[d['game_id']] = json.dumps(P, separators=(',', ':'))
print('late games (derivs)', len(LATE), flush=True)

pfiles = sorted(glob.glob(os.path.join(D, f'data_archive_{SP}_p3_props_{SP}_*.jsonl.gz')) + glob.glob(os.path.join(D, f'data_archive_{SP}_p6_*.jsonl.gz')))
# pass 1: pull-3 'close' (extra / alternate markets at T-5) fills stats the derivs close lacks
for f in pfiles:
    for l in gzip.open(f, 'rt'):
        if '"snap":"close"' not in l: continue
        try: d = json.loads(l)
        except Exception: continue
        if d.get('status') != 'ok' or not d.get('bookmakers'): continue
        Q = quotes(d, ts(d.get('ts') or d['asked']))
        L = json.loads(LATE.get(d['game_id'], '{}'))
        for k, v in pack(Q, lambda k, v: pin_two_way(v)).items():
            if k not in L: L[k] = v
        LATE[d['game_id']] = json.dumps(L, separators=(',', ':'))
print('late games (+p3 close)', len(LATE), flush=True)

out = gzip.open(os.path.join(D, f'rows2_{SP}.jsonl.gz'), 'wt'); n = 0; seen = set()
for f in pfiles:
    for l in gzip.open(f, 'rt'):
        if '"snap":"t60"' not in l: continue
        try: d = json.loads(l)
        except Exception: continue
        if d.get('status') != 'ok': continue
        gid = d['game_id']
        if gid in seen: continue
        seen.add(gid)
        st0 = d['start']; Q60 = pack(quotes(d, ts(d.get('ts') or d['asked'])), lambda k, v: True)
        L = json.loads(LATE.get(gid, '{}'))
        keys = {k for k, v in Q60.items() if pin_two_way(v)} | set(L)
        gl = GL.get(gid) or GL.get((d['home'], d['away'], etday(st0))) or (None, None)
        for k in keys:
            stt, player, ln = k.split('|'); ln = float(ln)
            if SP == 'mlb' and stt == 'batter_total_bases' and ln != 0.5: continue
            bx, P = box_player(st0, player)
            v = value(SP, stt, P) if P is not None else None
            team = P.get('team') if P is not None else None
            home = None if bx is None or team is None else (1 if team == bx.get('home') else 0 if team == bx.get('away') else None)
            b2b = None if team is None else int((team, etday(bx['start'], -1)) in TEAMDAY)
            # T-60 book quotes at this line (only lines Pinnacle prices at either look are kept)
            out.write(json.dumps([gid, st0, season(st0), etday(st0), stt, player, ln, v, home, b2b, gl[0], gl[1], Q60.get(k, {}), L.get(k, {}), bx.get('home') if bx else None, team],
                                 separators=(',', ':')) + '\n'); n += 1
out.close(); print(SP, 'games', len(seen), 'rows', n)
