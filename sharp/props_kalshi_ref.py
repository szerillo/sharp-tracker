#!/usr/bin/env python3
"""12/25 Kalshi reference stamp for prop flags. PAPER RECORDING ONLY (workspace research/process/PROPS_TOOL_1225.md, FAIR_PRICE_1224.md).

Why: on player props Kalshi's midpoint was a more accurate fair price than Pinnacle in December, and the plain average of the two was
better than either. Over-side flags against Pinnacle alone promised +6.7% and returned -6.3%. To test "skip when the edge on the
averaged fair is under 2%" forward, every new prop flag gets one record here with Kalshi's bid, ask and midpoint for the player's own
line, and BOTH quote times (Pinnacle's from the flag row, Kalshi's = the second we read it).

What it never does: it reads the four prop logs and writes ONLY data/state/props_kalshi_ref.jsonl (append). It never writes a prop
log, the board (props_live.json) or any row, so no lane, size, threshold, board status or bet can change. Nothing reads this file
except research. The 'paper_rule' field is a label, not a gate. TOP-DOWN lanes: judge the rule on return at our prices, never on
closing-line value.

One record per flag key:
  key, lane, sport, market, player, line, side, book, price, flagged, start
  pin_fair      the flag's Pinnacle no-vig chance for the bet side (row 'fair'); None when the lane stores none
  pin_ts        Pinnacle's quote time on the flag row;  book_ts the book's
  event_ticker, kalshi_name   the Kalshi game and the name as listed. The game is matched by New York date and player only (not by
                teams): a namesake in another game that night, with ours not listed, would be recorded. Check these two fields in research.
  status        ok | no_series (Kalshi has no market for this stat) | no_event | no_player | no_line | ambiguous | no_quote | missed
  ticker, yes_bid, yes_ask, mid_yes, spread, tight (two-sided and at most 4 cents wide)
  kalshi_fair   Kalshi's midpoint for OUR side (YES 'N+' = over N - 0.5; under = 1 - mid)
  kalshi_read_ts   the second we read Kalshi;  kalshi_updated  Kalshi's own stamp on the market when it sends one
  pin_age_s     kalshi_read_ts minus pin_ts;  flag_to_read_s  kalshi_read_ts minus flagged
  name_loose    True when the player matched only on last name + a short first name (Alex / Alexandre), the single such player listed
  ev_pin        100 x (pin_fair x price - 1), the edge the flag claimed
  fair_avg      (pin_fair + kalshi_fair) / 2;  ev_avg  100 x (fair_avg x price - 1)
  paper_rule    'skip' when ev_avg < 2.0, 'keep' when >= 2.0; None unless Kalshi is tight and the flag has a Pinnacle fair

Timing: called by sharp/props_loop.py AFTER the board push, inside the check's spare time, so it cannot delay a flag. A flag is stamped
only while it is at most MAX_FLAG_AGE_MIN old and the game has not started; a flag that could not be read in that window gets one
'missed' record so coverage can be counted. Network: Kalshi's public market list only (no key). Never raises.
"""
import datetime as dt, json, os, re, time, unicodedata, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
KAPI = 'https://api.elections.kalshi.com/trade-api/v2'
LOG_NAME = 'props_kalshi_ref.jsonl'
SOURCES = ('props_paper.jsonl', 'props_paper_lanes.jsonl', 'props_threes_3h.jsonl', 'props_paper_1217.jsonl')
# (sport, tracker market) -> Kalshi series. Checked against Kalshi's live list on 12/24 (workspace SAVES_FEE_REVIEW_1224.md): saves is
# KXNHLSAVE (KXNHLSAVES has never held a market), touchdowns is KXNFLTD (KXNFLANYTD is retired), there is no shots-on-goal series.
SERIES = {('nba', 'player_threes'): 'KXNBA3PT', ('nba', 'player_rebounds'): 'KXNBAREB', ('nba', 'player_points'): 'KXNBAPTS',
          ('nba', 'player_assists'): 'KXNBAAST', ('nba', 'player_points_rebounds_assists'): 'KXNBAPRA',
          ('nhl', 'player_assists'): 'KXNHLAST', ('nhl', 'player_points'): 'KXNHLPTS', ('nhl', 'player_goals'): 'KXNHLGOAL',
          ('nhl', 'player_total_saves'): 'KXNHLSAVE',
          ('nfl', 'player_pass_tds'): 'KXNFLPASSTDS', ('nfl', 'player_pass_yds'): 'KXNFLPASSYDS', ('nfl', 'player_receptions'): 'KXNFLREC',
          ('nfl', 'player_reception_yds'): 'KXNFLRECYDS', ('nfl', 'player_rush_yds'): 'KXNFLRSHYDS', ('nfl', 'player_anytime_td'): 'KXNFLTD'}
MAX_FLAG_AGE_MIN = 15      # a quote read later than this is not a flag-time quote: the flag gets a 'missed' record instead
MISSED_WINDOW_MIN = 120    # only flags this recent are ever written as 'missed' (older rows pre-date the stamp)
TIGHT = 0.04               # same width the tracker's Kalshi move rule calls a real two-sided price (sharp/flow_live.py)
RULE_MIN_EV = 2.0          # paper rule: skip when the edge on the averaged fair is under this (percent)
BUDGET_S = 8.0
MON = ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')
SUFFIX = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}


def _iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def _ts(s):
    try:
        s = str(s); s = s.replace('Z', ':00Z') if len(s) == 17 else s
        return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception: return None


def _f(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError): return None


def name_tokens(s):
    """'R.J. Barrett' -> ['rj', 'barrett']; 'Luka Dončić' -> ['luka', 'doncic']; 'Wendell Carter Jr.' -> ['wendell', 'carter']."""
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r"[.'’`]", '', s); s = re.sub(r'[^a-z ]', ' ', s)
    w = s.split()      # review r2: only a LAST word is a suffix ('JR Smith' keeps his first name)
    return w[:-1] if len(w) > 1 and w[-1] in SUFFIX else w


def suffix_of(s):
    w = re.sub(r'[^a-z ]', ' ', re.sub(r"[.'’`]", '', unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower())).split()
    return w[-1] if len(w) > 1 and w[-1] in SUFFIX else None


def same_name(a, b):
    ta, tb = name_tokens(a), name_tokens(b)
    return bool(ta) and ta == tb


def short_name(a, b):
    """Same last name(s) and one first name (3+ letters) starts the other: 'Alex Sarr' / 'Alexandre Sarr', 'Mitch' / 'Mitchell Marner'."""
    ta, tb = name_tokens(a), name_tokens(b)
    if len(ta) < 2 or len(tb) < 2 or ta[1:] != tb[1:] or ta[0] == tb[0]: return False
    s, l = sorted((ta[0], tb[0]), key=len)
    return len(s) >= 3 and l.startswith(s)


def event_date(event_ticker):
    """'KXNBA3PT-26DEC23DALSAC' -> date(2026, 12, 23) (the game's date in New York), or None."""
    m = re.match(r'^(\d\d)([A-Z]{3})(\d\d)', str(event_ticker or '').split('-', 1)[-1])
    if not m or m.group(2) not in MON: return None
    try: return dt.date(2000 + int(m.group(1)), MON.index(m.group(2)) + 1, int(m.group(3)))
    except ValueError: return None


def et_date(start):
    """The game's New York date from its UTC start. Games start between 11 AM and 11 PM New York time, so UTC minus 5 hours gives the
    right calendar day in both winter and summer time (no time-zone table needed in the job's sparse checkout)."""
    t = _ts(start)
    return (t - dt.timedelta(hours=5)).date() if t else None


def player_of(m):
    return str(m.get('yes_sub_title') or m.get('title') or '').split(':')[0].strip()


def listed_name(m):
    """The name as Kalshi lists it, kept apart for namesakes: 'Elias Pettersson (#40)' and '(#25)' are two players, Jr and no-Jr are two."""
    p = player_of(m); num = re.search(r'\(#\s*(\d+)\)', p)
    return (tuple(name_tokens(re.sub(r'\(.*?\)', ' ', p))), suffix_of(re.sub(r'\(.*?\)', ' ', p)), num.group(1) if num else None)


def find(markets, row):
    """-> (status, market or None, why, name_loose). The player's own line in the game on the row's New York date."""
    day = et_date(row.get('start')); line = _f(row.get('line'))
    if day is None or line is None: return 'no_event', None, 'row has no start or line', False
    game = [m for m in markets if event_date(m.get('event_ticker')) == day]
    if not game: return 'no_event', None, f'no Kalshi event on {day.isoformat()}', False
    base = [m for m in game if same_name(re.sub(r'\(.*?\)', ' ', player_of(m)), row.get('player'))]; loose = False
    exact = [m for m in base if listed_name(m)[1] == suffix_of(row.get('player'))]      # review r1: a Jr is never read as his namesake
    mine = exact or base
    if len({listed_name(m) for m in mine}) > 1: return 'ambiguous', None, 'two listed players share this name', False
    if not mine:
        cand = [m for m in game if short_name(player_of(m), row.get('player'))]
        if len({tuple(name_tokens(player_of(m))) for m in cand}) == 1: mine, loose = cand, True
        elif cand: return 'ambiguous', None, 'two listed players fit the short name', False
    if not mine: return 'no_player', None, f"{row.get('player')} not listed", False
    if len({m.get('event_ticker') for m in mine}) != 1: return 'ambiguous', None, 'player listed in two games that day', False
    at = [m for m in mine if _f(m.get('floor_strike')) is not None and abs(_f(m.get('floor_strike')) - line) < 1e-6]
    if not at:
        have = sorted({_f(m.get('floor_strike')) for m in mine if _f(m.get('floor_strike')) is not None})
        return 'no_line', None, f"no {line:g} line (Kalshi lines: {', '.join(f'{x:g}' for x in have) or 'none'})", loose
    if len(at) != 1: return 'ambiguous', None, 'two markets on this line', loose
    return 'ok', at[0], None, loose


def record(row, markets, read_ts):
    """One log record for a flag row from this series' open markets (None = Kalshi has no series for the stat)."""
    price = _f(row.get('price')); fair = _f(row.get('fair')); side = str(row.get('side') or 'under').lower()
    rec = dict(key=row.get('key'), lane=row.get('lane') or row.get('rule'), sport=row.get('sport'), market=row.get('market'), player=row.get('player'),
               line=row.get('line'), side=side, book=row.get('book'), price=price, flagged=row.get('flagged'), start=row.get('start'),
               pin_fair=fair, pin_ts=row.get('pin_ts'), book_ts=row.get('book_ts'), kalshi_read_ts=_iso(read_ts))
    rec['ev_pin'] = round(100 * (fair * price - 1), 2) if fair is not None and price else None
    fl = _ts(row.get('flagged')); rec['flag_to_read_s'] = int((read_ts - fl).total_seconds()) if fl else None
    if markets is None:
        rec.update(status='no_series', why=f"Kalshi has no market for {row.get('sport')} {row.get('market')}", paper_rule=None); return rec
    st, m, why, loose = find(markets, row)
    rec.update(status=st, why=why, paper_rule=None)
    if loose: rec['name_loose'] = True
    if m is None: return rec
    bid, ask = _f(m.get('yes_bid_dollars')), _f(m.get('yes_ask_dollars'))
    bid = bid if bid and 0 < bid < 1 else None; ask = ask if ask and 0 < ask < 1 else None      # 0 or 1 = an empty side, not a price
    rec.update(ticker=m.get('ticker'), event_ticker=m.get('event_ticker'), kalshi_name=player_of(m), yes_bid=bid, yes_ask=ask, kalshi_updated=m.get('updated_time') or m.get('last_updated_time'))
    if bid is None or ask is None or ask < bid:
        rec.update(status='no_quote', why='Kalshi has no two-sided price'); return rec
    mid = (bid + ask) / 2; kf = mid if side in ('over', 'yes') else 1 - mid
    pt = _ts(row.get('pin_ts'))
    rec.update(mid_yes=round(mid, 4), spread=round(ask - bid, 4), tight=bool(0 < ask - bid <= TIGHT + 1e-9), kalshi_fair=round(kf, 4),
               pin_age_s=int((read_ts - pt).total_seconds()) if pt else None)
    if fair is not None and price:
        avg = (fair + kf) / 2; ev = 100 * (avg * price - 1)
        rec.update(fair_avg=round(avg, 4), ev_avg=round(ev, 2))
        if rec['tight']: rec['paper_rule'] = 'skip' if ev < RULE_MIN_EV else 'keep'
    return rec


def _http(url, timeout):
    req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'sharp-tracker'})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read())


def open_markets(series, http, deadline):
    """Every open market of a series (paged). Raises on an error or when the time runs out."""
    out, cur = [], ''
    for _ in range(20):
        left = deadline - time.monotonic()
        if left <= 0.2: raise TimeoutError('budget used up')
        q = {'series_ticker': series, 'status': 'open', 'limit': 1000}
        if cur: q['cursor'] = cur
        x = http(f'{KAPI}/markets?{urllib.parse.urlencode(q)}', min(5.0, left)) or {}
        out += x.get('markets') or []; cur = x.get('cursor')
        if not cur or not x.get('markets'): return out
    raise RuntimeError(f'{series}: more than 20 pages')


def _load(path):
    out = []
    try:
        with open(path) as f:
            for l in f:
                try: out.append(json.loads(l))
                except Exception: pass
    except OSError: pass
    return out


def due_rows(root, now, done):
    """(fresh, missed): flags not stamped yet whose game has not started. fresh = at most MAX_FLAG_AGE_MIN old."""
    fresh, missed, seen = [], [], set()
    for name in SOURCES:
        for r in _load(os.path.join(root, 'data', 'state', name)):
            k = r.get('key')
            if not k or k in done or k in seen or r.get('won') is not None: continue
            fl, st = _ts(r.get('flagged')), _ts(r.get('start'))
            if fl is None or st is None or st <= now: continue
            age = (now - fl).total_seconds() / 60
            if age < -1: continue
            seen.add(k)
            if age <= MAX_FLAG_AGE_MIN: fresh.append(r)
            elif age <= MISSED_WINDOW_MIN: missed.append(r)
    return fresh, missed


def run(now=None, root=ROOT, budget_s=BUDGET_S, http=_http, now_fn=None):
    """One stamping pass. Appends to data/state/props_kalshi_ref.jsonl and nothing else. NEVER raises; returns records written."""
    try:
        now_fn = now_fn or (lambda: dt.datetime.now(dt.timezone.utc)); now = now or now_fn()
        log = os.path.join(root, 'data', 'state', LOG_NAME)
        done = {r.get('key') for r in _load(log)}
        fresh, missed = due_rows(root, now, done)
        if not fresh and not missed: return 0
        deadline = time.monotonic() + max(0.5, float(budget_s)); cache = {}; out = []
        for r in fresh:
            series = SERIES.get((str(r.get('sport') or '').lower(), str(r.get('market') or '')))
            if series is None: out.append(record(r, None, now_fn() if now_fn else now)); continue
            if series not in cache:
                try: cache[series] = (open_markets(series, http, deadline), now_fn())
                except Exception as ex:
                    print(f'[props_kalshi_ref] {series} not read ({type(ex).__name__}); its flags are retried on the next check'); cache[series] = None
            if cache[series] is None: continue           # no record: retried while the flag is still fresh, then written as 'missed'
            mk, read_ts = cache[series]
            out.append(record(r, mk, read_ts))
        for r in missed:
            rec = record(r, [], now); rec.update(status='missed', why=f'not read within {MAX_FLAG_AGE_MIN} minutes of the flag', kalshi_read_ts=None, flag_to_read_s=None)
            out.append(rec)
        if not out: return 0
        os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, 'a') as f:
            for rec in out: f.write(json.dumps(rec) + '\n')
        n_ok = sum(1 for x in out if x.get('status') == 'ok')
        print(f"[props_kalshi_ref] {len(out)} flags stamped ({n_ok} with a Kalshi price; paper rule skip {sum(1 for x in out if x.get('paper_rule') == 'skip')}, "
              f"keep {sum(1 for x in out if x.get('paper_rule') == 'keep')}). Paper only: nothing on the board changed.")
        return len(out)
    except Exception as ex:
        print(f'[props_kalshi_ref] pass failed (nothing else affected): {ex!r}')
        return 0


if __name__ == '__main__':
    print(run())
