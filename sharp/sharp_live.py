#!/usr/bin/env python3
"""Sharp-account flags for the Today page (Sean, 11/2: follow the sharps, but do not flag 100 games; tell me if a sharp comes in on the
other side after I have a position).

Input: data/polymarket/sharp_fills.jsonl (loggers/poly_sharps.py, every 5 minutes). Per upcoming game market:
  FLAG    the first moment a top-50 account (or, from 11/2, a top-200 account also in that sport's own top 50: the strongest tier in
          docs/flow_volume_2026-11-02.md) bets a side, or two different top-200 accounts are on the same side, with no top-200
          account on the other side yet. Backtest (holdout Sep 1 to Nov 1, entry 5 minutes after, data/research/sharp_accounts_filters.json):
          about 8-9 games a day, +0.96 pts CLV (z 7.4) vs +0.78 for every single top-200 bet (19 games a day).
  OTHER SIDE  after a flag, a top-200 account bets the other side. Backtest: holding still averaged +1.12 pts CLV vs +0.89 locked in by
          getting out at the mid 5 minutes later (194 cases), so the default is to hold; the row says so, with the current price to get out.
  Accounts on both sides before any flag: no flag (head-to-head at T-15m had no edge either way).
Price: the current best ask on the flagged side from the Polymarket CLOB (what a follower pays now), next to what the sharps paid.
Kalshi warning (moneylines): if Kalshi's price has moved 4+ points against the flagged side since its first two-sided price
(data/state/flow_live.json moves), the row is marked "Kalshi against". Until 11/24 that held the flag; from 11/24 (Sean) it is a
shown warning, not a block, for games starting from 2026-11-24 19:00Z (re-read 12/8). Backtest (top 200, 5 minutes behind,
moneylines since September): CLV +1.10 when Kalshi had moved 4+ the same way, +0.99 under 4, +0.24 when 4+ against.
Paper log: data/state/sharp_paper.jsonl, one row per flag at the ask when first seen; graded after the game on the result (Gamma) and on
CLV vs Polymarket's two-sided close (public trade tape). Writes data/state/sharp_accounts.json.
Usage: python3 sharp/sharp_live.py"""
import os, sys, re, json, time, math, datetime as dt, urllib.request, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'loggers'))
import polydata                      # Data API v2 (v1 retired 11/2)
from sharp import meta_store         # 12/9: _sharp_meta.json is hot file + dated parts
from sharp.teammatch import hit as team_hit, side as team_side   # 11/7: whole-name team matching (the 'St' bug)
FILLS = os.path.join(ROOT, 'data', 'polymarket', 'sharp_fills.jsonl'); OUT = os.path.join(ROOT, 'data', 'state', 'sharp_accounts.json')
PAPER = os.path.join(ROOT, 'data', 'state', 'sharp_paper.jsonl'); META = os.path.join(ROOT, 'data', 'polymarket', '_sharp_meta.json')
NOW = time.time(); TOP_RANK = 50; TWO = 2
LEAGUES = {'nfl', 'nba', 'nhl', 'cfb', 'cbb', 'mlb', 'wnba', 'epl', 'bun', 'ucl', 'mls'}   # cbb added 11/2: top 200 +0.39 CLV (z 3.0) on 2025-26


def g(u):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker'}), timeout=20))
        except Exception: time.sleep(1 + i)
    return None


def epoch(s): return dt.datetime.fromisoformat(s.replace(' ', 'T').replace('+00', '+00:00').replace('Z', '+00:00')).timestamp()


def bet_text(r, side):
    """'Celtics -6.5', 'Over 220.5', 'Magic ML'. Polymarket spread questions name the team the line belongs to: 'Spread: Celtics (-6.5)'."""
    if set(r.get('outcomes') or []) == {'Yes', 'No'}: return f"{(r.get('q') or '').rstrip('?')}: {side}"     # soccer: one yes/no market per team
    if r['mtype'] == 'ml': return f"{side} ML"
    if r['mtype'] == 'total': return f"{side} {r['line']}"
    m = re.search(r':\s*(.+?)\s*\(([-+]?[\d.]+)\)', r.get('q') or '')
    if m:
        team, ln = m.group(1), float(m.group(2))
        mine = ln if side.lower().startswith(team.lower()[:6]) or team.lower().startswith(side.lower()[:6]) else -ln
        return f"{side} {mine:+g}"
    return f"{side} spread {r.get('line')}"


def ask(token):
    b = g(f"https://clob.polymarket.com/book?token_id={token}") or {}
    a = [float(x['price']) for x in b.get('asks') or []]
    return min(a) if a else None


def close_mid(cond, start):
    """Polymarket two-sided close from the public tape (last yes-buy and last no-buy before the start, within 2h), yes = outcome 0."""
    T = polydata.trades(condition=cond, limit=500, max_rows=1500)
    meta = meta_store.load(META).get(cond) or {}; o0 = (meta.get('outcomes') or [None])[0]
    ly = ln = None
    for t in sorted(T, key=lambda t: t['timestamp']):
        if t['timestamp'] >= start: break
        p = float(t['price']); is0 = t.get('outcome') == o0; buy = t['side'] == 'BUY'
        py = p if is0 else 1 - p
        if is0 == buy: ly = (t['timestamp'], py)
        else: ln = (t['timestamp'], py)
    if ly and ln and abs(ly[0] - ln[0]) <= 7200: return (ly[1] + ln[1]) / 2
    return None


ALERTS = os.path.join(ROOT, 'data', 'state', 'sharp_alerts.json')


def ntfy(title, msg, click, tags, prio='high'):
    topic = os.environ.get('NTFY_TOPIC')
    if not topic: return False
    req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=msg.encode('utf-8'), method='POST',
                                 headers={'Title': title.encode('ascii', 'ignore').decode(), 'Click': click, 'Tags': tags, 'Priority': prio})
    try: urllib.request.urlopen(req, timeout=15); return True
    except Exception as e: print(f"[sharp_live] ntfy failed: {e}"); return False


try:
    from sharp.lane_tiers import NO_ALERT_LANES as _NO_ALERT    # 12/16: lanes that log but never push (sharp A nhl, nba_momentum, tennis_hot_fav)
except Exception:
    _NO_ALERT = {'sharp A nhl', 'nba_momentum', 'tennis_hot_fav'}


def alerts(rows):
    """Phone push (ntfy, topic in the NTFY_TOPIC repo secret) when a flag first appears, and when a sharp later takes the other side of
    a flag already pushed. Not pushed: when the ask is already 5c+ above what the sharps paid (edge gone). 11/24 (Sean): a Kalshi 4+ move
    against no longer stops the push; the push carries a warning line instead.
    The first run with no state only records what is on the board, so nothing old is pushed."""
    first = not os.path.exists(ALERTS)
    st = json.load(open(ALERTS)) if not first else {}
    c = lambda x: f"{100 * x:.0f}c" if x is not None else '?'
    for r in rows:
        if epoch(r['start']) <= NOW: continue
        s = st.setdefault(r['cond'], {})
        when = dt.datetime.fromisoformat(r['start'].replace('Z', '+00:00')).astimezone(__import__('zoneinfo').ZoneInfo('America/New_York')).strftime('%a %-I:%M %p ET')
        if f"sharp {r.get('grade')} {(r.get('sport') or '').lower()}" in _NO_ALERT: continue   # 12/16 (Sean, go 1-3): e.g. sharp A NHL logs, never pushes
        if 'flag' not in s:
            ok = r['status'] in ('live', 'other side') and not r.get('kalshi_against') and not r.get('cancel') and r.get('ask') is not None and r['ask'] - r['paid'] <= 0.05   # 11/24 4:40 PM: Kalshi against cancels again, so no push
            if ok and not first:
                # 11/18 (Sean): for CFB only rows on the board are bets; a CFB sharp push is marked as a lean, not a bet
                nb = 'NOT A BET (CFB lean, only board rows are bets). ' if (r.get('sport') or '').lower() == 'cfb' else ''
                try:                                                  # 12/19 [sharp tracked]: tracked lanes are counted, never bet
                    from sharp import lane_tiers as _LT
                    if _LT.is_tracked(f"sharp {r.get('grade')} {(r.get('sport') or '').lower()}"): nb = 'TRACKED, NOT A BET (counted in the record only). '
                except Exception: pass
                kw = f"WARNING: Kalshi moved {r['kalshi_against'].get('move')} pts the other way. " if r.get('kalshi_against') else ''
                ntfy(f"{('Tracked, not a bet' if nb.startswith('TRACKED') else 'CFB lean, not a bet') if nb else 'Sharp'}: {r['bet']}", f"{nb}{kw}{r['title']} · {when}\n{r['n_accounts']} sharp account{'s' if r['n_accounts'] != 1 else ''}, ${r['usd']:,}\nSharps paid {c(r['paid'])}, ask now {c(r['ask'])}",
                     r['link'], 'chart_with_upwards_trend')
            s['flag'] = int(NOW) if ok or first else None
            if not (ok or first): del st[r['cond']]
        if first and r['status'] == 'other side': s['other'] = int(NOW)       # already on the board: record, do not push
        elif r['status'] == 'other side' and s.get('flag') and 'other' not in s:
            o = r['other']
            if not first:
                ntfy(f"Sharp on the other side: {r['bet']}", f"{'NOT A BET (CFB lean). ' if (r.get('sport') or '').lower() == 'cfb' else ''}{r['title']} · {when}\n{o['n_accounts']} sharp account{'s' if o['n_accounts'] != 1 else ''} bet the other side (${o['usd']:,}). "
                     f"Backtest: holding still beat getting out (+1.12 vs +0.89 pts).{' Sell about ' + c(r['exit_bid']) + '.' if r.get('exit_bid') else ''}",
                     r['link'], 'warning', 'default')
            s['other'] = int(NOW)
    st = {k: v for k, v in st.items() if v.get('flag') and NOW - v['flag'] < 10 * 86400}
    json.dump(st, open(ALERTS, 'w'))


def by_event(F):
    """Top-200 Polymarket accounts per upcoming game x full-game market, keyed 'event_id|market' with our schedule's sides
    (home / away / over / under): {side: {n, best_rank, usd}}. Matched by start time (within 15 min) and team nicknames in the
    Polymarket title; soccer yes/no markets are not mapped. Used by the system-bet tags and the watch's third evidence family."""
    sched = {}
    for sp in ('nfl', 'nba', 'nhl', 'cfb', 'cbb', 'soccer', 'mlb', 'wnba'):
        try: sched.update(json.load(open(os.path.join(ROOT, 'data', sp, 'schedule.json'))))
        except Exception: pass
    nick = lambda t: (((t or {}).get('shortDisplayName') or (t or {}).get('name') or (t or {}).get('displayName') or '').lower().split() or [''])[-1]
    idx = collections.defaultdict(list)
    for cond, L in F.items(): idx[round(epoch(L[0]['start']) / 900)].append(L)
    out = {}
    for ev, e in sched.items():
        try: st = epoch(e['start'].replace('Z', '+00:00'))
        except Exception: continue
        if st <= NOW: continue
        A, H = e.get('away_team'), e.get('home_team')
        if not A or not H: continue
        D = collections.defaultdict(lambda: collections.defaultdict(dict))
        for k in (round(st / 900) - 1, round(st / 900), round(st / 900) + 1):
            for L in idx.get(k, []):
                r0 = L[0]; t = (r0.get('title') or '').lower()
                if abs(epoch(r0['start']) - st) > 900 or not team_hit(A, t) or not team_hit(H, t): continue
                for r in L:
                    b = r['bet'].lower()
                    side = b if r0['mtype'] == 'total' else team_side(A, H, b)
                    if side in ('home', 'away', 'over', 'under') and r.get('rank') is not None: D[r0['mtype']][side].setdefault(r['w'], r)   # top-200 only: specialists are logged, never counted (11/4)
        for mk, sides in D.items():
            out[f"{ev}|{mk}"] = {sd: dict(n=len(W), best_rank=min(r['rank'] for r in W.values()), usd=round(sum(r['usd'] for r in W.values()))) for sd, W in sides.items()}
    return out


def sys_tags(BE):
    """Tag each open system bet (data/state/system_fired.json) with the top-200 accounts on the same full-game market (by_event):
    with (same side) / against (other side). First-half and period bets are tagged against the full-game market. The first time a bet is tagged, the tag is appended to
    data/state/sys_sharp_tags.jsonl so agreement can be graded against the bet's result later."""
    try: fired = json.load(open(os.path.join(ROOT, 'data', 'state', 'system_fired.json')))
    except Exception: return {}
    OTH = {'home': 'away', 'away': 'home', 'over': 'under', 'under': 'over'}; out = {}
    for k, f in fired.items():
        base = re.sub(r'^(1h|1q|1p)_', '', f['market'])          # 11/2 (Sean): first-half / period leans are tagged against the full-game market
        if not f.get('fill_id') or f.get('void') or base not in ('ml', 'spread', 'total'): continue
        x = BE.get(f"{k.split(':')[0]}|{base}")
        if not x: continue
        w, ag = x.get(f['side']), x.get(OTH.get(f['side']))
        if w or ag: out[k] = {'with': w, 'against': ag}
    log = os.path.join(ROOT, 'data', 'state', 'sys_sharp_tags.jsonl'); seen = set()
    if os.path.exists(log):
        for l in open(log):
            try: seen.add(json.loads(l)['key'])
            except Exception: pass
    with open(log, 'a') as fh:
        for k, v in out.items():
            if k not in seen: fh.write(json.dumps(dict(key=k, fill_id=fired[k]['fill_id'], ts=dt.datetime.fromtimestamp(NOW, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), **v)) + '\n')
    # 11/4 (Sean: "I'm placing some of these and they get wiped out by a late sharp buy on the other side"): phone push the first time
    # sharp accounts show up against an open system bet after it fired, so a hedge is a choice rather than a surprise. One push per bet.
    try: st = json.load(open(ALERTS)) if os.path.exists(ALERTS) else {}
    except Exception: st = {}
    for k, v in out.items():
        ag = v.get('against'); f = fired[k]
        if not ag or f.get('void'): continue
        key = 'sys:' + f['fill_id']
        if key in st: continue
        if k.split(':')[1] in _NO_ALERT: continue                  # 12/16 (Sean, go 1-3): e.g. nba_momentum logs, never pushes
        st[key] = dict(flag=int(NOW), other=int(NOW))
        if os.path.exists(ALERTS):          # not on the very first run (would push everything already on the board)
            ev = k.split(':')[0]; ttl = f"{f.get('side', '')} {f['market']} {f.get('line') if f.get('line') is not None else ''}".strip()
            ntfy(f"Sharps against your system bet: {ttl}", f"{k.split(':')[1]} · fired {f.get('ts', '')[:16].replace('T', ' ')}Z\n{ag['n']} sharp account{'s' if ag['n'] != 1 else ''} on the other side, ${ag['usd']:,} (best rank {ag['best_rank']}){' · ' + str(v['with']['n']) + ' with' if v.get('with') else ''}",
                 f"https://szerillo.github.io/sharp-tracker/?tab=today", 'warning', 'default')
    try: json.dump(st, open(ALERTS, 'w'))
    except Exception: pass
    return out


def conflicts(rows):
    """Mark flags that any other live watch signal opposes (Sean, 11/2: only no-conflict flags): big vs small money, a Kalshi 4+ move
    or a Kalshi bet-back on the other side of the same game x market (data/state/flow_live.json). Such flags are not pushed and show
    as Mixed on the page."""
    try: FLv = json.load(open(os.path.join(ROOT, 'data', 'state', 'flow_live.json')))
    except Exception: return
    opp = collections.defaultdict(set)
    for r in FLv.get('rows') or []:
        if r.get('divergent') and r.get('show') is not False: opp[(r['event_id'], r['market'])].add(('big money', r['big_side']))
    for r in FLv.get('moves') or []: opp[(r['event_id'], r['market'])].add(('Kalshi move', r['side']))
    for r in (FLv.get('steam') or {}).get('rows') or []:
        if r.get('state') == 'reversed': opp[(r['event_id'], r['market'])].add(('Kalshi bet back', r['rev_side']))
    for r in rows:
        if not r.get('event_id'): continue
        against = sorted({k for k, sd in opp.get((r['event_id'], r['mtype']), ()) if sd != r.get('side_std')})
        if against: r['conflict'] = against
        # 11/24 7:10 PM (Sean via Kirk): only a Kalshi move against (and a system on the other side, on the page) cancels a sharp flag;
        # big money, bet back, sharp move, sharp accounts and sharp flags against are shown, not holds. 'cancel' carries what cancels.
        r['cancel'] = [k for k in against if k == 'Kalshi move'] or None
        r['money_with'] = ('big money', r.get('side_std')) in opp.get((r['event_id'], r['mtype']), ())
    for r in rows: r['grade'] = grade(r)


def grade(r):
    """Sean, 11/2 (sharp/account_count.py): A = a sport-proven account flagged it (0.5u); B = any other flag (0.25u); 'watch' = an NBA flag
    with a single account (-0.39 CLV on 31 in the walk-forward test).
    12/6 (Sean via Kirk, docs/research/JOINT_SIGNALS_2026-12-05.md): big money on the same side no longer makes a flag A. It is a crowding
    caution (joint lift -5.7 pts), never a reason to bet or size up; 'money_with' stays on the row as a label."""
    if r.get('sport') == 'nba' and (r.get('n_accounts') or 0) < 2: return 'watch'
    return 'A' if r.get('proven') else 'B'


SIZE = 0.25        # sharp signals: grade A 0.5u, B and NBA-single watch rows 0.25u (Sean, 11/2); to WIN over 50%, to RISK on plus money
GSIZE = {'A': 0.5}


def units(p, won, size=SIZE):
    """Result in Sean's units for a bet at implied cost p: size to win when p > 0.5, size to risk otherwise."""
    if p > 0.5: return round(size if won else -size * p / (1 - p), 3)
    return round(size * (1 - p) / p if won else -size, 3)


VENUE_MAX_AGE_MIN = 45     # 12/25: same limit the bet log uses for a price (bet_log.MAX_AGE)


def board_age(at, now=None):
    """(minutes old, stale) for a board's price time. 12/25 (sharp tool check): the venue prices and the fair attached to a new flag come
    from dashboard_<sport>.json, which the tracker job rebuilds hourly from 9 AM to 9 PM ET and takes ~40 minutes to build. Over the last
    30 days they were 67 minutes old at the median when the flag was logged, 10+ hours for one flag in ten (overnight), with nothing on the
    row saying so; the 'paid less than fair' badge and the record 'at the venue price' were built on them. An unreadable time counts as stale."""
    try: age = ((NOW if now is None else now) - epoch(at)) / 60
    except Exception: return None, True
    return round(age, 1), not (-5 <= age <= VENUE_MAX_AGE_MIN)


_BOARD = {}
def venue_prices(r, board=None):
    """Best bettable price per venue (Novig, Kalshi with fee, FD, Caesars, DK) for the flagged side, from the tracker's latest board
    (data/state/dashboard_<sport>.json, rebuilt every run of the tracker; its prices can be up to ~30 minutes old). None when the game or
    the exact line is not on the board (Polymarket soccer yes/no markets never match: 'No' is a double chance)."""
    sp, ev, side = r.get('sport'), r.get('event_id'), r.get('side_std')
    if not (sp and ev and side): return None
    B = board
    if B is None:
        if sp not in _BOARD:
            try: _BOARD[sp] = json.load(open(os.path.join(ROOT, 'data', 'state', f'dashboard_{sp}.json')))
            except Exception: _BOARD[sp] = {}
        B = _BOARD[sp]
    num = re.findall(r'[-+]?\d+(?:\.\d+)?', r.get('bet') or '')
    line = float(num[-1]) if r.get('mtype') in ('spread', 'total') and num else None
    for g_ in B.get('board') or []:
        if str(g_.get('event_id')) != str(ev): continue
        for m in g_.get('markets') or []:
            if m['market'] != r.get('mtype') or m['side'] != side or (line is not None and m.get('line') != line) or (line is None and m.get('line') not in (None, 0)): continue
            q = {b['venue']: round(b['cost'], 4) for b in m.get('best') or []}
            if not q: return None
            out = dict(at=g_.get('priced_at') or B.get('built'), fair=m.get('fair'), q=q)
            if board is None: out['age_min'], out['stale'] = board_age(out['at'])     # 12/25: live path only (a backfill passes the board of that moment)
            return out
    return None


def inside_fair(a, vp):
    """True / False when the ask is under / over the board's fair for the side; None when there is no fair or the board is too old to say (12/25)."""
    fair_ = (vp or {}).get('fair')
    if fair_ is None or a is None or (vp or {}).get('stale'): return None
    return a < fair_


def fill_inside_fair(rows, paper):
    """Already-logged flags: keep the inside-fair read from when they were logged (the paper row), else read the board now, under the same
    age limit (12/25 review: without it the badge a stale board was refused at the flag came back on the next run, 5 minutes later)."""
    PF = {p['cond']: p for p in paper}
    for row in rows:
        if 'inside_fair' in row: continue
        pr = PF.get(row.get('cond'))
        if pr and pr.get('inside_fair') is not None: row['inside_fair'] = pr['inside_fair']; row['fair_board'] = (pr.get('venues') or {}).get('fair'); continue
        vp = venue_prices(row) if row.get('event_id') and row.get('side_std') else None
        row['fair_board'] = (vp or {}).get('fair'); row['inside_fair'] = inside_fair(row.get('ask') or row.get('price'), vp)


def venue_quotes(p):
    """Venue prices a paper row may be graded at: none when the board they came from was stale at the flag (12/25). DK is left out (low limits)."""
    v = p.get('venues') or {}
    if v.get('stale'): return {}
    return {k: c for k, c in (v.get('q') or {}).items() if k != 'DK'}


_SCHED = None


def map_rows(rows):
    """Attach our schedule's game (event_id, sport, teams, start) and side (home / away / over / under) to each flag, the same way
    by_event matches (start within 15 min, team nicknames in the Polymarket title), so the page can merge flags into the watch."""
    # 11/7: the schedules are loaded and their start times parsed once per process (the bet tracker calls this once per flag, and
    # reloading every sport's schedule each time pushed the signals job past its 20-minute limit)
    global _SCHED
    if _SCHED is None or _SCHED[0] != ROOT:
        sc = {}
        for sp in ('nfl', 'nba', 'nhl', 'cfb', 'cbb', 'soccer', 'mlb', 'wnba'):
            try:
                for k, v in json.load(open(os.path.join(ROOT, 'data', sp, 'schedule.json'))).items():
                    try: t0 = epoch(v['start'].replace('Z', '+00:00'))
                    except Exception: continue
                    sc[k] = dict(v, sport=sp, _t=t0)
            except Exception: pass
        _SCHED = (ROOT, sc)
    sched = _SCHED[1]
    nick = lambda t: (((t or {}).get('shortDisplayName') or (t or {}).get('name') or (t or {}).get('displayName') or '').lower().split() or [''])[-1]
    for r in rows:
        st = epoch(r['start']); t = (r.get('title') or '').lower(); b = (r.get('side') or '').lower()
        for ev, e in sched.items():
            if abs(e['_t'] - st) > 900: continue
            A, H = e.get('away_team'), e.get('home_team')
            if not A or not H or not team_hit(A, t) or not team_hit(H, t): continue
            side = b if r['mtype'] == 'total' else team_side(A, H, b)
            if b in ('yes', 'no'):
                # 11/7: soccer "Will Brighton & Hove Albion FC win on ...?": Yes / No. The team is in the question; Yes = that team's side,
                # No (draw or loss) = 'not_home' / 'not_away', which money on that team opposes (bet_log tags)
                mq = re.match(r'^will (.+?) win', (r.get('q') or r.get('bet') or '').lower())
                ts = team_side(A, H, mq.group(1)) if mq else None
                side = (ts if b == 'yes' else 'not_' + ts) if ts else None
            if side not in ('home', 'away', 'over', 'under', 'not_home', 'not_away'): break
            r.update(event_id=ev, sport=e['sport'], league=e.get('league'), away=e['away'], home=e['home'], away_name=(e.get('away_team') or {}).get('displayName'),
                     home_name=(e.get('home_team') or {}).get('displayName'), game_start=e['start'], side_std=side)
            break


def log_price_path(paper, rows):
    """12/17 (Sean, signal hunt S5): best venue price at alert +0 / 5 / 15 / 30 / 60 min to data/state/price_path (sharp/price_path.py).
    Reads only the board files venue_prices already loads and this run's asks; no network. Logging only: any failure warns once."""
    try:
        from sharp import price_path as PP
        boards = {}
        for sp in {r.get('sport') for r in rows if r.get('sport')}:
            if sp not in _BOARD:
                try: _BOARD[sp] = json.load(open(os.path.join(ROOT, 'data', 'state', f'dashboard_{sp}.json')))
                except Exception: _BOARD[sp] = {}
            boards[sp] = _BOARD[sp]
        n = PP.log_alerts(paper, rows, boards, dt.datetime.fromtimestamp(NOW, dt.timezone.utc))
        if n: print(f"[sharp_live] price path: {n} rows")
    except Exception as e:
        print(f"::warning::price path logging failed: {e} (logging only)")


def main():
    if not os.path.exists(FILLS): print('[sharp_live] no fills yet'); return
    F = collections.defaultdict(list)
    for l in open(FILLS):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('rank') and epoch(r['start']) > NOW - 6 * 3600 and (r.get('slug') or '').split('-')[0] in LEAGUES: F[r['cond']].append(r)   # specialists (rank None) are logged only
    meta = meta_store.load(META)
    paper = [json.loads(l) for l in open(PAPER)] if os.path.exists(PAPER) else []
    logged = {p['cond'] for p in paper}
    # 11/9: Polymarket lists every spread / total line as its own market, so one account laddering a game (Under 228.5, 229.5, 230.5)
    # was logged as several bets, each sized. One bet per game, market and side (Sean's one-bet-one-place rule): later lines are not logged.
    lkey = lambda slug, mt, sd: (slug, mt, sd)
    logged_k = {lkey(p['slug'], p['mtype'], p['side']) for p in paper}
    KM = []
    try: KM = [m for m in json.load(open(os.path.join(ROOT, 'data', 'state', 'flow_live.json'))).get('moves') or [] if m['market'] == 'ml']
    except Exception: pass
    def kalshi_against(title, side, start):
        """Kalshi moneyline mover for this game (same start within 15 min, team names match), moved 4+ against `side`."""
        nm = lambda x: (x or '').lower().split()[-1] if x else ''
        for k in KM:
            if abs(epoch(k['start']) - start) > 900: continue
            teams = {nm(k.get('away_name')): 'away', nm(k.get('home_name')): 'home'}
            if not any(t and t in (title or '').lower() for t in teams): continue
            mine = next((v for t, v in teams.items() if t and t in side.lower()), None)
            if mine and k['side'] != mine: return k
        return None
    rows = []
    for cond, L in F.items():
        L.sort(key=lambda r: r['ts']); m = meta.get(cond) or {}; start = epoch(L[0]['start'])
        sides = collections.defaultdict(dict); flag = None
        for r in L:
            if flag is None:
                sides[r['bet']].setdefault(r['w'], r)
                other = [s for s in sides if s != r['bet']]
                if any(sides[s] for s in other): continue          # sharps already on both sides: no flag
                accts = sides[r['bet']]
                if r['rank'] <= TOP_RANK or r.get('both') or len(accts) >= TWO: flag = dict(side=r['bet'], ts=r['ts'], trigger=r)
            else:
                sides[r['bet']].setdefault(r['w'], r)
        if not flag: continue
        side = flag['side']; opp = [r for r in L if r['bet'] != side and r['ts'] > flag['ts']]
        with_ = list(sides[side].values()); paid = sum(r['price'] * r['usd'] for r in with_) / sum(r['usd'] for r in with_)
        outs = L[0]['outcomes']; tok = (m.get('tokens') or [None, None])[outs.index(side)] if side in outs else None
        a = ask(tok) if tok and start > NOW else None
        row = dict(cond=cond, slug=L[0]['slug'], title=L[0].get('title'), mtype=L[0]['mtype'], start=dt.datetime.fromtimestamp(start, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                   bet=bet_text(L[0], side), side=side, flagged=dt.datetime.fromtimestamp(flag['ts'], dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                   why=(f"{len(sides[side])} top-200 accounts" if len(sides[side]) >= 2 else 'a top-50 account' if flag['trigger']['rank'] <= TOP_RANK
                        else 'a top-200 account also in this sport\'s top 50'),
                   # 11/2 grades (sharp/account_count.py): a sport-proven account (top 200 and its sport's top 50) is the strongest trigger
                   proven=any(r.get('both') for r in with_) or bool(flag['trigger'].get('both')),
                   trigger=('proven' if flag['trigger'].get('both') else 'top50' if flag['trigger']['rank'] <= TOP_RANK and len(sides[side]) < TWO else 'two'),
                   n_accounts=len(sides[side]), best_rank=min(r['rank'] for r in with_), usd=round(sum(r['usd'] for r in with_)), paid=round(paid, 3), ask=a,
                   status='other side' if opp else 'live', link=f"https://polymarket.us/event/{L[0]['slug']}",
                   other=dict(n_accounts=len({r['w'] for r in opp}), best_rank=min(r['rank'] for r in opp), usd=round(sum(r['usd'] for r in opp)),
                              first=dt.datetime.fromtimestamp(opp[0]['ts'], dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')) if opp else None)
        if opp:
            otok = (m.get('tokens') or [None, None])[outs.index(opp[0]['bet'])] if opp[0]['bet'] in outs else None
            row['exit_bid'] = round(1 - ask(otok), 3) if otok and start > NOW and ask(otok) else None   # selling our side = buying the other side's ask
        ka = kalshi_against(row['title'], side, start) if row['mtype'] == 'ml' and side not in ('Yes', 'No') else None
        row['kalshi_against'] = dict(move=ka['move'], now=ka.get('now'), state=ka.get('state')) if ka else None
        row['logged'] = cond in logged
        # 11/5 (poly_pinnacle.py, held out): a flag whose Polymarket price sits below the tracker's fair for the side (Pinnacle-based) was
        # +9.3% / +2.3 pts CLV vs +3.8% / -2.0 outside it. Annotation on the board and a split in the paper record; not a filter yet.
        rows.append(row)
        if cond not in logged and lkey(row['slug'], row['mtype'], side) in logged_k: row['ladder'] = True   # another line of a logged bet
        elif cond not in logged and start > NOW and a and not opp:      # a flag first seen after a sharp already took the other side is not logged
            map_rows([row]); conflicts([row])
            vp = venue_prices(row); fair_ = (vp or {}).get('fair'); row['fair_board'] = fair_; row['inside_fair'] = inside_fair(a, vp)
            paper.append(dict(grade=row.get('grade'), venues=vp, inside_fair=row['inside_fair'], event_id=row.get('event_id'), cond=cond, slug=row['slug'], bet=row['bet'], side=side, mtype=row['mtype'], start=row['start'], flagged=row['flagged'],
                              logged=dt.datetime.fromtimestamp(NOW, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), price=a, why=row['why'], best_rank=row['best_rank'],
                              kalshi_against=bool(row['kalshi_against']), money_with=bool(row.get('money_with'))))
            logged.add(cond); logged_k.add(lkey(row['slug'], row['mtype'], side)); row['logged'] = True
    # 11/6 (Sean): a logged flag that later grades higher (more accounts pile in, a sport-proven account joins) shows on the board at the new
    # grade and size, so the record takes it at that grade too, at the ask when the upgrade is first seen (the first ask is kept)
    RK = {'A': 0, 'B': 1, 'watch': 2}; PP = {p['cond']: p for p in paper}
    up = [r for r in rows if r['cond'] in PP and not PP[r['cond']].get('result') and epoch(r['start']) > NOW and r.get('ask')]
    if up:
        map_rows(up); conflicts(up)
        for r in up:
            p = PP[r['cond']]
            if r.get('money_with') and not p.get('money_with'): p['money_with'] = True   # 12/6: caution label (and keeps an NBA flag out of the live B test, as A did)
            if RK.get(r.get('grade'), 9) < RK.get(p.get('grade'), 9):
                p.setdefault('first', dict(grade=p.get('grade'), price=p['price'], logged=p['logged'], why=p.get('why')))
                p.update(grade=r['grade'], price=r['ask'], why=r['why'], logged=dt.datetime.fromtimestamp(NOW, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), venues=venue_prices(r))
                print(f"[sharp_live] upgraded {p['slug']} {p['bet']}: {p['first']['grade']} -> {p['grade']} at {r['ask']}")
    # grade paper rows after the game: result from Gamma, CLV vs Polymarket's two-sided close
    for p in paper:
        if p.get('result') or epoch(p['start']) > NOW - 3 * 3600: continue
        M = g(f"https://gamma-api.polymarket.com/markets?condition_ids={p['cond']}&closed=true") or []   # Gamma leaves settled markets out unless closed=true (the paper record never graded)
        if not M: continue
        try: outs = json.loads(M[0]['outcomes']); px = [float(x) for x in json.loads(M[0].get('outcomePrices') or '[]')]
        except Exception: continue
        if sorted(px) != [0.0, 1.0]: continue
        won = px[outs.index(p['side'])] == 1.0; p['result'] = 'W' if won else 'L'
        p['pnl'] = round((1 - p['price']) / p['price'] if won else -1.0, 3)          # 1u to risk at the Polymarket ask (kept for the research)
        sz = SIZE if (p.get('slug') or '').split('-')[0] in ('ucl', 'epl', 'mls', 'bun') else GSIZE.get(p.get('grade'), SIZE)
        if (p.get('logged') or '') >= '2026-11-10T10:00:00Z': sz = 0.0     # 11/10 (Sean): sharp flags are paper, no units (11/24: until a slice meets the profit promote line)
        if (p.get('slug') or '').split('-')[0] in ('ucl', 'epl', 'mls', 'bun') and p.get('grade') in ('A', 'B') and (not p.get('kalshi_against') or '2026-11-24T19:00:00Z' <= (p.get('start') or '') < '2026-11-24T21:45:00Z') and (p.get('start') or '') >= '2026-11-21T18:45:00Z': sz = 0.25   # 11/21 (Sean): soccer A/B real at 0.25u; 11/24: Kalshi against is a warning
        if (p.get('slug') or '').split('-')[0] == 'nba' and p.get('grade') == 'B' and not p.get('money_with') and not p.get('kalshi_against') and (p.get('start') or '') >= '2026-11-24T19:00:00Z': sz = 0.25   # 11/24 (Sean): NBA B live test; 0.25u is the minimum live size
        p['u'] = units(p['price'], won, sz)   # soccer 0.25u at any grade (Sean, 11/4)                                                 # Sean's sizing (0.25u to win / to risk) at the Polymarket ask
        vq = venue_quotes(p)      # where Sean bets (DK excluded: low limits); 12/25: not from a board that was stale at the flag
        if vq: bv = min(vq, key=vq.get); p['best_venue'] = bv; p['best_cost'] = vq[bv]; p['u_venue'] = units(vq[bv], won, sz)
        cm = close_mid(p['cond'], epoch(p['start']))
        if cm is not None:
            q = cm if outs.index(p['side']) == 0 else 1 - cm; p['clv'] = round(100 * (q - p['price']), 2)
            if vq: p['clv_venue'] = round(100 * (q - p['best_cost']), 2)
    with open(PAPER, 'w') as f:
        for p in paper: f.write(json.dumps(p) + '\n')
    G_ = [p for p in paper if p.get('result')]; GV = [p for p in G_ if 'u_venue' in p]
    avg = lambda L, k: round(sum(p[k] for p in L if k in p) / max(1, sum(k in p for p in L)), 2) if any(k in p for p in L) else None
    by_fair = {k: dict(n=len(L_), won=sum(p['result'] == 'W' for p in L_), units=round(sum(p.get('u', 0) for p in L_), 2), clv=avg(L_, 'clv'))
               for k, L_ in (('inside', [p for p in G_ if p.get('inside_fair') is True]), ('outside', [p for p in G_ if p.get('inside_fair') is False])) if L_}
    rec = dict(by_fair=by_fair, n=len(G_), won=sum(p['result'] == 'W' for p in G_), units=round(sum(p.get('u', units(p['price'], p['result'] == 'W', GSIZE.get(p.get('grade'), SIZE))) for p in G_), 2),
               by_grade={k: dict(n=len(L_), won=sum(p['result'] == 'W' for p in L_), units=round(sum(p.get('u', 0) for p in L_), 2), clv=avg(L_, 'clv'))
                         for k in ('A', 'B', 'watch') for L_ in [[p for p in G_ if p.get('grade') == k]] if L_},
               units_1u=round(sum(p['pnl'] for p in G_), 2), clv=avg(G_, 'clv'),
               # the same flags at the best price at Novig / Kalshi / FD / Caesars when first seen: can the edge be captured where Sean bets?
               n_venue=len(GV), units_venue=round(sum(p['u_venue'] for p in GV), 2), clv_venue=avg(GV, 'clv_venue'), clv_poly_same=avg(GV, 'clv'))
    map_rows(rows)
    conflicts(rows)
    fill_inside_fair(rows, paper)
    for r in rows: r['books'] = venue_prices(r) if r['status'] == 'live' else None     # best Novig / Kalshi / FD / Caesars / DK now (11/2)
    alerts(rows)
    BE = by_event(F)
    rows.sort(key=lambda r: (r['status'] != 'live' or bool(r.get('kalshi_against')), r['start']))
    json.dump(dict(built=dt.datetime.fromtimestamp(NOW, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), rows=[r for r in rows if epoch(r['start']) > NOW - 4 * 3600],     # 11/5 (Sean): started games stay on the board 4h, marked In progress
                   record=rec, sys_tags=sys_tags(BE), by_event=BE, rule=f'top-{TOP_RANK} account, a top-200 account that is also in the sport top 50, or {TWO}+ top-200 accounts on one side, none on the other'), open(OUT, 'w'), indent=1)
    log_price_path(paper, rows)        # 12/17: logging only, after the pushes and the board file; never raises
    print(f"[sharp_live] {sum(epoch(r['start']) > NOW for r in rows)} upcoming flagged markets ({sum(r['status'] == 'other side' for r in rows)} with a sharp on the other side since); paper {rec}")


if __name__ == '__main__':
    main()
