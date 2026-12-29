#!/usr/bin/env python3
"""NBA threes unders, 3-hour window: PAPER ONLY (Sean, Dec 15 decision 10 on Duet's "Decisions for Sean 12-16" item 15; Duet Doc 12.4
"Props Rule 1, 3-hour window": 271 bets +7.7%, CLV +0.60c vs a +1.5c bar -> stays paper).

Same rule as the live nba_threes_under_gap lane in sharp/props_live.py (FD / Caesars / DK under 2%+ over Pinnacle's no-vig fair at the same
line, fresh Pinnacle quote within 5 minutes, 4%+ EV on the strict fair), but the flag window is 0.15 to 3 hours before tip instead of 1 hour.
First flag per game / player / line inside the window, so this is the record a 3-hour rule would have.

Isolation (nothing here can place, size or log a bet):
  - writes ONLY data/state/props_threes_3h.jsonl; never props_paper.jsonl, props_live.json or bet_log.json
  - rows carry paper=True, lane 'nba_threes_under_3h_paper' (not in LIVE_LANES)
  - props_live.main() calls run() inside try/except after the board is written; a failure here cannot change the board
Graded on the ESPN box score; Pinnacle close + CLV in the last 12 minutes, like props_live."""
import os, json, time, urllib.request, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
LOG = os.path.join(ROOT, 'data', 'state', 'props_threes_3h.jsonl')
LANE = 'nba_threes_under_3h_paper'
WINDOW_H = 3.0; MIN_H = 0.15; EV_MIN = 0.02; EV_STRICT_MIN = 4; STAKE = 0.25
BUDGET_S = 45      # whole run capped at 45 s, one try per call, 10 s timeout: it runs before props_loop pushes the live board, so it must stay quick
BOOKS = {'fanduel': 'FD', 'williamhill_us': 'Caesars', 'draftkings': 'DK'}
SK = 'basketball_nba'; MK = 'player_threes'


def _ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def load(path=LOG):
    out = []
    if os.path.exists(path):
        for l in open(path):
            try:
                r = json.loads(l)
                if isinstance(r, dict) and r.get('key'): out.append(r)
            except Exception: pass
    return out


def _fast_get(u, timeout=10):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker'}), timeout=timeout))
    except Exception:
        return None


def run(key, get, api, now, espn_event, path=LOG, budget_s=BUDGET_S):
    t0 = time.monotonic(); left = lambda: budget_s - (time.monotonic() - t0)
    base = get if os.environ.get('PROPS_3H_TEST') else None     # production ignores the caller's retrying get and uses one quick try
    def get(u):
        if left() <= 0: return None
        return base(u) if base else _fast_get(u, timeout=max(1, min(10, left())))
    from sharp.fairprice import check as fair_check
    from sharp.props_test import stat, nm
    assert LANE not in __import__('sharp.lane_tiers', fromlist=['LIVE_LANES']).LIVE_LANES, 'paper lane must never be live'
    rows = load(path); seen = {r['key'] for r in rows}; new = 0; stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    if key:
        for e in get(f"{api}/sports/{SK}/events?apiKey={key}") or []:
            st = _ts(e['commence_time']); h = (st - now).total_seconds() / 3600
            if not MIN_H < h <= WINDOW_H: continue
            d = get(f"{api}/sports/{SK}/events/{e['id']}/odds?apiKey={key}&regions=us,eu&markets={MK}&bookmakers=pinnacle,{','.join(BOOKS)}&oddsFormat=decimal")
            if not d: continue
            Q = {}
            for b in d.get('bookmakers') or []:
                for m in b['markets']:
                    if m['key'] != MK: continue
                    for o in m['outcomes']:
                        if o.get('point') is None or o['name'] not in ('Over', 'Under'): continue
                        q_ = Q.setdefault((o.get('description'), o['point']), {}).setdefault(b['key'], {})
                        q_[o['name'].lower()] = o['price']; q_['ts'] = m.get('last_update') or b.get('last_update')
            for (player, ln), B in Q.items():
                P = B.get('pinnacle')
                if not P or 'over' not in P or 'under' not in P: continue
                fu = (1 / P['under']) / (1 / P['over'] + 1 / P['under'])
                best = max(((bk, v['under']) for bk, v in B.items() if bk in BOOKS and 'under' in v), key=lambda x: x[1], default=None)
                if not best or fu * best[1] - 1 < EV_MIN: continue
                k = f"{e['id']}|{MK}|{player}|{ln}"
                if k in seen: continue
                bv = B[best[0]]
                fc = fair_check(P['under'], P['over'], best[1], bv.get('under'), bv.get('over'), P.get('ts'), bv.get('ts'), now, max_age=5)
                if not fc['ok'] or fc['ev_strict'] < EV_STRICT_MIN: continue
                seen.add(k); new += 1
                rows.append(dict(key=k, paper=True, lane=LANE, sport='nba', odds_id=e['id'], espn=espn_event('nba', e['home_team'], e['away_team'], st),
                                 game=f"{e['away_team']} @ {e['home_team']}", start=e['commence_time'], hours_before=round(h, 2), market=MK, player=player,
                                 line=ln, side='under', book=BOOKS[best[0]], price=best[1], fair=round(fu, 4), ev=round(100 * (fu * best[1] - 1), 1),
                                 ev_strict=fc['ev_strict'], pin_under=P['under'], pin_over=P['over'], pin_ts=P.get('ts'), book_ts=bv.get('ts'), flagged=stamp))
        # Pinnacle close for open rows in the last 12 minutes (1 call per game, eu region, threes only)
        due = {}
        for r in rows:
            if r.get('close_ts') or r.get('won') is not None: continue
            if 0 < (_ts(r['start']) - now).total_seconds() / 60 <= 12: due.setdefault(r['odds_id'], []).append(r)
        for oid, R in due.items():
            d = get(f"{api}/sports/{SK}/events/{oid}/odds?apiKey={key}&regions=eu&markets={MK}&bookmakers=pinnacle&oddsFormat=decimal")
            Q = {}
            for b in (d or {}).get('bookmakers') or []:
                for m in b['markets']:
                    for o in m['outcomes']:
                        Q.setdefault(nm(o.get('description')), {})[(o['name'].lower(), o.get('point'))] = o['price']
            for r in R:
                r['close_ts'] = stamp; q = Q.get(nm(r['player']))
                if not q: r['close_note'] = 'Pinnacle off the market at the close'; continue
                ov, un = q.get(('over', r['line'])), q.get(('under', r['line']))
                if ov and un:
                    r['close_fair'] = round(1 - (1 / ov) / (1 / ov + 1 / un), 4); r['clv'] = round(100 * (r['close_fair'] - 1 / r['price']), 2)
    # grade on the ESPN box score
    import sharp.player_match as PM      # 12/24: player by athlete id, team and game; no clear player = ungraded
    box = {}; fix_ = PM.fixes()
    for r in rows:
        if not PM.needs_grade(r, now, fix_) or not r.get('espn') or _ts(r['start']) > now - dt.timedelta(hours=3.5): continue
        if r['espn'] not in box:
            d = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={r['espn']}")
            done_ = ((((d or {}).get('header') or {}).get('competitions') or [{}])[0].get('status') or {}).get('type', {}).get('completed')
            from sharp.props_test import summary_same_game      # 12/17: never grade on another day's game
            box[r['espn']] = None if not done_ else 'WRONG' if not summary_same_game(d, r['start']) else PM.GameBox(d, 'nba', get, now, fix_)
        if box[r['espn']] == 'WRONG': r['grade_note'] = 'ESPN event date missing or not this game (left ungraded)'; continue
        B = box[r['espn']]
        if B is None: continue
        st_, p = B.look(r)
        if st_ in ('hold', 'wait'): continue
        if p is None: r['won'] = 'void'; r['units'] = 0.0; continue
        v = stat('nba', MK, p)
        if v is None: continue
        won = 0.5 if v == r['line'] else 1 if v < r['line'] else 0
        r['won'] = won; r['actual'] = v; r['units'] = round(STAKE * ((r['price'] - 1) if won == 1 else -1 if won == 0 else 0), 3)
    with open(path, 'w') as f:
        for r in rows: f.write(json.dumps(r) + '\n')
    g = [r for r in rows if r.get('won') in (0, 0.5, 1)]
    print(f"[props_threes_3h] paper: {new} new, {len(rows)} rows, graded {len(g)}, units {round(sum(r['units'] for r in g), 2)}")
    return new
