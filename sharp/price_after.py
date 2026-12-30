#!/usr/bin/env python3
"""12/29 (Sean: "hard and fast rules for WHEN we are tracking price for all books"; docs/PRICE_RULES.md): the sportsbook price of a new
game-line flag exactly 5 minutes after the flag. The price tape reads the books every 20 minutes, so without this the '5 minutes after'
price landed 5 to 25 minutes after.

No flag ever waits for it. The job that makes a flag only sends the flag's name to a workflow of its own, in the background, and goes on:
  python3 sharp/price_after.py ask <fills|sharp|watch|curve>    in the flagging job, in the background: starts price_after.yml with the new flags
  python3 sharp/price_after.py run                              in price_after.yml: waits for the five minutes, reads, writes the log (its own commit)
Reads: one Odds API call a sport (moneyline, spread, total at DraftKings, FanDuel, Caesars = 3 credits), or one a game for a period or
team total (1 credit). It stops at about DAY_CAP credits a day: every call is written down, also one that failed, found no game or came late;
two runs at the same minute can miss each other's last call. Key: env PRICE_AFTER_KEY, in price_after.yml only.
Writes data/state/price_after.jsonl, one line a flag and one a call. sharp/bet_log.py puts it in the row's px.p5 (book_filter.with_after). It changes no
flag, no price in the record and no board call. DISPLAY DATA ONLY. Market prices only: nothing here knows a bet of ours.
Not read: soccer, tennis, UFC, player props (props have their own loop)."""
import os, re, sys, json, time, datetime as dt, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
SD = os.path.join(ROOT, 'data', 'state'); LOG = os.path.join(SD, 'price_after.jsonl')
API = 'https://api.the-odds-api.com/v4'
BOOKS = {'draftkings': 'DK', 'fanduel': 'FD', 'williamhill_us': 'Caesars'}
SPORT = {'nba': 'basketball_nba', 'nhl': 'icehockey_nhl', 'nfl': 'americanfootball_nfl', 'cfb': 'americanfootball_ncaaf', 'cbb': 'basketball_ncaab',
         'wncaab': 'basketball_wncaab', 'wnba': 'basketball_wnba', 'mlb': 'baseball_mlb'}
MAIN = {'ml': 'h2h', 'spread': 'spreads', 'total': 'totals'}
PART = {'1h_ml': 'h2h_h1', '1h_spread': 'spreads_h1', '1h_total': 'totals_h1', '1q_total': 'totals_q1', '1p_spread': 'spreads_p1', '3p_total': 'totals_p3',
        'tt_home': 'team_totals', 'tt_away': 'team_totals'}
AFTER = 300                 # seconds after the flag
LATEST = 600                # a read later than this is not 'five minutes after': not taken (the tape's own read stays)
DAY_CAP = 400               # credits a day, all jobs together (expected 130 to 240)


def ts(s): return dt.datetime.fromisoformat((s[:-1] + ':00Z' if len(s) == 17 and s.endswith('Z') else s).replace('Z', '+00:00')).timestamp()
def iso(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def nm(s): return re.sub(r'[^a-z]', '', str(s or '').lower())


def key(event_id, market, side, line, flagged):
    """The join with a bet_log row: same game, market, side, number and flag time."""
    return f"{event_id}|{market}|{side}|{'' if line is None else format(float(line), 'g')}|{str(flagged)[:19]}"


def jsonl(path):
    out = []
    try:
        for l in open(path):
            try: out.append(json.loads(l))
            except ValueError: pass
    except OSError: pass
    return out


def rows_of(src, sd=SD):
    """Every flag of one source as {sport, event_id, market, side (None = by team name), pick, line, flagged, start}; the same fields bet_log builds its rows from."""
    if src == 'fills':
        return [dict(sport=None, event_id=str(r.get('event_id')), market=r.get('market'), side=r.get('side'), line=r.get('line'), flagged=r.get('ts_utc'), start=r.get('start_utc'))
                for r in jsonl(os.path.join(sd, 'fills.jsonl')) if r.get('mclass') == 'game']
    if src == 'sharp':
        out = []
        for p in jsonl(os.path.join(sd, 'sharp_paper.jsonl')):
            num = re.findall(r'[-+]?\d+(?:\.\d+)?', p.get('bet') or ''); mk = p.get('mtype')
            side = str(p.get('side') or '').lower()
            out.append(dict(sport=(p.get('slug') or '').split('-')[0], event_id=str(p.get('event_id')), market=mk, side=side if side in ('over', 'under') else None, pick=p.get('side'),
                            line=float(num[-1]) if mk in ('spread', 'total') and num else None, flagged=p.get('logged'), start=p.get('start')))
        return out
    if src == 'watch':
        out = []
        try: S = json.load(open(os.path.join(sd, 'signal_snap.json')))
        except (OSError, ValueError): return out
        for r in S.values():
            for kind, g in (r.get('signals') or {}).items():
                ln = g.get('line')
                if r.get('market') == 'spread' and ln is not None and g.get('side') != 'home': ln = -ln      # snapshots log the home number
                out.append(dict(sport=r.get('sport'), event_id=str(r.get('event_id')), market=r.get('market'), side=g.get('side'), line=ln, flagged=g.get('first') or r.get('ts'), start=r.get('start')))
        return out
    if src == 'curve':
        MK = {'totals_h1': '1h_total', 'totals_q1': '1q_total', 'totals_p3': '3p_total', 'spreads_p1': '1p_spread'}
        return [dict(sport=p.get('sport'), event_id=str(p.get('espn')), market=MK.get(p.get('market')) or 'tt_' + (p.get('team') or 'home'), side=p.get('side'), line=p.get('line'), flagged=p.get('flagged'), start=p.get('start'))
                for p in jsonl(os.path.join(sd, 'curve_paper.jsonl'))]
    raise SystemExit(__doc__)


def schedules(root=ROOT):
    """{event_id: (sport, home name, away name, start)} of the sports read here."""
    out = {}
    for sp in SPORT:
        try: S = json.load(open(os.path.join(root, 'data', sp, 'schedule.json')))
        except (OSError, ValueError): continue
        for k, e in S.items():
            out[str(k)] = (sp, (e.get('home_team') or {}).get('displayName') or '', (e.get('away_team') or {}).get('displayName') or '', e.get('start'))
    return out


def due(rows, sched, now):
    """The flags still inside their five-minute wait, on a game we can name, in a market the books post. One entry a flag."""
    out = {}
    for r in rows:
        try: t0, st = ts(r['flagged']), ts(r['start'])
        except Exception: continue
        g = sched.get(r['event_id'])
        if not g or not 0 <= now - t0 < LATEST or st <= t0 + AFTER or r['market'] not in {**MAIN, **PART}: continue
        side = r['side']
        if side is None and nm(r.get('pick')):      # Polymarket's team name: the full name, or a part of one team's name only ('Duke')
            P, H, A = nm(r['pick']), nm(g[1]), nm(g[2])
            side = 'home' if P == H else 'away' if P == A else 'home' if P in H and P not in A else 'away' if P in A and P not in H else None
        if side is None or (r['market'] not in ('ml', '1h_ml') and r['line'] is None): continue
        k = key(r['event_id'], r['market'], side, r['line'], r['flagged'])
        out[k] = dict(key=k, sport=g[0], event_id=r['event_id'], market=r['market'], side=side, line=r['line'], flagged=r['flagged'], home=g[1], away=g[2], start=r['start'], t0=t0)
    return list(out.values())


def find(games, r):
    """The Odds API game of a flag: same two teams (its names in ESPN's spelling), start within 90 minutes."""
    from sharp.team_names import espn_name
    for e in games or []:
        try:
            if abs(ts(e['commence_time']) - ts(r['start'])) > 5400: continue
        except Exception: continue
        h, a = espn_name(r['sport'], e['home_team'], nm), espn_name(r['sport'], e['away_team'], nm)
        if h == nm(r['home']) and a == nm(r['away']): return e
    return None


def quote(e, r):
    """{venue: cost} of the flag's exact side and number in one game's answer. A book without that number is left out."""
    mk = {**MAIN, **PART}[r['market']]; team = {'home': e['home_team'], 'away': e['away_team']}
    by = {}
    for b in e.get('bookmakers') or []:
        v = BOOKS.get(b.get('key'))
        for m in b.get('markets') or []:
            if not v or m.get('key') != mk: continue
            for o in m.get('outcomes') or []:
                if mk == 'team_totals': ok = o.get('description') == team[r['market'][3:]] and str(o.get('name')).lower() == r['side']
                elif r['side'] in team: ok = o.get('name') == team[r['side']]
                else: ok = str(o.get('name')).lower() == r['side']
                if ok and r['market'] not in ('ml', '1h_ml'): ok = isinstance(o.get('point'), (int, float)) and abs(o['point'] - float(r['line'])) < 1e-9
                p = o.get('price')
                if ok and isinstance(p, (int, float)) and not isinstance(p, bool) and p > 1: by[v] = round(1 / p, 4)
    return by


def get(url):
    """(answer, credits used). One retry. Raises without the address, which holds the key."""
    for i in (0, 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sharp-tracker'}), timeout=20) as f:
                return json.load(f), int(f.headers.get('x-requests-last') or 0)
        except urllib.error.HTTPError as e: why = f'HTTP {e.code}'
        except Exception as e: why = type(e).__name__
        if i == 0: time.sleep(3)
    raise RuntimeError('Odds API read failed: ' + why)


def pull(rows, k, fetch=get, now_fn=time.time, run_id=''):
    """Every flag of one moment -> (flag lines, call lines, problems). A call line is written for every paid call, whatever came of it."""
    out, calls, bad = [], [], []; q = f"apiKey={k}&bookmakers={','.join(BOOKS)}&oddsFormat=decimal"

    def paid(sp, what, url, full):
        try: d, c = fetch(url); ok = True
        except RuntimeError as e: bad.append(f'{sp}: {e}'); d, c, ok = None, full, False      # what it would have cost: a failed answer says nothing
        calls.append(dict(key=f"call|{run_id}|{sp}|{what}|{iso(now_fn())}", t=iso(now_fn()), credits=c, ok=ok)); return d

    for sp in sorted({r['sport'] for r in rows}):
        L = [r for r in rows if r['sport'] == sp]; main = [r for r in L if r['market'] in MAIN]; part = [r for r in L if r['market'] in PART]; base = f"{API}/sports/{SPORT[sp]}"
        jobs = []
        if main: jobs.append((main, paid(sp, 'main', f"{base}/odds?{q}&markets=h2h,spreads,totals", 3), now_fn()))
        evs = []
        if part:
            try: evs = fetch(f"{base}/events?apiKey={k}")[0]                              # free
            except RuntimeError as e: bad.append(f'{sp}: {e}')
        for r in part:
            e = find(evs, r)
            if e: d = paid(sp, r['key'], f"{base}/events/{e['id']}/odds?{q}&markets={PART[r['market']]}", 1); jobs.append(([r], [d] if d else None, now_fn()))
        for R, games, t in jobs:
            for r in R if games is not None else []:
                if t - r['t0'] > LATEST: print(f"[price_after] {r['key']}: read {t - r['t0']:.0f} s after the flag, too late, not kept"); continue
                e = find(games, r)
                if e is None: print(f"[price_after] {r['key']}: no such game at the books"); continue
                out.append(dict(key=r['key'], sport=sp, t=iso(t), lag_s=round(t - r['t0']), by=quote(e, r), read=sorted(BOOKS.values())))
    return out, calls, bad


def spent(day, log=None): return sum(int(r.get('credits') or 0) for r in jsonl(log or LOG) if str(r.get('t'))[:10] == day)


def run(rows, k, now_fn=time.time, sleep=time.sleep, fetch=get, refresh=lambda: None, log=None, run_id=''):
    """price_after.yml. rows = the flags the flagging job sent. refresh() = take main's newest log, so other runs' calls and flags are seen."""
    log = log or LOG; os.makedirs(os.path.dirname(log) or '.', exist_ok=True)      # 12/30: the sparse checkout has no data/state until the first save: every read was paid for and lost
    bad = []; need = {'key', 'sport', 'event_id', 'market', 'side', 'line', 'flagged', 'home', 'away', 'start', 't0'}
    rows = [r for r in rows if isinstance(r, dict) and need <= set(r) and r['sport'] in SPORT and r['market'] in {**MAIN, **PART}]
    while rows:
        t = min(r['t0'] for r in rows) + AFTER
        now = [r for r in rows if r['t0'] + AFTER <= t + 30]; rows = [r for r in rows if r not in now]      # flags of one pass share a read
        t = max(r['t0'] for r in now) + AFTER
        if t > now_fn(): sleep(min(t - now_fn(), AFTER + 60))
        refresh(); have = {r.get('key') for r in jsonl(log)}; now = [r for r in now if r['key'] not in have and now_fn() - r['t0'] <= LATEST]
        if not now: print('[price_after] nothing left to read: done by another run, or past ten minutes'); continue
        cost = 3 * len({r['sport'] for r in now if r['market'] in MAIN}) + sum(r['market'] in PART for r in now); used = spent(iso(now_fn())[:10], log)
        if used + cost > DAY_CAP: bad.append(f'day stop: {used} credits used, {cost} more would pass {DAY_CAP}; {len(now)} flag(s) not read'); continue
        a, c, b = pull(now, k, fetch, now_fn, run_id); bad += b
        with open(log, 'a') as f: f.writelines(json.dumps(x) + '\n' for x in c + a)
        for x in a: print(f"[price_after] {x['key']}: {len(x['by'])} of 3 books, {x['lag_s']} s after the flag")
    for b in bad: print('::error::[price_after] ' + b)
    return 1 if bad else 0


def ask(src, token, repo, post=None, now_fn=time.time):
    """The flagging job's half: start price_after.yml with this pass's new flags. Reads two small files and sends one request; writes nothing."""
    L = due(rows_of(src), schedules(), now_fn())
    if not L: print(f'[price_after] {src}: no new flag to read'); return 0
    if not token or not repo: print(f'[price_after] {src}: no token: skipped'); return 1

    def send(body):
        r = urllib.request.Request(f'https://api.github.com/repos/{repo}/actions/workflows/price_after.yml/dispatches', data=json.dumps(body).encode(), method='POST',
                                   headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json', 'User-Agent': 'sharp-tracker'})
        urllib.request.urlopen(r, timeout=20).read()
    try:
        for i in range(0, len(L), 100): (post or send)(dict(ref='main', inputs=dict(flags=json.dumps(L[i:i + 100], separators=(',', ':')))))
    except Exception as e:
        why = f'{type(e).__name__} {getattr(e, "code", "")}'.strip(); print(f'::error::[price_after] {src}: the read was not started ({why})')
        top = os.environ.get('PRICE_AFTER_NTFY') or os.environ.get('NTFY_TOPIC')      # its own name where the step had none, so no other script there starts sending
        if top:
            try: urllib.request.urlopen(urllib.request.Request('https://ntfy.sh/' + top, data=f'{len(L)} new flag(s) get the 20-minute read instead ({why})'.encode(), headers={'Title': '5-minute price read not started'}), timeout=20).read()
            except Exception: pass
        return 1
    print(f'[price_after] {src}: {len(L)} new flag(s) sent'); return 0


def main_log():
    """price_after.yml only: the log as it is on main now."""
    import subprocess
    r = subprocess.run('git fetch -q --depth 1 origin main && git show origin/main:data/state/price_after.jsonl', shell=True, cwd=ROOT, capture_output=True, text=True, timeout=60)
    have = {x.get('key') for x in jsonl(LOG)}
    if r.returncode == 0:
        with open(LOG, 'a') as f: f.writelines(l + '\n' for l in r.stdout.splitlines() if l.strip() and json.loads(l).get('key') not in have)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'ask': sys.exit(ask(a[1], os.environ.get('PRICE_AFTER_TOKEN') or '', os.environ.get('GITHUB_REPOSITORY') or ''))
    if a != ['run'] or not os.environ.get('PRICE_AFTER_KEY'): sys.exit(__doc__)
    sys.exit(run(json.loads(os.environ.get('FLAGS') or '[]'), os.environ['PRICE_AFTER_KEY'], refresh=main_log, run_id=os.environ.get('GITHUB_RUN_ID') or ''))
