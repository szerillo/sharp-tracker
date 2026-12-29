#!/usr/bin/env python3
"""Prop queue + 90-minute pre-check (Sean, Dec 20 ~1 AM: "Queue up the B2B props and other time-limited props ahead of time so at the
first check we see the curve right away. Precheck them 90 mins out, then confirm 60 mins out."). Design: docs/BOARD_ACTIONABLE_1220.md.

INFORMATION ONLY. Nothing here can place, size, flag or log a bet:
  - writes ONLY data/state/props_precheck.json (read by the page, by nothing else); never props_live.json, props_paper*.jsonl, bet_log
  - the T-60 flag in sharp/props_live.py / props_paper_1217.py is the CONFIRM step and is unchanged (timing study 12/19: keep the 1-hour
    window, place at the flag)
  - props_live.main() calls run() inside try/except AFTER the board is written, so a failure here cannot change the live board

Queue (no API cost): NBA games in the next QUEUE_H hours from data/nba/schedule.json, with which team is on the second night of a back-to-back
(props_paper_1217.played_day_before, the live lane's own rule) and the live prop lanes that can fire on the game. The underdog side comes from
Pinnacle's game moneyline (props_paper_1217.game_lines, one call), refreshed at most every LINES_EVERY_MIN while an NBA game is queued.
Pre-check (about T-90): ONCE per game, the first pass it is PRE_WIN minutes out: one event-odds call (threes, rebounds, points; Pinnacle +
FD / Caesars / DK) and the live lanes' own filters (props_paper_1217.context / player_tags / LANES[lane]['when']) give, per candidate:
line, Pinnacle no-vig fair, best book price, edge, which books hang the line, Pinnacle quote age, and whether it would qualify right now.
Exchange depth is not readable here (no venue keys in Actions); the placer checks it at T-60."""
import datetime as dt, json, os

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
OUT = os.path.join(ROOT, 'data', 'state', 'props_precheck.json')
QUEUE_H = 18.0
PRE_WIN = (61.0, 105.0)          # minutes before the start: first pass in here takes the pre-check (aims at T-90; the loop runs every 2-4 min)
LINES_EVERY_MIN = 30
LINES_H = 3.1                    # game lines (underdog side) only for games starting within this many hours
KEEP_H = 4.0                     # drop queue / checks for games that started more than this long ago
MARKETS = ('player_threes', 'player_rebounds', 'player_points')
BOOKS = {'fanduel': 'FD', 'williamhill_us': 'Caesars', 'draftkings': 'DK'}
# live NBA prop lanes the pre-check knows how to read. 'gap' needs the best book price 2%+ over Pinnacle's fair; 'main' = every Pinnacle main line.
LANES = {
    'nba_threes_under_dog_b2b': dict(market='player_threes', mode='main', what='3-pointers under, underdog on the 2nd night of a back-to-back'),
    'nba_reb_under_star_home_or_dog': dict(market='player_rebounds', mode='gap', what='rebounds under, underdog or a star at home, price 2%+ over fair'),
    'nba_threes_under_gap': dict(market='player_threes', mode='gap', what='3-pointers under, underdog, price 2%+ over fair (4%+ on the strict fair at the flag)'),
}
FORBIDDEN = ('props_live.json', 'props_paper.jsonl', 'props_paper_lanes.jsonl', 'props_paper_1217.jsonl', 'bet_log.json', 'placed.jsonl', 'fills.jsonl')


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def ts(s):
    s = str(s).replace('Z', '+00:00')
    if len(s) == 16 + 6: s = s[:16] + ':00' + s[16:]
    return dt.datetime.fromisoformat(s)


def load(path=OUT):
    try:
        j = json.load(open(path))
        return j if isinstance(j, dict) else {}
    except Exception:
        return {}


def gkey(home, away):
    """(home, away) key that matches across Odds API and ESPN spellings ('Los Angeles Clippers' = 'LA Clippers')."""
    from sharp.team_names import espn_name
    return (espn_name('nba', home or ''), espn_name('nba', away or ''))


def live_lanes():
    from sharp.lane_tiers import LIVE_LANES
    return set(LIVE_LANES)


def lane_live_now(lane, live):
    return lane in live


def build_queue(S, now, live, favs=None, horizon_h=QUEUE_H):
    """Pure. S = data/nba/schedule.json dict. -> list of queued games (start in (now - KEEP_H, now + horizon]), soonest first.
    favs: {(home displayName, away displayName): 'home'|'away'} from Pinnacle game lines, or None (unknown yet)."""
    from sharp.props_paper_1217 import played_day_before
    out = []
    for e in (S or {}).values():
        try: st = ts(e['start'])
        except Exception: continue
        if not (now - dt.timedelta(hours=KEEP_H) < st <= now + dt.timedelta(hours=horizon_h)): continue
        if e.get('completed'): continue
        ht, at = e.get('home_team') or {}, e.get('away_team') or {}
        b2b = dict(home=played_day_before(S, ht.get('id'), st), away=played_day_before(S, at.get('id'), st))
        fav = (favs or {}).get(gkey(ht.get('displayName'), at.get('displayName')))
        dog = {'home': 'away', 'away': 'home'}.get(fav)
        lanes = []
        if lane_live_now('nba_threes_under_dog_b2b', live) and dog and b2b.get(dog): lanes.append('nba_threes_under_dog_b2b')
        if lane_live_now('nba_reb_under_star_home_or_dog', live): lanes.append('nba_reb_under_star_home_or_dog')
        if lane_live_now('nba_threes_under_gap', live): lanes.append('nba_threes_under_gap')
        spot = 'B2B underdog' if dog and b2b.get(dog) else ('B2B' if (b2b['home'] or b2b['away']) else '')
        out.append(dict(event_id=e.get('event_id'), game=f"{at.get('displayName') or e.get('away')} @ {ht.get('displayName') or e.get('home')}",
                        home=ht.get('displayName'), away=at.get('displayName'), start=iso(st), b2b=b2b, favorite=fav, dog=dog, spot=spot,
                        lanes=lanes, precheck_at=iso(st - dt.timedelta(minutes=90)), confirm_at=iso(st - dt.timedelta(minutes=60))))
    out.sort(key=lambda x: x['start'])
    return out


def precheck_game(d, ctx, now, live):
    """Pure given ctx. d = Odds API event odds (threes / rebounds / points). -> list of candidate dicts, best edge first per lane."""
    from sharp.props_paper_1217 import quotes, pin_main, two_way, player_tags, age_min, LANES as P17
    Q = quotes(d)
    out = []
    for lane, R in LANES.items():
        if not lane_live_now(lane, live): continue
        for (mk, player), BB in Q.items():
            if mk != R['market']: continue
            P = BB.get('pinnacle') or {}
            if P.get('bad'): continue
            main = pin_main(P)
            if not main: continue
            tags = player_tags('nba', Q, player, ctx)
            if not tags.get('homeaway'): continue           # team unknown: the live lanes can't apply their filter either
            if lane == 'nba_threes_under_gap':
                ok_team = tags.get('favdog') == 'dog'      # lane_tiers.threes_dog_ok: underdog only (12/17 4:30 PM)
            else:
                when = (P17.get(lane) or {}).get('when')
                ok_team = bool(when and when(tags, main[0]))
            if not ok_team: continue
            lines = [main[0]] if R['mode'] == 'main' else two_way(P)
            best_row = None
            for ln in lines:
                fo = (1 / P[('over', ln)]) / (1 / P[('over', ln)] + 1 / P[('under', ln)]); fu = 1 - fo
                bk = {BOOKS[b]: B[('under', ln)] for b, B in BB.items() if b in BOOKS and ('under', ln) in B}
                if not bk: continue
                bb = max(bk, key=bk.get); price = bk[bb]; ev = fu * price - 1
                pin_age = age_min(P.get('ts'), now)
                if R['mode'] == 'gap':
                    q = ev >= 0.02 and pin_age is not None and pin_age <= 10
                    why = 'would qualify now' if q else ('edge under 2%' if ev < 0.02 else 'Pinnacle quote over 10 min old')
                else:
                    q = True; why = 'would qualify now (every Pinnacle main line)'
                row = dict(lane=lane, player=player, team=tags.get('homeaway'), market=mk, line=ln, side='under', fair=round(fu, 4),
                           pin_under=P[('under', ln)], pin_over=P[('over', ln)], pin_age_min=pin_age, best_book=bb, best_price=price,
                           ev=round(100 * ev, 1), books=bk, qualifies_now=q, why=why, tier=tags.get('tier'), favdog=tags.get('favdog'), rest=tags.get('rest'))
                if best_row is None or (row['qualifies_now'], row['ev']) > (best_row['qualifies_now'], best_row['ev']): best_row = row
            if best_row: out.append(best_row)
    out.sort(key=lambda r: (r['lane'], not r['qualifies_now'], -r['ev']))
    return out


def _write(obj, path):
    assert os.path.basename(path) not in FORBIDDEN, 'pre-check must never write a placer file'
    tmp = path + '.tmp'
    with open(tmp, 'w') as f: json.dump(obj, f, indent=1)
    os.replace(tmp, path)


BUDGET_S = 20          # whole pre-check pass; one try per call, 5 s timeout (it runs inside props_live before the loop pushes the board)


def _fast_get(u, timeout=5):
    import urllib.request
    try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker'}), timeout=timeout))
    except Exception: return None


def run(key, get, api, now, root=ROOT, path=None, budget_s=BUDGET_S):
    """One pass from props_live.main(). Returns the written object. Never touches any other file.
    Production ignores the caller's retrying get (up to ~100 s per call) and uses one quick try per call inside budget_s; tests pass
    PROPS_PRECHECK_TEST=1 to use the given get."""
    import time
    t0 = time.monotonic(); base = get if os.environ.get('PROPS_PRECHECK_TEST') else None
    def get(u):
        left = budget_s - (time.monotonic() - t0)
        if left <= 0: return None
        return base(u) if base else _fast_get(u, timeout=max(1, min(5, left)))
    from sharp import props_paper_1217 as P17
    path = path or os.path.join(root, 'data', 'state', 'props_precheck.json')
    prev = load(path); live = live_lanes()
    try: S = json.load(open(os.path.join(root, 'data', 'nba', 'schedule.json')))
    except Exception: S = {}
    lines_meta = prev.get('lines') or {}
    favs = {tuple(k.split('|', 1)): v for k, v in (lines_meta.get('favs') or {}).items()}
    q0 = build_queue(S, now, live, favs)
    soon = [g for g in q0 if ts(g['start']) > now]
    errors = []
    by_odds = {}
    # Odds API only while a queued game starts within LINES_H (the props loop's own horizon): an idle pass costs no credits
    near = [g for g in soon if (ts(g['start']) - now).total_seconds() / 3600 <= LINES_H]
    need_lines = key and near and (not lines_meta.get('t') or (now - ts(lines_meta['t'])).total_seconds() / 60 >= LINES_EVERY_MIN)
    due = [g for g in soon if PRE_WIN[0] <= (ts(g['start']) - now).total_seconds() / 60 <= PRE_WIN[1] and g['event_id'] not in (prev.get('checks') or {})]
    lines_ = None
    if key and (need_lines or due):
        lines_meta = dict(lines_meta, t=iso(now))      # review r1: stamp first, so a bad response can't re-spend credits every pass
        try:
            lines_ = P17.game_lines(get, api, key, P17.SPORTS['nba'][0])
            evs = get(f"{api}/sports/{P17.SPORTS['nba'][0]}/events?apiKey={key}")
            if not isinstance(evs, list) or not evs: raise ValueError('no NBA events returned')
            for e in evs:
                k = gkey(e.get('home_team'), e.get('away_team'))
                g = lines_.get(e.get('id')) or {}
                if g.get('favorite') in ('home', 'away'): favs[k] = g['favorite']
                by_odds[k] = e
            lines_meta = dict(t=iso(now), favs={f'{h}|{a}': v for (h, a), v in favs.items()})
        except Exception as ex:
            errors.append(f'game lines unreadable: {ex!r}')
    queue = build_queue(S, now, live, favs)
    checks = {k: v for k, v in (prev.get('checks') or {}).items() if ts(v.get('start') or iso(now)) > now - dt.timedelta(hours=KEEP_H)}
    if key and due and lines_ is not None and by_odds:
        # review r2: the live lanes keep a per-day ESPN roster cache (props_paper_1217._cache_path). The pre-check reads it but writes only its
        # OWN copy (P17._cache_path is pointed at a pre-check file for this block), so a timed-out roster here can never reach the live lanes.
        try: cache = json.load(open(P17._cache_path()))
        except Exception: cache = {}
        _orig_cp = P17._cache_path
        P17._cache_path = lambda: os.path.join(os.path.dirname(_orig_cp()), 'props_precheck_rosters_' + os.path.basename(_orig_cp()))
    try:
      if key and due and lines_ is not None and by_odds:
        for g in due:
            e = by_odds.get(gkey(g['home'], g['away']))
            if not e: continue          # review r1: not recorded, so the next pass retries it
            st = ts(e['commence_time'])
            try:
                d = get(f"{api}/sports/{P17.SPORTS['nba'][0]}/events/{e['id']}/odds?apiKey={key}&markets={','.join(MARKETS)}"
                        f"&bookmakers=pinnacle,{','.join(BOOKS)}&oddsFormat=decimal")
                ctx = P17.context(get, 'nba', e, st, lines_, cache, root)
                if not d: continue      # nothing returned (timeout / lines not posted): retried next pass
                rows = precheck_game(d, ctx, now, live)
                if not rows and any(v == [] for k_, v in cache.items() if k_.startswith('nba:')):
                    continue            # a roster came back empty (timeout): not recorded, retried next pass
                checks[g['event_id']] = dict(start=g['start'], game=g['game'], odds_id=e['id'], at=iso(now),
                                             minutes_before=round((st - now).total_seconds() / 60, 1), rows=rows, note='')
            except Exception as ex:
                errors.append(f"pre-check {g['game']}: {ex!r}")
    finally:
        if key and due and lines_ is not None and by_odds: P17._cache_path = _orig_cp
    obj = dict(built=iso(now), info_only=True, lines=lines_meta, queue=queue, checks=checks, errors=errors,
               rule='T-90 pre-check is information only; the bet is decided at the T-60 flag (props_live) and placed at the flag.')
    _write(obj, path)
    print(f"[props_precheck] queue {len(queue)} games, {len(due)} pre-checked this pass, {len(checks)} checks kept, errors {len(errors)}")
    return obj
