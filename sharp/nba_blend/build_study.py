#!/usr/bin/env python3
"""NBA model (Dec 23) step 1: build one row per game x player x stat at T-60 with FD/Caesars/DK/Pinnacle prices, the graded result
and pre-game features computed only from box games dated before the game's ET date. Pre-reg: PLAN.md (commit 6195e56).
Usage: python3 -I build.py <datadir>  -> <datadir>/rows.jsonl.gz"""
import sys, os, gzip, json, glob, re, unicodedata, bisect, datetime as dt, collections
D = sys.argv[1]
MK = {'player_points': 'pts', 'player_rebounds': 'reb', 'player_assists': 'ast', 'player_threes': 'tpm', 'player_points_rebounds_assists': 'pra'}
STATS = ['pts', 'reb', 'ast', 'tpm', 'pra']
HL = (10, 20, 40)
BOOKS = ('fanduel', 'williamhill_us', 'draftkings', 'pinnacle')


def nm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return re.sub(r'[^a-z]', '', s)
def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if len(s) > 17 else dt.datetime.fromisoformat(s.replace('Z', ':00+00:00'))
def etday(s): return (ts(s) - dt.timedelta(hours=5)).date()
def season(s): d = ts(s); return d.year if d.month >= 7 else d.year - 1
def num(x):
    try: return float(x)
    except Exception: return None


# ---------- box scores ----------
GAMES = {}      # eid -> dict(start, day, home, away, P={nm: rec})
for l in gzip.open(os.path.join(D, 'data_boxscores_nba.jsonl.gz'), 'rt'):
    try: b = json.loads(l)
    except Exception: continue
    P = {}
    for name, p in (b.get('players') or {}).items():
        m = num(p.get('minutes'))
        pts, reb, ast = num(p.get('points')), num(p.get('rebounds')), num(p.get('assists'))
        tp = str(p.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', ''))
        tpm = num(tp.split('-')[0]) if '-' in tp else None
        rec = dict(team=p.get('team'), min=m or 0.0, pts=pts, reb=reb, ast=ast, tpm=tpm)
        rec['pra'] = None if None in (pts, reb, ast) else pts + reb + ast
        P[nm(name)] = rec
    GAMES[b['event_id']] = dict(start=b['start'], day=etday(b['start']), home=b.get('home'), away=b.get('away'), P=P)
print('box games', len(GAMES), flush=True)
# Run 2 fix B3: drop preseason/exhibition box games (before each season's first props T-60 date, or a team code never seen in a
# props-mapped game). Pre-scan props for dates + team names only.
FIRST = {}
for f in sorted(glob.glob(os.path.join(D, 'data_archive_nba_p3_props_nba_*.jsonl.gz'))):
    for l in gzip.open(f, 'rt'):
        if '"snap":"t60"' not in l: continue
        try: d = json.loads(l)
        except Exception: continue
        if d.get('status') != 'ok': continue
        sz = season(d['start']); dd = etday(d['start'])
        if sz not in FIRST or dd < FIRST[sz]: FIRST[sz] = dd
_cnt = collections.Counter(t for g in GAMES.values() for t in (g['home'], g['away']))
NBA = {t for t, c in _cnt.items() if c >= 150}
_n0 = len(GAMES)
GAMES = {e: g for e, g in GAMES.items() if g['home'] in NBA and g['away'] in NBA and season(g['start']) in FIRST and g['day'] >= FIRST[season(g['start'])]}
print('B3: kept box games', len(GAMES), 'of', _n0, 'teams', len(NBA), flush=True)

PH = collections.defaultdict(list)     # player -> [(day, eid, team, min, pts, reb, ast, tpm, pra)]
TG = collections.defaultdict(list)     # team -> [(day, eid, team_min, allowed{stat}, players{nm: min})]
TEAMDAY = set()
BYDAY = collections.defaultdict(list)
for eid, g in GAMES.items():
    BYDAY[g['day']].append(eid)
    for side, opp in ((g['home'], g['away']), (g['away'], g['home'])):
        TEAMDAY.add((side, g['day']))
        mine = {k: r for k, r in g['P'].items() if r['team'] == side}
        theirs = [r for r in g['P'].values() if r['team'] == opp]
        allowed = {s: sum((r[s] or 0) for r in theirs if r['min'] > 0) for s in STATS}
        tmin = sum(r['min'] for r in mine.values())
        TG[side].append((g['day'], eid, tmin, allowed, {k: r['min'] for k, r in mine.items() if r['min'] > 0}))
    for k, r in g['P'].items():
        if r['min'] > 0 and None not in (r['pts'], r['reb'], r['ast'], r['tpm']):
            PH[k].append((g['day'], eid, r['team'], r['min'], r['pts'], r['reb'], r['ast'], r['tpm'], r['pra']))
for v in PH.values(): v.sort()
for v in TG.values(): v.sort(key=lambda x: (x[0], x[1]))
PHD = {k: [x[0] for x in v] for k, v in PH.items()}
TGD = {k: [x[0] for x in v] for k, v in TG.items()}

# league per-minute rate over the prior 365 days, and per-240 team allowed rate
ALLD = sorted(BYDAY)
cum = []; acc = {s: 0.0 for s in STATS}; accm = 0.0
for d in ALLD:
    for eid in BYDAY[d]:
        for r in GAMES[eid]['P'].values():
            if r['min'] > 0 and r['pra'] is not None and r['tpm'] is not None:
                accm += r['min']
                for s in STATS: acc[s] += r[s]
    cum.append((d, dict(acc), accm))
def league(day):
    i = bisect.bisect_left(ALLD, day) - 1
    if i < 0: return None
    j = bisect.bisect_left(ALLD, day - dt.timedelta(days=365)) - 1
    a, am = cum[i][1], cum[i][2]
    b, bm = (cum[j][1], cum[j][2]) if j >= 0 else ({s: 0.0 for s in STATS}, 0.0)
    if am - bm < 1000: return None
    return {s: (a[s] - b[s]) / (am - bm) for s in STATS}


# ---------- Pinnacle game lines, last look >= 50 min before tip ----------
GL = {}
for f in glob.glob(os.path.join(D, 'data_archive_nba_p2_eu_nba_*.jsonl.gz')):
    for l in gzip.open(f, 'rt'):
        try: r = json.loads(l)
        except Exception: continue
        p = (r.get('books') or {}).get('pinnacle') or {}
        if 'sp' not in p and 'tot' not in p: continue
        mins = (ts(r['start']) - ts(r['t'])).total_seconds() / 60
        GL.setdefault(r['id'], []).append((ts(r['t']), p['sp'][0] if p.get('sp') else None, p['tot'][0] if p.get('tot') else None))
print('game lines', len(GL), flush=True)


# ---------- props at T-60 ----------
def two_way(o, u): return o is not None and u is not None and o > 1 and u > 1
PG = []      # (gid, start, snap_ts, presence set, {(stat, player_nm, line): {book: [o, u]}}, raw names)
for f in sorted(glob.glob(os.path.join(D, 'data_archive_nba_p3_props_nba_*.jsonl.gz'))):
    seen = set()
    for l in gzip.open(f, 'rt'):
        if '"snap":"t60"' not in l: continue
        try: d = json.loads(l)
        except Exception: continue
        if d.get('status') != 'ok' or d['game_id'] in seen: continue
        seen.add(d['game_id'])
        snap = d.get('ts') or d['asked']
        pres, Q, names = set(), {}, {}
        for b in d.get('bookmakers') or []:
            for m in b.get('markets') or []:
                for o in m.get('outcomes') or []:
                    pn = nm(o.get('description')); pres.add(pn); names[pn] = o.get('description')
                    if b['key'] not in BOOKS or m['key'] not in MK or o.get('point') is None or o.get('name') not in ('Over', 'Under'): continue
                    q = Q.setdefault((MK[m['key']], pn, float(o['point'])), {}).setdefault(b['key'], [None, None])
                    q[0 if o['name'] == 'Over' else 1] = o['price']
        PG.append((d['game_id'], d['start'], snap, pres, Q, names))
print('prop games t60', len(PG), flush=True)

# map prop game -> box event (games starting within 6h with the largest player overlap)
G2E = {}
for gid, st0, snap, pres, Q, names in PG:
    t0 = ts(st0); best = (0, None)
    for dd in (-1, 0, 1):
        for eid in BYDAY.get(etday(st0) + dt.timedelta(days=dd), []):
            g = GAMES[eid]
            if abs((ts(g['start']) - t0).total_seconds()) > 6 * 3600: continue
            ov = len(pres & set(g['P']))
            if ov > best[0]: best = (ov, eid)
    if best[0] >= 3: G2E[gid] = best[1]


def toks(raw):
    t = unicodedata.normalize('NFKD', raw or '').encode('ascii', 'ignore').decode().lower().replace('.', '')
    return [x for x in re.split(r'[\s]+', t) if x and x not in ('jr', 'sr', 'ii', 'iii', 'iv')]
def resolve(names, box):
    """Run 2 fix B1: map prop normalized names to box keys of the same game: exact; else unique last name + first initial;
    else unique last name."""
    bt = {k: toks(v) for k, v in box.items()}
    M = {}
    for pn, raw in names.items():
        if pn in box: M[pn] = pn; continue
        t = toks(raw)
        if len(t) < 2: continue
        last = re.sub(r'[^a-z]', '', t[-1]); ini = t[0][0]
        c1 = [k for k, b in bt.items() if b and re.sub(r'[^a-z]', '', b[-1]) == last and b[0][0] == ini]
        c2 = [k for k, b in bt.items() if b and re.sub(r'[^a-z]', '', b[-1]) == last]
        if len(c1) == 1: M[pn] = c1[0]
        elif len(c2) == 1: M[pn] = c2[0]
    return M
RAWBOX = {}
for l in gzip.open(os.path.join(D, 'data_boxscores_nba.jsonl.gz'), 'rt'):
    try: b = json.loads(l)
    except Exception: continue
    if b['event_id'] in GAMES: RAWBOX[b['event_id']] = {nm(k): k for k in (b.get('players') or {})}
NMAP, ALIASED = {}, collections.Counter()
for i, (gid, st0, snap, pres, Q, names) in enumerate(PG):
    if gid not in G2E: continue
    M = resolve(names, RAWBOX[G2E[gid]]); NMAP[gid] = M
    ALIASED.update(names[k] + ' -> ' + RAWBOX[G2E[gid]][v] for k, v in M.items() if k != v)
    PG[i] = (gid, st0, snap, {M.get(x, x) for x in pres}, {(k[0], M.get(k[1], k[1]), k[2]): v for k, v in Q.items()}, {M.get(k, k): v for k, v in names.items()})
print('B1 aliases used', len(ALIASED), ALIASED.most_common(25), flush=True)
E2PRES = {G2E[g[0]]: g[3] for g in PG if g[0] in G2E}
E2PTS = {G2E[g[0]]: {k[1] for k in g[4] if k[0] == 'pts'} | {nm(n) for n in []} for g in PG if g[0] in G2E}
print('mapped', len(G2E), flush=True)


def pfair(o, u):
    """power no-vig over prob from decimal prices"""
    qo, qu = 1 / o, 1 / u; lo, hi = 0.5, 3.0
    for _ in range(60):
        k = (lo + hi) / 2
        if qo ** k + qu ** k > 1: lo = k
        else: hi = k
    return qo ** k


def player_feats(pn, day, team):
    H = PH.get(pn, []); i = bisect.bisect_left(PHD.get(pn, []), day); prior = H[:i]
    f = dict(ngames=len(prior))
    if not prior: return f
    mins = [x[3] for x in prior]
    w = [0.5 ** (j / 4) for j in range(len(mins))]; rm = list(reversed(mins))
    f['ewm_min'] = sum(a * b for a, b in zip(w, rm)) / sum(w)
    f['avg20'] = sum(rm[:20]) / len(rm[:20])
    f['last_day'] = str(prior[-1][0])
    for h in HL:
        ww = [0.5 ** (j / h) for j in range(len(prior))]; rp = list(reversed(prior))
        f[f'wm{h}'] = sum(a * x[3] for a, x in zip(ww, rp))
        for si, s in enumerate(STATS):
            f[f'ws{h}_{s}'] = sum(a * x[4 + si] for a, x in zip(ww, rp))
    # returning: missed the team's previous game
    T = TG.get(team, []); j = bisect.bisect_left(TGD.get(team, []), day)
    f['returning'] = int(j > 0 and pn not in T[j - 1][4])
    return f


def team_feats(team, opp, day, eid, lg):
    f = {}
    T = TG.get(team, []); j = bisect.bisect_left(TGD.get(team, []), day); last10 = T[max(0, j - 10):j]
    # rotation: top 8 by minutes per team game over the last 10 team games
    tot = collections.Counter(); played = collections.Counter(); ptsprop = collections.Counter()
    for (d0, e0, tm, al, pl) in last10:
        P0 = E2PTS.get(e0)
        for k, m in pl.items():
            tot[k] += m; played[k] += 1
            if P0 is not None and k in P0: ptsprop[k] += 1
    rot = [k for k, _ in sorted(((k, tot[k] / max(1, len(last10))) for k in tot), key=lambda x: -x[1])[:8]]
    pres = E2PRES.get(eid, set())
    team_now = [k for k in rot if k in pres]
    f['rot'] = rot; f['rot_mpg'] = {k: tot[k] / played[k] for k in rot}
    f['regular'] = [k for k in rot if played[k] and ptsprop[k] / played[k] >= 0.7]
    f['pres_ok'] = len(team_now) >= 3
    # opponent factor inputs: last 20 opponent games, allowed per 240
    O = TG.get(opp, []); jo = bisect.bisect_left(TGD.get(opp, []), day); last20 = O[max(0, jo - 20):jo]
    f['opp_g'] = len(last20); f['opp_min'] = sum(x[2] for x in last20)
    for s in STATS: f[f'opp_{s}'] = sum(x[3][s] for x in last20)
    f['b2b'] = int((team, day - dt.timedelta(days=1)) in TEAMDAY)
    return f


out = gzip.open(os.path.join(D, 'rows.jsonl.gz'), 'wt'); n = 0; cnt = collections.Counter()
TF = {}
for gid, st0, snap, pres, Q, names in PG:
    cnt['games'] += 1
    if gid not in G2E: cnt['game_unmapped'] += 1; continue
    eid = G2E[gid]; g = GAMES[eid]; day = g['day']
    tip = min(ts(st0), ts(g['start']))                          # Run 2 fix B2: real tip
    if ts(snap) >= tip - dt.timedelta(minutes=15): cnt['snap_late_dropped'] += 1; continue
    assert ts(snap) < tip, (gid, snap, st0)
    lg = league(day)
    if lg is None: cnt['no_league'] += 1; continue
    looks = [x for x in GL.get(gid, []) if (tip - x[0]).total_seconds() >= 50 * 60]   # B4: vs real tip
    sp_l = [x for x in looks if x[1] is not None]; to_l = [x for x in looks if x[2] is not None]
    spread_home = max(sp_l)[1] if sp_l else None; total = max(to_l)[2] if to_l else None
    # group quotes by (stat, player)
    byp = collections.defaultdict(dict)
    for (s, pn, ln), bq in Q.items(): byp[(s, pn)][ln] = bq
    for (s, pn), lines in byp.items():
        cands = []
        for ln, bq in lines.items():
            fs = [pfair(*bq[b]) for b in ('fanduel', 'williamhill_us') if b in bq and two_way(*bq[b])]
            if fs: cands.append((abs(sum(fs) / len(fs) - 0.5), ln, sum(fs) / len(fs)))
        if not cands: cnt['no_fdcz_two_way'] += 1; continue
        cands.sort(); _, ln, fair = cands[0]; bq = lines[ln]
        rec = g['P'].get(pn)
        if rec is None or rec['min'] <= 0 or rec[s] is None: cnt['void'] += 1; continue
        team = rec['team']; opp = g['away'] if team == g['home'] else g['home'] if team == g['away'] else None
        if opp is None: cnt['no_team'] += 1; continue
        pf = player_feats(pn, day, team)
        if pf['ngames'] == 0: cnt['no_history'] += 1; continue
        if (team, eid) not in TF: TF[(team, eid)] = team_feats(team, opp, day, eid, lg)
        tf = TF[(team, eid)]
        mates_out = 0.0
        if tf['pres_ok']:
            mates_out = sum(tf['rot_mpg'][k] for k in tf['regular'] if k != pn and k not in pres)
        sp = None if spread_home is None else (spread_home if team == g['home'] else -spread_home)
        fd, cz, dk, pin = (bq.get(b) for b in BOOKS)
        def best(side, books):
            ps = [x[side] for x in books if x and x[side] and x[side] > 1]
            return max(ps) if ps else None
        row = dict(gid=gid, eid=eid, day=str(day), season=season(st0), stat=s, player=names.get(pn, pn), pn=pn, line=ln, team=team, opp=opp,
                   home=int(team == g['home']), y=rec[s], min=rec['min'],
                   fair=fair, pin=pfair(*pin) if pin and two_way(*pin) else None,
                   bo=best(0, [fd, cz]), bu=best(1, [fd, cz]), bo_dk=best(0, [fd, cz, dk]), bu_dk=best(1, [fd, cz, dk]),
                   spread=sp, total=total, b2b=tf['b2b'], mates_out=mates_out, lg=lg[s], lg_all=lg,
                   opp_g=tf['opp_g'], opp_min=tf['opp_min'], opp_s=tf[f'opp_{s}'], **{k: v for k, v in pf.items() if not k.startswith('ws') or k.endswith('_' + s)})
        assert row['last_day'] < str(day)
        out.write(json.dumps(row, separators=(',', ':')) + '\n'); n += 1; cnt['rows'] += 1; cnt[f'rows_{row["season"]}'] += 1
out.close()
print(dict(cnt))
