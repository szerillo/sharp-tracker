"""Which player does a prop row settle on? (12/24, Sean via Kirk: same-name grading bug, workspace research/process/GRADER_AND_LOGGER_1224.md)

Before: every live prop grader (props_live, props_paper_lanes, props_paper_1217, props_threes_3h) read the right game (by ESPN event id) and
then looked a player up by a squashed name. Three ways to be wrong without saying so:
  * two players in one game with the same squashed name: the last one read replaced the first (Michael Carter the running back and Michael
    Carter II the safety, 2023 Jets) or the two box lines were blended into one (Sebastian Aho of Carolina and of the Islanders);
  * a namesake who played while the player we bet sat out: graded on the namesake;
  * a spelling the box score doesn't use (Yegor / Egor Chinakhov, 11/9): "not in the box" = void, on a bet that won.
Now: players are kept apart by ESPN athlete id, both teams' rosters are read as well as the box score, the row's own team is checked when it
has one, and anything that still fits two players, or nobody, stays UNGRADED with grade_hold on the row. Never a guess, never a silent void.

GameBox(summary, sport, get).look(row) -> ('ok', box line) | ('void', None) | ('hold', None) | ('wait', None)
  ok    one player fits and has a box line (same keys as loggers/box_scores.parse, so props_test.stat reads it)
  void  one player fits (on the box or a roster) and has no box line: did not play. Row gets void_why.
  hold  two or more fit, or nobody does: row gets grade_hold + grade_note. Settle by hand in data/state/prop_player_fix.json
        ({"<row key>": "<ESPN athlete id>"}); the next pass grades it on that athlete.
  wait  a roster could not be read: try again next pass; after ROSTER_WAIT_H hours the row goes on hold.
"""
import datetime as dt, json, os, re, time, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
FIX = os.path.join(ROOT, 'data', 'state', 'prop_player_fix.json')
PATHS = {'nba': 'basketball/nba', 'wnba': 'basketball/wnba', 'nhl': 'hockey/nhl', 'nfl': 'football/nfl', 'mlb': 'baseball/mlb'}
ROSTER_WAIT_H = 24; HOLD_RETRY_H = 48
# Grading runs before the board is written, and a failed roster call costs 12 s or more of retries (props_live.get). After the first one that
# failed that way, no roster is asked for again in the same pass (the pass's one `now` object, shared by all four graders): the rows wait for the next
# pass. A quick "no such roster" (an All-Star team) costs nothing and says nothing about ESPN being down, so it stops only its own game.
OUTAGE_S = 3; _DOWN = [None]      # _DOWN[0] = the `now` object of the pass whose rosters are down
SUFFIX = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
# letters NFKD does not take apart (they used to vanish: 'Søren' -> 'sren')
LETTERS = str.maketrans({'ø': 'o', 'Ø': 'O', 'ł': 'l', 'Ł': 'L', 'đ': 'd', 'Đ': 'D', 'ı': 'i', 'ß': 'ss', 'æ': 'ae', 'Æ': 'Ae', 'œ': 'oe', 'Œ': 'Oe', 'ð': 'd', 'Ð': 'D', 'þ': 'th', 'Þ': 'Th'})
# first names that are the same name. A short form that isn't here (Jay / Jaylen) or a bare initial only counts when the row's team backs it
SAME_FIRST = [set(g.split()) for g in (
    'yegor egor', 'evgeni evgeny evgenii yevgeni', 'alexei alexey aleksei aleksey', 'dmitri dmitry dmitrii', 'nikolai nikolay', 'sergei sergey', 'matvei matvey', 'andrei andrey',
    'artemi artemy', 'vasily vasili vasiliy', 'cam cameron', 'josh joshua', 'mike michael', 'will william', 'bill william', 'billy william', 'bob robert', 'bobby robert', 'rob robert', 'jim james',
    'jimmy james', 'tony anthony', 'jake jacob', 'nick nicholas', 'nic nicolas', 'nick nicolas', 'zach zack zachary zac', 'matt matthew mathew', 'ted theodore', 'teddy theodore', 'jon jonathan',
    'johnny john', 'mitch mitchell', 'gabe gabriel', 'chris christopher', 'kris kristopher', 'pat patrick', 'bub carlton')]
OFFENSE = {'QB', 'RB', 'FB', 'HB', 'TB', 'WR', 'TE'}


def words(s):
    s = unicodedata.normalize('NFKD', str(s or '').translate(LETTERS)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r"[.'`]", '', s)                                    # R.J. -> rj, D'Angelo -> dangelo, Jr. -> jr
    return re.findall(r'[a-z]+', s)


def split_name(s):
    """(first, [surname parts], suffix). 'Marvin Harrison Jr.' -> ('marvin', ['harrison'], 'jr')"""
    w = words(s); suf = None
    if len(w) > 2 and w[-1] in SUFFIX: suf = w.pop()
    while len(w) > 2 and len(w[0]) == 1 and len(w[1]) == 1: w[0:2] = [w[0] + w[1]]      # 'A J Green' -> 'aj green'
    return (w[0] if w else '', w[1:], suf)


def key(s):
    """squashed name with no suffix, the identity two spellings of one player share"""
    f, l, _ = split_name(s); return f + ''.join(l)


def same_first(a, b):
    if a == b: return True
    if len(a) == 1 or len(b) == 1: return a[:1] == b[:1]           # an initial
    if min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a)): return True      # Cam / Cameron, Nic / Nicolas
    return any(a in g and b in g for g in SAME_FIRST)


def loose(a, b):
    """The spellings can be one player: first names agree and the surnames share the last part, or one surname sits inside the other
    (Josh Allen / Josh Hines-Allen)."""
    (fa, la, sa), (fb, lb, sb) = split_name(a), split_name(b)
    if not fa or not fb or not la or not lb or not same_first(fa, fb): return False
    if sa and sb and sa != sb: return False
    return la == lb or ''.join(la) == ''.join(lb) or set(la) <= set(lb) or set(lb) <= set(la)


def renamed(a, b):
    """Same first name and one surname inside the other: a player books may still list under the shorter name."""
    (fa, la, _), (fb, lb, _) = split_name(a), split_name(b); la, lb = ([x for x in l if len(x) > 1] for l in (la, lb))      # Elias N. Pettersson is not a renamed Elias Pettersson
    return bool(fa and fa == fb and la and lb and la != lb and (set(la) < set(lb) or set(lb) < set(la)))


def sure(a, b):
    """A loose match good enough without the row's team: same or listed first name, and no middle initial telling two people apart."""
    (fa, la, _), (fb, lb, _) = split_name(a), split_name(b)
    return (fa == fb or any(fa in g and fb in g for g in SAME_FIRST)) and all(len(x) > 1 for x in la + lb)


def box_players(d):
    """ESPN summary -> {athlete id: dict(id, name, team, pos, stats)}; stats has the keys loggers/box_scores.parse writes, {} = no line."""
    from loggers.box_scores import stat_key
    out = {}
    for t in ((d or {}).get('boxscore') or {}).get('players') or []:
        ab = (t.get('team') or {}).get('abbreviation')
        for cat in t.get('statistics') or []:
            keys = cat.get('keys') or cat.get('labels') or []; pre = cat.get('name') or ''
            for a in cat.get('athletes') or []:
                x = a.get('athlete') or {}; n = x.get('displayName')
                if not n: continue
                i = str(x.get('id') or f'{ab}:{n}')
                p = out.setdefault(i, dict(id=i, name=n, team=ab, pos=(x.get('position') or {}).get('abbreviation'), stats={}))
                if not a.get('stats'): continue
                p['stats']['team'] = ab
                for k, v in zip(keys, a['stats']): p['stats'][stat_key(pre, k)] = v
    return out


def roster_players(d, ab):
    A = (d or {}).get('athletes') or []
    if A and isinstance(A[0], dict) and 'items' in A[0]: A = [x for g in A for x in g.get('items') or []]
    return [dict(id=str(a.get('id')), name=a.get('displayName') or a.get('fullName'), team=ab, pos=(a.get('position') or {}).get('abbreviation'), stats={})
            for a in A if isinstance(a, dict) and a.get('id') and (a.get('displayName') or a.get('fullName'))]


def can_have(market, p):
    """False only when the player's position cannot carry this market at a book (a goalie's shots, a safety's rushing yards). Anytime TD
    is not used: books list defenders there."""
    pos, st = p.get('pos'), p.get('stats') or {}
    cat = 'rushing.' if market.startswith('player_rush') else 'receiving.' if market.startswith('player_rec') else 'passing.' if market.startswith('player_pass') else None
    if cat and any(k.startswith(cat) for k in st): return True      # a two-way player (Travis Hunter) or a trick play
    if market == 'player_total_saves':
        if any(k.startswith('goalies.') for k in st): return True
        if any(k.startswith(('forwards.', 'defenses.')) for k in st): return False
        return pos in (None, 'G')
    if market in ('player_shots_on_goal', 'player_blocked_shots') and (pos == 'G' or any(k.startswith('goalies.') for k in st)): return False
    if market.startswith(('player_rush', 'player_rec', 'player_pass')) and pos and pos not in OFFENSE: return False
    return True


def row_team(r):
    """(team abbreviation or None, 'home' / 'away' or None) the row itself says the player is on"""
    if r.get('player_team'): return r['player_team'], None
    c = r.get('nhl_ctx') or {}; t = r.get('tags') or {}
    side = (c.get('side') if isinstance(c, dict) else None) or (t.get('homeaway') if isinstance(t, dict) else None)
    return None, side if side in ('home', 'away') else None


def fixes(path=None):
    path = path or FIX
    if not os.path.exists(path): return {}
    try: d = json.load(open(path)); assert isinstance(d, dict); return d
    except Exception as ex:
        print(f'::error title=PROP GRADING::{path} unreadable, no hand settlements used: {ex!r}'); return {}


class GameBox:
    def __init__(self, d, sport, get, now=None, fix=None):
        self.sport, self.get = sport, get; self.now = now or dt.datetime.now(dt.timezone.utc)
        self.box = box_players(d); self.fix = fixes() if fix is None else fix; self._r = None; self.skipped = False
        comp = (((d or {}).get('header') or {}).get('competitions') or [{}])[0]
        self.teams = {c.get('homeAway'): dict(id=(c.get('team') or {}).get('id'), ab=(c.get('team') or {}).get('abbreviation')) for c in comp.get('competitors') or []}

    def rosters(self):
        """both rosters' players not already in the box, or None when either cannot be read"""
        if self._r is None:
            if _DOWN[0] is self.now: self._r = False; self.skipped = True; return None
            out = []
            for s in ('home', 'away'):
                t = self.teams.get(s) or {}; L = []
                if t.get('id') and self.sport in PATHS:
                    t0 = time.monotonic(); d = self.get(f"https://site.api.espn.com/apis/site/v2/sports/{PATHS[self.sport]}/teams/{t['id']}/roster"); took = time.monotonic() - t0
                    L = roster_players(d, t.get('ab'))
                    if not L and took >= OUTAGE_S:
                        _DOWN[0] = self.now
                        print(f"::warning title=PROP GRADING::ESPN roster for {t.get('ab')} ({self.sport}) failed after {took:.0f} s: no more rosters asked for in this pass, prop rows that need one wait for the next pass")
                if not L: self._r = False; break
                out += L
            else:
                pos = {p['id']: p['pos'] for p in out}
                for i, p in self.box.items(): p['pos'] = p['pos'] or pos.get(i)
                self._r = [p for p in out if p['id'] not in self.box]
        return None if self._r is False else self._r

    def _hold(self, r, why):
        if r.get('won') == 'void': r['won'] = None; r.pop('units', None)      # an old name-only void is not a result
        r['grade_hold'] = True; r['grade_note'] = f'NOT GRADED: {why}'
        print(f"::error title=PROP GRADING NEEDS A PERSON::{r.get('player')} {r.get('market')} {r.get('side', 'under')} {r.get('line')} ({r.get('game')}, {r.get('start')}): {why}. key {r.get('key')}")
        return 'hold', None

    def _take(self, r, p, how):
        for k in ('grade_hold', 'grade_note', 'void_why'): r.pop(k, None)
        r['graded_as'] = dict(id=p['id'], name=p['name'], team=p['team'], how=how)
        if p['stats']: return 'ok', p['stats']
        r['void_why'] = f"{p['name']} ({p['team']}) has no line in the box score"
        return 'void', None

    def look(self, r):
        name = r.get('player'); show = lambda L: ', '.join(f"{p['name']} ({p['team']}, id {p['id']})" for p in L)
        forced = self.fix.get(r.get('key'))
        ros = self.rosters()
        T_ = [t.get('ab') for t in self.teams.values()]; full = len(T_) == 2 and all(any(p['team'] == t and p['stats'] for p in self.box.values()) for t in T_)
        if not full or (ros is None and not forced):
            what = ('ESPN roster not asked for, one failed earlier in this pass' if self.skipped else 'ESPN roster not readable') if full else 'ESPN box score has no player lines for a team yet'
            try: age = (self.now - dt.datetime.fromisoformat(r['start'].replace('Z', '+00:00'))).total_seconds() / 3600
            except Exception: age = 0
            # an old void keeps its place and is tried again next pass; so does a row whose own roster was never asked for (a hold past HOLD_RETRY_H is final)
            if age < ROSTER_WAIT_H or r.get('won') == 'void' or (full and self.skipped):
                r['grade_note'] = f'waiting: {what}, retried every pass'; return 'wait', None
            return self._hold(r, f'{what} after {ROSTER_WAIT_H} hours')
        if forced:
            hit = [p for p in list(self.box.values()) + (ros or []) if p['id'] == str(forced)]
            return self._take(r, hit[0], 'settled by hand') if hit else self._hold(r, f'hand settlement names athlete {forced}, who is not in this game')
        pool = list(self.box.values()) + ros
        C = [p for p in pool if key(p['name']) == key(name)]; how = 'name'
        if C: C += [p for p in pool if p not in C and renamed(p['name'], name)]      # Josh Allen (BUF) and Josh Hines-Allen (JAX) in one game
        if not C: C = [p for p in pool if loose(p['name'], name)]; how = 'other spelling'
        if not C: return self._hold(r, 'no player by that name in the box score or on either roster')
        suf = split_name(name)[2]
        if suf:      # Byron Murphy Jr. is not Byron Murphy II
            S = [p for p in C if split_name(p['name'])[2] in (None, suf)]
            if not S: return self._hold(r, f'only a player with another suffix fits: {show(C)}')
            C = S
        ab, side = row_team(r); want = ab or (self.teams.get(side) or {}).get('ab') if (ab or side) else None
        if want:
            T = [p for p in C if p['team'] == want]
            if not T: return self._hold(r, f'the row says {want}, but the name fits {show(C)}')
            if len(C) > 1 and len(T) == 1: how += ' + team'
            C = T
        if how == 'other spelling' and not want and not all(sure(p['name'], name) for p in C):
            return self._hold(r, f'only a similar name fits: {show(C)}')
        if len(C) > 1:
            S = [p for p in C if suf and split_name(p['name'])[2] == suf]
            if len(S) == 1: C = S; how += ' + suffix'
        if len(C) > 1:
            P = [p for p in C if can_have(str(r.get('market')), p)]
            if len(P) == 1: C = P; how += ' + position'
        if len(C) > 1: return self._hold(r, f'{len(C)} players fit: {show(C)}')
        if not can_have(str(r.get('market')), C[0]): return self._hold(r, f"the only fit is {show(C)}, position {C[0]['pos']}, who can't have this market")
        return self._take(r, C[0], how)


def needs_grade(r, now, fix=None):
    """Ungraded, or voided before 12/24 by the old name-only lookup (no void_why): those are looked at once more. A row on hold is
    retried for HOLD_RETRY_H hours, then only when a hand settlement names it (it stays on the board's list either way)."""
    if r.get('won') == 'void': return not r.get('void_why')
    if r.get('won') is not None: return False
    if not r.get('grade_hold') or r.get('key') in (fix or {}): return True
    try: return (now - dt.datetime.fromisoformat(r['start'].replace('Z', '+00:00'))).total_seconds() < HOLD_RETRY_H * 3600
    except Exception: return True


def holds(rows):
    """Rows a person has to settle, for the board file and the watchdog."""
    return [dict(key=r.get('key'), sport=r.get('sport', 'nba'), player=r.get('player'), market=r.get('market'), line=r.get('line'), start=r.get('start'), note=r.get('grade_note'))
            for r in rows if r.get('grade_hold') and r.get('won') is None]
