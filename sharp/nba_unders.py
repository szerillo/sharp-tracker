#!/usr/bin/env python3
"""NBA player unders priced 2%+ better at FanDuel or Caesars than BetOnline's fair price, about an hour before tip, read TWICE (Dec 29 2026).
Top-down: judged on return at the second price. The rule is frozen (research/process/bol_all_props_1229/GO_NOGO.md, section 1):

  markets   points, rebounds, assists, threes, points+rebounds+assists; main lines only; NBA only
  reading 1 one a game, 55 to 70 minutes before tip (aimed at 65): BetOnline, FanDuel, Caesars, same player, stat and line
  fair      BetOnline posts both sides, implied prices adding to 99% to 130%; fair under = its under implied / the sum
  flag      the best of FanDuel and Caesars over both sides is an UNDER, 2.0% to 25.0% over fair
  reading 2 4 to 6 minutes later (aimed at 5): same book, same line, BetOnline read again. Still 2.0% or more = 'confirmed', else 'failed'. Both are logged
  one row a game, player and stat (the biggest edge)

GitHub starts the job (pulse.yml, every 5 minutes); the job itself holds the clock between the two readings, so a late start can only cost a reading 1, never
bend the 5 minutes. A game whose reading 1 was missed is logged as missed.
Odds API cost: 5 credits a reading (5 markets, 3 books = 1 region), a second reading only for a game with a flag: 5 to 10 a game, 40 to 80 on a normal day, 150
at most on a 15-game day. The key is the job's existing secret ODDS_API_KEY; it is never printed.
Writes data/state/nba_unders_live.json (today's rows; the Mac reads it) and data/state/nba_unders.jsonl (every flag, graded later; bet_log reads it).
Usage: python3 sharp/nba_unders.py run      (env ODDS_API_KEY; NBA_UNDERS_NO_PUSH=1 = no commit)"""
import datetime as dt, json, os, re, subprocess, sys, time, unicodedata, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
SD = os.path.join(ROOT, 'data', 'state'); LIVE = os.path.join(SD, 'nba_unders_live.json'); LOG = os.path.join(SD, 'nba_unders.jsonl')
API = 'https://api.the-odds-api.com/v4/sports/basketball_nba'
MARKETS = ('player_points', 'player_rebounds', 'player_assists', 'player_threes', 'player_points_rebounds_assists')
STAT = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes', 'player_points_rebounds_assists': 'pra'}
WORD = {'points': 'points', 'rebounds': 'rebounds', 'assists': 'assists', 'threes': 'threes', 'pra': 'points+rebounds+assists'}
REF = 'betonlineag'; BOOKS = {'fanduel': 'FanDuel', 'williamhill_us': 'Caesars'}      # DraftKings never
LANE = 'nba_unders_bol'
READ1 = (55, 70); AIM = 65; GAP_S = 300; GAP_OK = (240, 360)      # minutes before tip; seconds between the readings
EDGE = (0.02, 0.25); HOLD_SUM = (0.99, 1.30)
HIGH = {'points': 24.5, 'rebounds': 9.5, 'assists': 7.5, 'threes': 3.5, 'pra': 34.5}      # a tag for later reading only, never a filter
RUN_MIN = 52; AHEAD_MIN = 75


def utc(): return dt.datetime.now(dt.timezone.utc)
def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')
def ts(s): return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))


def get(url):
    """JSON, or None after three tries. The key is in the url, so no error text is ever printed."""
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sharp-tracker'}), timeout=20) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            print(f'[nba_unders] HTTP {e.code}')
            if e.code in (401, 404, 422): return None
        except Exception as e: print(f'[nba_unders] read failed: {type(e).__name__}')
        time.sleep(2 * (i + 1))
    return None


def slug(player):
    s = unicodedata.normalize('NFKD', player or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def price(x):
    try: p = float(x)
    except (TypeError, ValueError): return None
    return p if 1.01 < p <= 101 else None


def quotes(d):
    """{(stat, player, line): {book: [over, under, last update]}} from one event-odds answer. The first price of a side counts, as in the study."""
    Q = {}
    for b in (d or {}).get('bookmakers') or []:
        for m in b.get('markets') or []:
            if m.get('key') not in STAT: continue
            for o in m.get('outcomes') or []:
                if o.get('name') not in ('Over', 'Under') or o.get('point') is None or not o.get('description') or o.get('price') is None: continue
                q = Q.setdefault((STAT[m['key']], o['description'], float(o['point'])), {}).setdefault(b['key'], [None, None, m.get('last_update') or b.get('last_update')])
                i = 0 if o['name'] == 'Over' else 1
                if q[i] is None: q[i] = o['price']
    return Q


def fair(q):
    """(fair over, fair under) from BetOnline's two prices, or None."""
    v = q.get(REF) or [None, None, None]; a, b = price(v[0]), price(v[1])
    if a is None or b is None: return None
    s = 1 / a + 1 / b
    return ((1 / a) / s, (1 / b) / s) if HOLD_SUM[0] <= s <= HOLD_SUM[1] else None


def flags(Q):
    """Reading 1: the flags of one game, one a player and stat."""
    best = {}
    for (stat, player, line), q in Q.items():
        f = fair(q)
        if not f: continue
        c = [(f[i] * price(q[b][i]) - 1, price(q[b][i]), b, i) for b in BOOKS if b in q for i in (0, 1) if price(q[b][i]) is not None]
        if not c: continue
        e, p, b, i = max(c)
        if i != 1 or not EDGE[0] <= e <= EDGE[1]: continue
        k = (stat, slug(player))
        if k not in best or e > best[k]['edge1']:
            best[k] = dict(player=player, stat=stat, line=line, side='under', book_key=b, book=BOOKS[b], price1=p, edge1=round(e, 5), fair1=round(f[1], 5), quotes1=q)
    return list(best.values())


def recheck(r, Q):
    """Reading 2 of one flag: same book, same line. -> (state, dict)."""
    q = Q.get((r['stat'], r['player'], float(r['line']))) or {}; f = fair(q); p = price((q.get(r['book_key']) or [None, None])[1]); out = dict(quotes2=q)
    if p is None: return 'failed', dict(out, why='the line is gone at ' + r['book'])
    out['price2'] = p
    if not f: return 'failed', dict(out, why='BetOnline no longer posts both sides of this line')
    e = f[1] * p - 1; out.update(fair2=round(f[1], 5), edge2=round(e, 5))
    if e < EDGE[0]: return 'failed', dict(out, why=f'edge {100 * e:.1f}% at the second reading')
    if e > EDGE[1]: return 'failed', dict(out, why=f'edge {100 * e:.0f}%: looks like a wrong price')
    return 'confirmed', out


def load(path=LOG):
    out = {}
    if os.path.exists(path):
        with open(path) as f:
            for l in f:
                try: r = json.loads(l)
                except ValueError: continue
                if isinstance(r, dict) and r.get('key'): out[r['key']] = r
    return out


def save(rows, games, now, log=LOG, live=LIVE):
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log + '.tmp', 'w') as f:
        for r in rows.values(): f.write(json.dumps(r, separators=(',', ':')) + '\n')
    os.replace(log + '.tmp', log)
    today = [r for r in rows.values() if ts(r['start']) > now - dt.timedelta(hours=12)]
    with open(live + '.tmp', 'w') as f: json.dump(dict(built=iso(now), rule='nba unders v BetOnline, frozen Dec 29', games=games, rows=today), f, separators=(',', ':'))
    os.replace(live + '.tmp', live)


class Net:
    """Every outside call, so a test can stand in for it."""
    def __init__(self): self.key = os.environ.get('ODDS_API_KEY') or ''; self.fd = {}
    def events(self): return get(f'{API}/events?apiKey={self.key}')
    def odds(self, eid): return get(f"{API}/events/{eid}/odds?apiKey={self.key}&bookmakers={REF},{','.join(BOOKS)}&markets={','.join(MARKETS)}&oddsFormat=decimal")
    def espn(self, e):
        from sharp.props_live import espn_event
        return espn_event('nba', e['home_team'], e['away_team'], ts(e['commence_time']))
    def favdog(self, e, player):
        from sharp.props_paper_1217 import threes_favdog
        return threes_favdog(get, 'https://api.the-odds-api.com/v4', self.key, e, ts(e['commence_time']), player, self.fd)
    def push(self, msg):
        if os.environ.get('NBA_UNDERS_NO_PUSH'): return False
        g = lambda *a: subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True)
        g('add', *[f for f in ('data/state/nba_unders_live.json', 'data/state/nba_unders.jsonl') if os.path.exists(os.path.join(ROOT, f))])
        if g('diff', '--cached', '--quiet').returncode == 0: return False
        g('commit', '-q', '-m', msg)
        for i in range(6):
            if g('pull', '-q', '--rebase', '-X', 'theirs', '--no-tags', 'origin', 'main').returncode == 0 and g('push', '-q').returncode == 0: return True
            g('rebase', '--abort'); time.sleep(1 + i)
        raise RuntimeError('push to main failed six times')


def due(events, games, now):
    """Games whose first reading is due now, and those whose window is gone."""
    go, missed = [], []
    for e in events:
        m = (ts(e['commence_time']) - now).total_seconds() / 60
        if e['id'] in games or m > AIM + 0.25 or m <= 0: continue
        (go if m >= READ1[0] else missed).append(e)
    return go, missed


def step(net, S, now_fn):
    """One look: first readings that are due, second readings that are due. True = something to push."""
    now = now_fn(); ch = False
    go, missed = due(S['events'], S['games'], now)
    for e in missed: S['games'][e['id']] = dict(game=f"{e['away_team']} @ {e['home_team']}", start=e['commence_time'], missed='reading 1 not taken 55 to 70 minutes before tip'); ch = True
    for e in go:
        d = net.odds(e['id']); t = now_fn(); m = (ts(e['commence_time']) - t).total_seconds() / 60
        if d is None and m > READ1[0] + 1: continue                      # tried again on the next look, while the window lasts
        g = S['games'][e['id']] = dict(game=f"{e['away_team']} @ {e['home_team']}", start=e['commence_time'], t1=iso(t), mins1=round(m, 1), flags=0); ch = True
        if d is None: g['missed'] = 'the prices could not be read'; continue
        if d.get('commence_time') and abs((ts(d['commence_time']) - ts(e['commence_time'])).total_seconds()) > 60: g['missed'] = 'the start time moved'; continue
        F = flags(quotes(d)); g['flags'] = len(F); g['bol'] = sum(1 for q in quotes(d).values() if fair(q))
        if not F: continue
        try: espn = net.espn(e)
        except Exception: espn = None
        g['event_id'] = espn
        for r in F:
            k = f"pbu:{espn or e['id']}:{slug(r['player'])}.{r['stat']}"
            tags = ['high line'] if r['line'] >= HIGH[r['stat']] else []
            if k not in S['rows']:
                S['rows'][k] = dict(key=k, lane=LANE, odds_id=e['id'], event_id=espn, game=g['game'], start=e['commence_time'], state='pending', t1=iso(t), mins1=g['mins1'], tags=tags, won=None, **r)
    for k, r in S['rows'].items():
        if r['state'] != 'pending': continue
        gap = (now_fn() - ts(r['t1'])).total_seconds()
        if gap < GAP_S: continue
        if gap > GAP_OK[1]: r.update(state='failed', why=f'second reading came {gap / 60:.1f} minutes later, not 4 to 6'); ch = True; continue
        q2 = S['second'].get(r['odds_id'])
        if q2 is None or q2[0] < r['t1']:
            d = net.odds(r['odds_id'])
            if d is None:
                if gap > GAP_OK[1] - 25: r.update(state='failed', why='the second reading could not be read'); ch = True
                continue
            q2 = S['second'][r['odds_id']] = (iso(now_fn()), quotes(d))
        gap = (ts(q2[0]) - ts(r['t1'])).total_seconds()
        st, x = recheck(r, q2[1]) if GAP_OK[0] <= gap <= GAP_OK[1] else ('failed', dict(why=f'second reading came {gap / 60:.1f} minutes later, not 4 to 6'))
        r.update(state=st, t2=q2[0], gap_s=round(gap), mins2=round((ts(r['start']) - ts(q2[0])).total_seconds() / 60, 1), **x); ch = True
    return ch


def tag_threes(net, S):
    """After the push, for later reading only: is the player's team the underdog (threes)?"""
    ch = False
    for r in S['rows'].values():
        if r['stat'] != 'threes' or 'favdog' in r or r['state'] == 'pending' or not r.get('t2'): continue
        e = next((e for e in S['events'] if e['id'] == r['odds_id']), None)
        if e is None: continue
        try: r['favdog'] = net.favdog(e, r['player'])[0]
        except Exception: r['favdog'] = None
        if r['favdog'] == 'dog': r['tags'] = r.get('tags', []) + ['underdog threes']
        ch = True
    return ch


def grade(rows, now, fetch=None):
    """Box-score results, 3.5 hours after the start. -> how many were settled."""
    todo = [r for r in rows.values() if r.get('won') is None and r.get('event_id') and ts(r['start']) < now - dt.timedelta(hours=3.5)]
    if not todo: return 0
    import sharp.player_match as PM
    from sharp.props_test import stat, summary_same_game
    fetch = fetch or get; box = {}; n = 0; fix = PM.fixes()
    for r in todo:
        k = r['event_id']
        if k not in box:
            d = fetch(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={k}')
            done = ((((d or {}).get('header') or {}).get('competitions') or [{}])[0].get('status') or {}).get('type', {}).get('completed')
            box[k] = PM.GameBox(d, 'nba', fetch, now, fix) if done and summary_same_game(d, r['start']) else None
        if box[k] is None: continue
        mk = next(m for m, s in STAT.items() if s == r['stat'])
        st, p = box[k].look(dict(r, sport='nba', market=mk, espn=k))
        if st in ('hold', 'wait'): continue
        if p is None: r['won'] = 'void'; n += 1; continue
        v = stat('nba', mk, p)
        if v is None: continue
        r['actual'] = v; r['won'] = 0.5 if v == r['line'] else 1 if v < r['line'] else 0; n += 1
    return n


def loop(net, now_fn=utc, sleep_fn=time.sleep, minutes=RUN_MIN):
    """The job: grade, then stay while a game tips inside AHEAD_MIN minutes or a second reading is owed."""
    now = now_fn(); end = now + dt.timedelta(minutes=minutes); S = dict(rows=load(), games={}, events=[], second={})
    try:
        with open(LIVE) as f: S['games'] = {k: g for k, g in (json.load(f).get('games') or {}).items() if ts(g['start']) > now - dt.timedelta(hours=12)}
    except Exception: pass
    if grade(S['rows'], now): save(S['rows'], S['games'], now); net.push(f'nba unders graded {iso(now)}')
    ev = net.events()
    if ev is None: raise RuntimeError('the list of NBA games could not be read')
    S['events'] = ev; reads = 0
    while True:
        now = now_fn(); owed = [r for r in S['rows'].values() if r['state'] == 'pending']
        ahead = [e for e in S['events'] if e['id'] not in S['games'] and 0 < (ts(e['commence_time']) - now).total_seconds() / 60 <= AHEAD_MIN]
        if not owed and (not ahead or now >= end): break                  # an owed second reading is always taken before the job ends
        if step(net, S, now_fn):
            reads += 1; save(S['rows'], S['games'], now_fn()); net.push(f'nba unders {iso(now_fn())}')
            if tag_threes(net, S): save(S['rows'], S['games'], now_fn()); net.push(f'nba unders tags {iso(now_fn())}')
        sleep_fn(5)
    print(f"[nba_unders] games {len(S['games'])}, rows today {sum(1 for r in S['rows'].values() if ts(r['start']) > now - dt.timedelta(hours=12))}, pushes {reads}")
    return S


def bet_rows(path=LOG):
    """Board rows for bet_log: confirmed flags only. Paper rows in every rule there, like the other test lane (sharp/probe_lanes.py)."""
    from sharp import book_filter as BF
    out = []
    for r in load(path).values():
        if r.get('state') != 'confirmed' or not price(r.get('price2')) or not r.get('event_id'): continue
        won = r.get('won')
        out.append(dict(id=r['key'], src='paper', cat='paper P', rule=LANE, sport='nba', event_id=str(r['event_id']), game=r['game'], start=iso(ts(r['start'])), market='prop_' + next(m for m, s in STAT.items() if s == r['stat']).replace('player_', ''),
                        side='under', line=r['line'], flagged=r['t2'], venue={'FanDuel': 'FD'}.get(r['book'], r['book']), price=round(1 / r['price2'], 4), won=won if won in (0, 0.5, 1) else None,
                        bet=f"{r['player']} under {r['line']:g} {WORD[r['stat']]} (test)", player=r['player'], probe=True, probe_lane=LANE,
                        px=BF.props_px({b: price((q or [None, None])[1]) for b, q in (r.get('quotes2') or {}).items() if b in BOOKS}, r['t2'], read=('FD', 'Caesars')),      # 12/29: both books' prices, for the book selector
                        probe_label='test', tags_test=r.get('tags') or [],
                        paper_only=False, lane_note='Two readings 5 minutes apart, both 2%+ over BetOnline\'s fair price. A small test, read again at 100 bets.',
                        **({'excluded': 'void: did not play'} if won == 'void' else {})))
    return out


if __name__ == '__main__':
    if sys.argv[1:] != ['run']: sys.exit(__doc__)
    if not os.environ.get('ODDS_API_KEY'): sys.exit('ODDS_API_KEY is not set')
    loop(Net())
