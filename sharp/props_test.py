#!/usr/bin/env python3
"""Player props, first pass (Sean 11/5-6: "props too"). One pregame snapshot per game (10 minutes before the start, every book) from
data/oddsapi/derivs/<sport>_props.jsonl.gz, graded on ESPN box scores (data/boxscores/<sport>.jsonl.gz).
  A. Over / under at Pinnacle's own price, per market (is there a standing under or over lean?).
  B. Soft books vs Pinnacle at the same line: a book price 2%+ better than Pinnacle's no-vig fair.
  C. Line gaps: a book's line differs from Pinnacle's on the same player and market; bet the side the gap favours at that book.
  D. Off the main line: Pinnacle's no-vig on a line vs the book's alternate price.
Players who did not play (no box line) are void. Writes data/research/props_<sport>.json. Usage: python3 sharp/props_test.py nba [path]
12/17 (Sean, PROPS_FOLLOWUPS_2026-12-17): num() reads negative numbers ('-1' rushing yards was None), and an NFL player who is in the box
score but has no line for a stat category recorded 0 in it (ESPN lists only the categories a player recorded), so those rows grade as 0
instead of void. This also grades the LIVE props rows (props_live / props_paper_lanes import stat())."""
import os, sys, json, re, sqlite3, collections, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT)
from sharp.gzlines import lines
NICE = dict(pinnacle='Pinnacle', draftkings='DK', fanduel='FD', williamhill_us='Caesars', betrivers='BetRivers', betonlineag='BetOnline', lowvig='LowVig', circasports='Circa', bovada='Bovada', betmgm='BetMGM')


_NUM = re.compile(r'\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*(?:$|[-/])')      # a number, then the end or a '-' / '/' separator


def num(v):
    """First number in an ESPN box cell: '12' -> 12.0, '-1' -> -1.0 (12/17: was None), '3-7' (made-attempted) -> 3.0, '-2-5' -> -2.0,
    '16/26' -> 16.0, '+13' -> 13.0, '.938' -> 0.938; '', '--', '17:15' (time on ice), None -> None (the same as before 12/17 apart
    from negatives)."""
    if v is None or isinstance(v, bool): return None
    if isinstance(v, (int, float)): return float(v)
    m = _NUM.match(str(v))
    return float(m.group(1)) if m else None


def nfl_played(p):
    """12/17: an NFL box line exists only for players who recorded something; any category stat means the player was in the game."""
    return any('.' in k for k in p)


OFF_TD_KEYS = ('rushing.rushingTouchdowns', 'receiving.receivingTouchdowns')
RET_TD_KEYS = ('kickReturns.kickReturnTouchdowns', 'puntReturns.puntReturnTouchdowns', 'interceptions.interceptionTouchdowns')
DEF_TD_KEY = 'defensive.defensiveTouchdowns'


def nfl_tds(p):
    """Anytime-TD count: rushing + receiving + every non-offensive TD (kick/punt return, interception, fumble/defensive), which books pay
    Yes on; passing TDs do not count. ESPN's defensive-touchdowns cell already includes return TDs (review r2, 12/17: 34 players, e.g.
    Xavier Gipson 2023-09-11 punt return = defensive 1 + punt return 1), so non-offensive = max(defensive, kick + punt + interception).
    A player in the box with none of these cells has 0; None when the player has no category line at all (did not play)."""
    g = lambda k: num(p[k]) if k in p else None
    off = [x for x in (g(k) for k in OFF_TD_KEYS) if x is not None]
    ret = [x for x in (g(k) for k in RET_TD_KEYS) if x is not None]; dfn = g(DEF_TD_KEY)
    if not off and not ret and dfn is None:
        # review r3 (12/17): ESPN's box can miss a fumble-return TD (9 team-games 2023-26 with more extra-point tries than box TDs), so a
        # player with only a defensive / kicking line and no TD cell stays void (as before 12/17) instead of grading as no TD.
        return 0.0 if any(k.split('.')[0] in ('rushing', 'receiving', 'passing', 'kickReturns', 'puntReturns') for k in p) else None
    return sum(off) + max(dfn or 0.0, sum(ret))


def stat(sp, mk, p):
    """the box-score value a prop market settles on, or None"""
    g = lambda *ks: next((num(p[k]) for k in ks if k in p and num(p[k]) is not None), None)
    if sp in ('nba', 'wnba'):
        pts, reb, ast = g('points'), g('rebounds'), g('assists')
        three = num(str(p.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '')).split('-')[0]) if 'threePointFieldGoalsMade-threePointFieldGoalsAttempted' in p else None
        M = {'player_points': pts, 'player_rebounds': reb, 'player_assists': ast, 'player_threes': three, 'player_blocks': g('blocks'), 'player_steals': g('steals')}
        if mk in M: return M[mk]
        if None in (pts, reb, ast): return None
        return {'player_points_rebounds_assists': pts + reb + ast, 'player_points_rebounds': pts + reb, 'player_points_assists': pts + ast, 'player_rebounds_assists': reb + ast}.get(mk)
    if sp == 'nhl':
        M = {'player_points': None, 'player_shots_on_goal': g('forwards.shotsTotal', 'defenses.shotsTotal'), 'player_assists': g('forwards.assists', 'defenses.assists'),
             'player_blocked_shots': g('forwards.blockedShots', 'defenses.blockedShots'), 'player_total_saves': g('goalies.saves')}
        if mk == 'player_points':
            gl, a = g('forwards.goals', 'defenses.goals'), g('forwards.assists', 'defenses.assists')
            return None if gl is None or a is None else gl + a
        return M.get(mk)
    if sp == 'mlb':      # ESPN MLB box: batters carry atBats, pitchers carry innings ('fullInnings.partInnings'); no doubles/triples, so no total bases
        pit = 'fullInnings.partInnings' in p; bat = 'atBats' in p
        if mk.startswith('pitcher_'):
            if not pit: return None
            if mk == 'pitcher_outs':
                w, _, f = str(p['fullInnings.partInnings']).partition('.'); return 3 * int(w or 0) + int(f or 0)
            return {'pitcher_strikeouts': g('strikeouts'), 'pitcher_hits_allowed': g('hits'), 'pitcher_walks': g('walks'), 'pitcher_earned_runs': g('earnedRuns')}.get(mk)
        if not bat or pit: return None
        h, r_, rbi = g('hits'), g('runs'), g('RBIs')
        if mk == 'batter_hits_runs_rbis': return None if None in (h, r_, rbi) else h + r_ + rbi
        return {'batter_hits': h, 'batter_home_runs': g('homeRuns'), 'batter_rbis': rbi, 'batter_runs_scored': r_, 'batter_walks': g('walks')}.get(mk)
    if sp == 'soccer':
        if not p.get('appearances'): return None          # did not play: void
        return {'player_goal_scorer_anytime': g('totalGoals'), 'player_shots_on_target': g('shotsOnTarget'), 'player_shots': g('totalShots'), 'player_assists': g('goalAssists')}.get(mk)
    if sp == 'nfl':
        p0 = p      # the box line as ESPN sent it (the TD count reads this, not the zero-filled copy)
        if nfl_played(p):      # 12/17: in the box with no line for a category = 0 in it (was None -> void / never graded)
            z = lambda *ks: next((num(p[k]) for k in ks if k in p and num(p[k]) is not None), 0.0)
            if 'passing.completions/passingAttempts' not in p: p = dict(p, **{'passing.completions/passingAttempts': '0/0'})
        else: z = g
        g = z
        cmp_ = str(p.get('passing.completions/passingAttempts', '')).split('/')
        M = {'player_pass_yds': g('passing.passingYards'), 'player_pass_tds': g('passing.passingTouchdowns'), 'player_pass_interceptions': g('passing.interceptions'),
             'player_pass_completions': num(cmp_[0]) if len(cmp_) == 2 else None, 'player_pass_attempts': num(cmp_[1]) if len(cmp_) == 2 else None,
             'player_rush_yds': g('rushing.rushingYards'), 'player_rush_attempts': g('rushing.rushingAttempts'), 'player_receptions': g('receiving.receptions'),
             'player_reception_yds': g('receiving.receivingYards')}
        if mk in M: return M[mk]
        if mk == 'player_anytime_td': return nfl_tds(p0)
        ry, rcy = g('rushing.rushingYards'), g('receiving.receivingYards')
        if mk == 'player_rush_reception_yds': return (ry or 0) + (rcy or 0) if (ry is not None or rcy is not None) else None
        if mk == 'player_pass_rush_yds':
            py = g('passing.passingYards'); return None if py is None else py + (ry or 0)
    return None


def _bts(t):
    import datetime as _dt
    return _dt.datetime.fromisoformat(t.replace('Z', '+00:00') if len(t) > 17 else t.replace('Z', ':00+00:00'))


SAME_GAME_S = 3600      # a box score belongs to the bet's game only if it starts within this many seconds of the prop's start


def by_name(players):
    """{squashed name: line} for one box score. 12/24: a squashed name two players share (Michael Carter / Michael Carter II, or the archive's
    'Name (TEAM)' pairs) is left out, so it can never be graded on the wrong one (it used to be whoever came last)."""
    n = collections.Counter(nm(re.sub(r' \([A-Z]+(?: #\w+)?\)$', '', k)) for k in players)
    return {nm(k): dict(v, _name=k) for k, v in players.items() if n[nm(k)] == 1}


def box_index(path):
    """(by event id, by UTC day) from data/boxscores/<sport>.jsonl.gz; every box carries _start so a match can be checked."""
    from sharp.gzlines import lines as _lines
    BOX = {}; BYDAY = collections.defaultdict(list)
    for l in _lines(path):
        try: d = json.loads(l); st = _bts(d['start'])
        except Exception: continue
        b = by_name(d['players'])
        BOX[str(d['event_id'])] = (b, st); BYDAY[st.date().isoformat()].append((b, st))
    return BOX, BYDAY


def find_box(byday, start, names, max_s=SAME_GAME_S, min_hits=3):
    """The box score of THIS game: among boxes starting within max_s of `start` (12/17: never a neighbouring day's game, never a
    same-named player's other game), the one sharing the most player names (min_hits+). None when no box qualifies (the bet is void)."""
    import datetime as _dt
    st = _bts(start) if isinstance(start, str) else start; best = None
    for day in {(st + _dt.timedelta(days=x)).date().isoformat() for x in (-1, 0, 1)}:
        for box, bst in byday.get(day, []):
            if abs((bst - st).total_seconds()) > max_s: continue
            hit = sum(1 for n in names if n in box)
            if hit >= min_hits and (best is None or hit > best[0]): best = (hit, box)
    return best[1] if best else None


def summary_same_game(d, start, max_s=3 * 3600):
    """12/17: live grading guard. True only when an ESPN summary's game date is within max_s of the row's start. A wrong or
    neighbouring-day event id, or a missing / unreadable date, returns False (fail closed): the row is left ungraded with a note.
    3 hours, not less: the Odds API start and ESPN's scheduled start agree to minutes; a same-day MLB doubleheader would need a tighter check."""
    try:
        t = (((d or {}).get('header') or {}).get('competitions') or [{}])[0].get('date')
        if not t: return False
        return abs((_bts(t) - (_bts(start) if isinstance(start, str) else start)).total_seconds()) <= max_s
    except Exception: return False


def nm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return re.sub(r'[^a-z]', '', s)


def toks(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return [t for t in re.findall(r'[a-z]+', s) if t not in ('jr', 'sr', 'ii', 'iii', 'iv', 'de', 'da', 'van', 'der', 'dos', 'del')]


def fuzzy(box, name):
    """Vendor names carry full legal names ('Martin Zubimendi Ibanez'); ESPN uses the common one. Match when every ESPN token is in the
    vendor name, or surname + first initial match; only when exactly one player fits."""
    if not name: return None
    vt = toks(name)
    if not vt: return None
    c = [v for v in box.values() if toks(v.get('_name')) and set(toks(v['_name'])) <= set(vt)]
    if len(c) == 1: return c[0]
    c = [v for v in box.values() if toks(v.get('_name')) and toks(v['_name'])[-1] in vt and toks(v['_name'])[0][0] == vt[0][0]]
    return c[0] if len(c) == 1 else None


def main():
    sp = sys.argv[1]; path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'data', 'oddsapi', 'derivs', f'{sp}_props.jsonl.gz')
    dbp = os.path.join(ROOT, 'data', 'oddsapi', 'odds.sqlite'); ESPN = {}
    if os.path.exists(dbp):
        conn = sqlite3.connect(dbp); ESPN = {r[0]: str(r[1]) for r in conn.execute("SELECT game_id, espn_id FROM results WHERE espn_id IS NOT NULL")}
    # 11/8: without odds.sqlite, match the box score by start time (within 1h) and 3+ player names; 12/17: shared find_box, and an
    # odds.sqlite ESPN id is used only when that box starts within SAME_GAME_S of the prop's game
    BOX, BYDAY = box_index(os.path.join(ROOT, 'data', 'boxscores', f'{sp}.jsonl.gz'))
    H = collections.defaultdict(list); nb = collections.Counter()
    for l in lines(path):
        try: d = json.loads(l)
        except Exception: continue
        names = {nm(o.get('description')) for b in d.get('bookmakers') or [] for m in b['markets'] for o in m['outcomes'] if o.get('description')}
        bx = BOX.get(ESPN.get(d['game_id'], ''))
        box = bx[0] if bx and abs((bx[1] - _bts(d['start'])).total_seconds()) <= SAME_GAME_S else find_box(BYDAY, d['start'], names)
        if not box or not d.get('bookmakers'): nb['no box'] += 1; continue
        season = d['start'][:4]
        Q = collections.defaultdict(dict); desc = {}          # (market, player) -> book -> {(side, line): price}
        for b in d['bookmakers']:
            for m in b['markets']:
                for o in m['outcomes']:
                    if m['key'] == 'player_goal_scorer_anytime' and o['name'] in ('Yes', 'No'):       # anytime scorer = over / under 0.5 goals
                        o = dict(o, name='Over' if o['name'] == 'Yes' else 'Under', point=0.5)
                    if o.get('point') is None or o['name'] not in ('Over', 'Under'): continue
                    desc[(m['key'], nm(o.get('description')))] = o.get('description')
                    Q[(m['key'], nm(o.get('description')))][b['key']] = Q[(m['key'], nm(o.get('description')))].get(b['key'], {})
                    Q[(m['key'], nm(o.get('description')))][b['key']][(o['name'].lower(), o['point'])] = o['price']
        for (mk, pl), books in Q.items():
            p = box.get(pl)
            if p is None: p = fuzzy(box, desc.get((mk, pl)))
            if p is None: nb['player not in box'] += 1; continue
            v = stat(sp, mk, p)
            if v is None: nb['no stat ' + mk] += 1; continue
            res = lambda side, ln: 0.5 if v == ln else 1 if (v > ln) == (side == 'over') else 0
            P = books.get('pinnacle')
            if not P: continue
            pin_lines = sorted({ln for (s, ln) in P if ('over', ln) in P and ('under', ln) in P})
            for ln in pin_lines:
                po, pu = P[('over', ln)], P[('under', ln)]; fo = (1 / po) / (1 / po + 1 / pu)
                for side, pr in (('over', po), ('under', pu)):
                    H[f'A {mk} | Pinnacle {side}'].append((res(side, ln), pr, 'Pinnacle', season))
                    H[f'A all markets | Pinnacle {side}'].append((res(side, ln), pr, 'Pinnacle', season))
                for bk, B in books.items():
                    if bk in ('pinnacle', 'betmgm'): continue
                    for side, f in (('over', fo), ('under', 1 - fo)):
                        pr = B.get((side, ln))
                        if pr and f * pr - 1 >= 0.02:
                            for k_ in (f'B {mk} | price gap', 'B all markets | price gap', f'B {mk} | price gap {side}', f'B all markets | price gap {side}', f"B {mk} | price gap EV {'2-4%' if f * pr < 1.04 else '4%+'}"): H[k_].append((res(side, ln), pr, NICE.get(bk, bk), season))
            if len(pin_lines) == 1:
                ln0 = pin_lines[0]
                for bk, B in books.items():
                    if bk in ('pinnacle', 'betmgm'): continue
                    bl = sorted({ln for (s, ln) in B if ('over', ln) in B and ('under', ln) in B})
                    if len(bl) != 1 or bl[0] == ln0: continue
                    side = 'over' if bl[0] < ln0 else 'under'; gap = abs(bl[0] - ln0)
                    k = 'C line gap ' + ('0.5-1' if gap <= 1 else '1.5-4' if gap <= 4 else '4.5+')
                    H[f'{k} | {mk}'].append((res(side, bl[0]), B[(side, bl[0])], NICE.get(bk, bk), season)); H[f'{k} | all markets'].append((res(side, bl[0]), B[(side, bl[0])], NICE.get(bk, bk), season))
    R = {}
    for k in sorted(H):
        L = H[k]; w = sum(1 for x in L if x[0] == 1); l = sum(1 for x in L if x[0] == 0)
        pl = sum((x[1] - 1) if x[0] == 1 else -1 if x[0] == 0 else 0 for x in L)
        bys = collections.defaultdict(lambda: [0, 0, 0.0]); byb = collections.defaultdict(lambda: [0, 0, 0.0])
        for r_, pr, bk, se in L:
            for D_, key in ((bys, se), (byb, bk)):
                x = D_[key]; x[0] += r_ == 1; x[1] += r_ == 0; x[2] += (pr - 1) if r_ == 1 else -1 if r_ == 0 else 0
        R[k] = dict(w=w, l=l, roi=round(100 * pl / max(1, w + l), 1), seasons={s: f'{a}-{b} {100 * u / max(1, a + b):+.1f}%' for s, (a, b, u) in sorted(bys.items())},
                    books={s: f'{a}-{b} {100 * u / max(1, a + b):+.1f}%' for s, (a, b, u) in sorted(byb.items(), key=lambda x: -(x[1][0] + x[1][1]))[:6]})
        if w + l >= 100: print(f"{k:52s} {w}-{l}  {R[k]['roi']:+.1f}%   {' '.join(f'{s}:{v.split()[-1]}' for s, v in R[k]['seasons'].items())}")
    print(dict(nb.most_common(8)))
    json.dump(R, open(os.path.join(ROOT, 'data', 'research', f'props_{sp}.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
