#!/usr/bin/env python3
"""Running per-account record for the Polymarket sharp list, so the list can be rebuilt on GitHub without the 22M-trade history.

data/research/poly_agg.json.gz holds, per account: CLV sum (points vs Polymarket's two-sided close), fill count, game count and ROI sum,
over $100+ (risk-equivalent) pregame fills on settled game moneylines / spreads / totals with $10k+ volume (UFC excluded), plus the
condition ids already counted and the last start date covered. Each market is counted once, so adding a month never double counts.
12/30: PROPOSE ONLY. The rebuild never writes the list in use. It saves its list, record and report beside it; switching is a separate command.
  --propose  start from the record in use, read every settled game market since OVERLAP days before its last covered date (counted markets are
             skipped), add them and save data/state/poly_sharps_list.proposed.json, data/research/poly_agg.proposed.json.gz and
             data/state/poly_sharps_list.report.md. A refusal, or too few games next to our own schedules, stops it with an error and nothing
             is saved. Run monthly by .github/workflows/poly_rescore.yml.
             Switching to it, and undoing a switch: sharp/poly_switch.py.
  --init     build the record from the local history pull (loggers/polymarket_history.py catalog + trades); also saved as a proposal
Usage: python3 sharp/poly_agg.py --propose | --init"""
import os, sys, json, gzip, time, hashlib, datetime as dt, concurrent.futures as cf
from zoneinfo import ZoneInfo
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'loggers'))
import sharp.flow_volume as V
from sharp.sharp_accounts2 import Px
import gamma
AGG = os.path.join(ROOT, 'data', 'research', 'poly_agg.json.gz'); LIST = os.path.join(ROOT, 'data', 'state', 'poly_sharps_list.json')
P_AGG = AGG.replace('.json.gz', '.proposed.json.gz'); P_LIST = LIST.replace('.json', '.proposed.json'); REPORT = LIST.replace('.json', '.report.md')
MIN_VOL = 10000.0
OVERLAP = 10          # days read again before the last covered date
MIN_KEPT = 0.5        # report line, not a gate: share of the old top 200 still listed (lists of 2,800+ scored accounts kept 60% or more over two months)
MAX_UNREAD = 0.01     # share of the new markets whose trades could not be read
BUDGET_S = 4.5 * 3600   # stop with an error before GitHub's 5-hour limit: a run it cuts off counts as cancelled, and nobody is told of those
RETRIES = 3           # monthly runs a market with unreadable trades is asked for again before it is dropped


class BadUpdate(RuntimeError):
    """This answer is not trusted: nothing is saved."""
SPORT = {'epl': 'soccer', 'ucl': 'soccer', 'mls': 'soccer', 'bundesliga': 'soccer', 'laliga': 'soccer', 'seriea': 'soccer', 'ligue1': 'soccer'}


def add_market(A, c, st, L):
    """L: sorted [(t, p_yes, usd, dir, wallet)] pregame. Adds the market's $100+ fills to A['w'] once."""
    if c['cond'] in A['done'] or len(L) < 5: return
    P = Px([x[:4] for x in L]); cl = P.at(st)
    A['done'][c['cond']] = 1
    if cl is None: return
    ry = 1 if c['winner'] == c['outcomes'][0] else 0; seen = set(); sp = SPORT.get(c['tag'], c['tag'])
    WS = A.setdefault('ws', {}).setdefault(sp, {})
    for t, py, usd, d, w in L:
        if usd < 100 or not w: continue
        price = py if d > 0 else 1 - py; won = ry if d > 0 else 1 - ry; v = 100 * ((cl if d > 0 else 1 - cl) - price)
        x = A['w'].setdefault(w, [0.0, 0, 0, 0.0])
        x[0] += v; x[1] += 1; x[3] += (1 - price) / price if won else -1.0
        y = WS.setdefault(w, [0.0, 0, 0]); y[0] += v; y[1] += 1
        if w not in seen: x[2] += 1; y[2] += 1; seen.add(w)
    A['through'] = max(A.get('through') or '', dt.datetime.fromtimestamp(st, dt.timezone.utc).strftime('%Y-%m-%d'))


def build_list(A):
    W = A['w']; sc = {w: x for w, x in W.items() if x[1] >= 30 and x[2] >= 15}
    ranked = sorted(sc, key=lambda w: -sc[w][0] / sc[w][1])
    top = set(ranked[:200]); s50 = {}
    for sp, WS in (A.get('ws') or {}).items():                 # per-sport top 50 (20+ fills on 10+ games in that sport)
        r_ = sorted([w for w, y in WS.items() if y[1] >= 20 and y[2] >= 10], key=lambda w: -WS[w][0] / WS[w][1])[:50]
        for i, w in enumerate(r_): s50.setdefault(w, {})[sp] = dict(rank=i + 1, clv=round(WS[w][0] / WS[w][1], 2))
    out = dict(built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), history_through=A.get('through'), scored=len(sc),
               method='mean CLV vs Polymarket close of $100+ pregame fills, 30+ fills on 15+ games, top 200 (sharp/poly_agg.py); sport_top50 = '
                      'also in that sport\'s own top 50 (20+ fills on 10+ games there): the strongest tier (docs/flow_volume_2026-11-02.md)',
               accounts=[dict(w=w, rank=i + 1, clv=round(sc[w][0] / sc[w][1], 2), roi=round(100 * sc[w][3] / sc[w][1], 1), fills=sc[w][1], games=sc[w][2],
                              sport_top50=sorted(s50.get(w, {}))) for i, w in enumerate(ranked[:200])],
               specialists=[dict(w=w, sports={k: v for k, v in d.items() if k != 'ufc'}) for w, d in s50.items() if w not in top and any(k != 'ufc' for k in d)])
    return out


def put(p, text):
    with open(p + '.tmp', 'w') as f: f.write(text)
    os.replace(p + '.tmp', p)


def save(A, path):
    rnd = lambda x: [round(v, 3) if isinstance(v, float) else v for v in x]
    with gzip.open(path + '.tmp', 'wt') as f:
        json.dump({k: ({w: rnd(x) for w, x in v.items()} if k == 'w' else {sp: {w: rnd(y) for w, y in W.items()} for sp, W in v.items()} if k == 'ws' else v)
                   for k, v in A.items()}, f, separators=(',', ':'))
    os.replace(path + '.tmp', path)


def init():
    A = dict(w={}, done={}, through=None)
    for i, (c, st) in enumerate(V.poly_markets()):
        if c['tag'] == 'ufc' or c['volume'] < MIN_VOL: continue
        add_market(A, c, st, V.poly_trades(c, st))
        if i % 5000 == 0: print(f"[poly_agg] {i}", flush=True)
    save(A, P_AGG); new = build_list(A); new['proposal'] = dict(made_from=dict(list=sha(LIST), record=sha(AGG))); put(P_LIST, json.dumps(new, indent=0)); print('[poly_agg] saved as a proposal; the list in use is unchanged')


def epoch(s): return dt.datetime.fromisoformat(s.replace(' ', 'T').replace('+00', '+00:00').replace('Z', '+00:00')).timestamp()


def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else None


# ---- how many games there should be: our own schedules (ESPN), league by league
LEAGUES = {'nfl': ('nfl', None), 'nba': ('nba', None), 'nhl': ('nhl', None), 'cfb': ('cfb', None), 'cbb': ('cbb', None), 'mlb': ('mlb', None), 'wnba': ('wnba', None), 'epl': ('soccer', 'epl'), 'ucl': ('soccer', 'ucl'),
           'mls': ('soccer', 'mls'), 'bun': ('soccer', 'bundesliga')}      # slug prefix -> (our schedule, its league)
NAME = {'bun': 'Bundesliga', 'epl': 'Premier League', 'ucl': 'Champions League'}
NEVER = ('laliga', 'seriea', 'ligue1')      # Polymarket's tags are la-liga, serie-a, ligue-1: these names return nothing and never did, so the list in use holds no such game
                                            # and no live flag uses these leagues. Counting them would change the method: Sean's call, not a fix
FLOOR = 0.9          # share of our schedule's finished games Polymarket must list. Measured 12/30 over Oct 23 to Dec 28: 98% or more in every league
BUSY = {'nfl', 'nba', 'nhl', 'cfb', 'mlb', 'epl', 'ucl'}   # leagues whose games always carry $10k+ markets


def expected(a, b):
    """{league: {ET day: finished games}} for days a..b (ISO, both included)."""
    out = {}; et = ZoneInfo('America/New_York')
    for lg, (sp, sub) in LEAGUES.items():
        p = os.path.join(ROOT, 'data', sp, 'schedule.json')
        if not os.path.exists(p): raise BadUpdate(f"our own schedule is missing: data/{sp}/schedule.json")
        D = out[lg] = {}
        for e in json.load(open(p)).values():
            if not isinstance(e, dict) or not (e.get('start') or e.get('date_et')): continue
            if sub and e.get('league') != sub: continue
            if not (e.get('completed') or 'FINAL' in (e.get('status') or '') or 'FULL_TIME' in (e.get('status') or '')) or 'CANCEL' in (e.get('status') or '') or 'POSTPON' in (e.get('status') or ''): continue
            d = e.get('date_et') or dt.datetime.fromtimestamp(epoch(e['start']), et).date().isoformat()          # MLB rows carry the day itself
            if a <= d <= b: D[d] = D.get(d, 0) + 1
        if lg == 'mlb' and not D and sum((dt.date.fromisoformat(a) + dt.timedelta(days=i)).month in (5, 6, 7, 8, 9) for i in range((dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days)) > 5: out[lg] = None          # its file may hold only the coming season
    return out


def compare_games(exp, found, a, b):
    """-> (rows for the report, problems that stop the run, {league: [short days]})."""
    rows = []; bad = []; short = {}
    for lg in LEAGUES:
        F = {d: n for d, n in (found.get(lg) or {}).items() if a <= d <= b}; nf = sum(F.values()); E = exp.get(lg)
        if E is None: rows.append((lg, None, nf, 'no own count' if nf >= 5 else 'NO GAMES')); bad += [] if nf >= 5 else [f"{lg.upper()}: in season, but no games in the answer and none in our schedule"]; continue
        ne = sum(E.values()); all_ = found.get(lg) or {}; extra = {d: n - E.get(d, 0) for d, n in all_.items()}; gap = {}
        for d, n in E.items():          # a US night game can carry the next day's date (NFL): a surplus there fills the gap
            m = n - all_.get(d, 0); d1 = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
            if m > 0: k = min(m, max(0, extra.get(d1, 0))); extra[d1] = extra.get(d1, 0) - k; gap[d] = m - k
        got = ne - sum(gap.values()); S = sorted(d for d, m in gap.items() if m > (1 - FLOOR) * E[d])
        if S: short[lg] = S
        ok = ne < 5 or got >= FLOOR * ne
        rows.append((lg, ne, nf, 'ok' if ok else 'TOO FEW'))
        if not ok: bad.append(f"{NAME.get(lg, lg.upper())}: {got} of {ne} finished games in the answer (at least {FLOOR:.0%} expected)")
    return rows, bad, short


# ---- reading
def new_markets(E, A, a, cutoff, PH):
    """Settled game markets on one listing page that are not counted yet."""
    out = []; skip = {c['cond'] for c in A.get('missed') or []}
    for e in E:
        m_ = PH.GAME.match(e.get('slug') or '')
        if not m_ or m_.group(4) < a: continue
        for m in e.get('markets') or []:
            mk = PH.TYPES.get(m.get('sportsMarketType'))
            if not mk or m['conditionId'] in A['done'] or m['conditionId'] in skip or float(m.get('volume') or 0) < MIN_VOL or not m.get('gameStartTime'): continue
            try: outs = json.loads(m['outcomes']); px = [float(x) for x in json.loads(m.get('outcomePrices') or '[]')]
            except Exception: continue
            if len(outs) != 2 or sorted(px) != [0.0, 1.0] or epoch(m['gameStartTime']) > cutoff: continue
            skip.add(m['conditionId'])
            out.append(dict(event=e['slug'], mtype=mk, cond=m['conditionId'], outcomes=outs, winner=outs[px.index(1.0)], start=m['gameStartTime'], volume=float(m.get('volume') or 0)))
    return out


def read_trades(c, PH):
    """True when the market's trades were read. A refusal, or no trades at all on a $10k+ market, is not a read."""
    p = os.path.join(V.PH, 'trades', f"{c['cond']}.jsonl.gz")
    if os.path.exists(p): os.remove(p)
    try: return PH.trades_for(c['cond']) > 0
    except PH.gamma.Refused as e: print(f"[poly_agg] {e}", flush=True); return False


def add_all(A, C, stat, PH):
    """Read the trades of markets C (4 at a time) and add them; the unreadable ones go to A['missed'] for the next run."""
    with cf.ThreadPoolExecutor(4) as ex:
        for c, ok in zip(C, ex.map(lambda c: read_trades(c, PH), C)):
            if c['cond'] in A['done']: continue
            stat['markets'] += 1; lg = c['event'].split('-')[0]
            if ok:
                st = epoch(c['start']); L = V.poly_trades(c, st); add_market(A, c, st, L); stat['by'][lg] = stat['by'].get(lg, 0) + 1
                stat['tape'].append((c['event'], c['mtype'], st, c['outcomes'], [(t, w, d > 0) for t, py, usd, d, w in L if usd >= 100 and w]))
            else:
                stat['unread'] += 1; k = c.get('tries', 0) + 1
                if k < RETRIES: A['missed'].append(dict(c, tries=k))
                else: print(f"[poly_agg] dropped after {k} tries: {c['event']} {c['cond']}", flush=True)
            try: os.remove(os.path.join(V.PH, 'trades', f"{c['cond']}.jsonl.gz"))
            except OSError: pass


# ---- what the new list would have changed: the live flag rule (sharp/sharp_live.py main() and grade()) on the same trades, once per list
FLAG_LG = {'nfl', 'nba', 'nhl', 'cfb', 'cbb', 'mlb', 'wnba', 'epl', 'bun', 'ucl', 'mls'}; SOCCER = {'epl', 'bun', 'ucl', 'mls'}
SIZED = {'soccer A', 'soccer B', 'nba B'}          # sharp lanes with real money (12/30)


def flags(tape, L):
    """{(game, market type, side): lane} under list L."""
    rank = {a['w']: a['rank'] for a in L['accounts']}; own = {a['w']: set(a.get('sport_top50') or []) for a in L['accounts']}; out = {}
    for slug, mt, st, outs, F in tape:
        lg = slug.split('-')[0]
        if lg not in FLAG_LG: continue
        sp = 'soccer' if lg in SOCCER else lg; sides = {True: set(), False: set()}; flag = None
        for t, w, first in F:
            if w not in rank: continue
            sides[first].add(w)
            if flag is None and not sides[not first] and (rank[w] <= 50 or sp in own[w] or len(sides[first]) >= 2): flag = (t, first)
        if not flag: continue
        t, s = flag; W = sides[s]; g = 'watch' if sp == 'nba' and len(W) < 2 else 'A' if any(sp in own[w] for w in W) else 'B'; k = (slug, mt, outs[0 if s else 1])
        if k not in out or t < out[k][0]: out[k] = (t, f'{sp} {g}')          # one bet per game, market type and side: the first line flagged
    return {k: v[1] for k, v in out.items()}


def flag_change(tape, old, new, since_ts):
    tape = [x for x in tape if x[2] >= since_ts]; O, N = flags(tape, old), flags(tape, new); R = {}
    for k in set(O) | set(N):
        for lane, col in ((O.get(k), 0), (N.get(k), 1)):
            if lane: R.setdefault(lane, [0, 0, 0, 0])[col] += 1
        if O.get(k) != N.get(k):
            if O.get(k): R[O[k]][2] += 1          # gone from this lane
            if N.get(k): R[N[k]][3] += 1          # new in this lane
    return dict(old=len(O), new=len(N), same=sum(O[k] == N.get(k) for k in O), gone=len(set(O) - set(N)), added=len(set(N) - set(O)), regraded=sum(k in N and O[k] != N[k] for k in O), lanes=R)


def report(old, new, games, stat, fc, a, b, made, short):
    o = {x['w']: x for x in old['accounts']}; n = {x['w']: x for x in new['accounts']}; kept = set(o) & set(n)
    line = lambda x: f"| {x['w']} | {x['rank']} | {x['clv']} | {x['fills']} | {x['games']} | {', '.join(x.get('sport_top50') or []) or '-'} |"
    bars = [('Old accounts still on the list', f'{len(kept)} of {len(o)}', len(kept) >= MIN_KEPT * len(o), f'{MIN_KEPT:.0%} or more'),
            ('Specialists', f"{len(old.get('specialists') or [])} -> {len(new['specialists'])}", len(new['specialists']) >= 0.5 * len(old.get('specialists') or []), 'half or more kept'),
            ('Markets whose trades could not be read', f"{stat['unread']} of {stat['markets']}", True, f'{MAX_UNREAD:.0%} at most, asked for again next time')]
    diff = fc['gone'] + fc['added'] + fc['regraded']
    L = [f"# Sharp account list: PROPOSAL, not in use", '', f"Made {made}. The list in use is unchanged (built {old.get('built')}, games through {old.get('history_through')}).",
         "To switch, on Kirk's Mac, only on Sean's OK (it makes its own fresh copy, commits, pushes through the guard and reads back):", '', '```', "bash ~/.openclaw/workspace/tools/betting/sharp_list_switch.sh switch --ref \"<Sean's words>\"", "bash ~/.openclaw/workspace/tools/betting/sharp_list_switch.sh undo --ref \"<Sean's words>\"", '```', '',
         f"- **Accounts:** {len(n) - len(kept)} in, {len(o) - len(kept)} out, {len(kept)} stay.",
         f"- **Flags:** {diff} would have been different: {fc['gone']} gone, {fc['added']} new, {fc['regraded']} with another grade. {fc['same']} of {fc['old']} stay the same.",
         f"- **Accounts scored:** {old['scored']} -> {new['scored']}.", '', f"## Games, {a} to {b}", '', '| League | Our schedule | Polymarket listed | New $10k+ markets | |', '|---|---|---|---|---|']
    L += [f"| {NAME.get(lg, lg.upper())} | {'-' if e is None else e} | {f} | {stat['by'].get(lg, 0)} | {s}{f' (short on {len(short[lg])} days)' if lg in short else ''} |" for lg, e, f, s in games]
    L += ['', 'La Liga, Serie A and Ligue 1 are not counted. They never were, and no live flag uses them.']
    L += ['', '## Flags on the same trades, old list against new', '', f"Games since {fc['since']}. Only markets with $10,000 or more traded, so the counts differ from the bet record. The new list was built on these same games, so do not read results into it.", '',
          '| Lane | Old list | New list | Gone | New | |', '|---|---|---|---|---|---|'] + [f"| {k} | {v[0]} | {v[1]} | {v[2]} | {v[3]} | {'real money' if k in SIZED else ''} |" for k, v in sorted(fc['lanes'].items())]
    L += ['', '## Checks', '', '| Check | Now | Bar | |', '|---|---|---|---|'] + [f"| {k} | {v} | {bar} | {'ok' if ok else 'MISSED'} |" for k, v, ok, bar in bars]
    H = ['', '| Account | Rank | Points per bet against the close | Bets | Games | Own-sport top 50 |', '|---|---|---|---|---|---|']
    L += ['', f"## In ({len(n) - len(kept)}), new rank"] + H + [line(n[w]) for w in sorted(set(n) - kept, key=lambda w: n[w]['rank'])] + ['', f"## Out ({len(o) - len(kept)}), old rank"] + H + [line(o[w]) for w in sorted(set(o) - kept, key=lambda w: o[w]['rank'])]
    return '\n'.join(L) + '\n'


def propose():
    """Build the next list and save it BESIDE the one in use, with a report. Never touches LIST or AGG. Any refusal or thin answer raises."""
    import polymarket_history as PH
    if not (os.path.exists(AGG) and os.path.exists(LIST)): raise BadUpdate('the record or the list in use is missing')
    base = dict(list=sha(LIST), record=sha(AGG)); A = json.load(gzip.open(AGG, 'rt')); old = json.load(open(LIST)); through = A.get('through') or '2026-11-01'
    now = dt.datetime.now(dt.timezone.utc); T0 = time.time(); cutoff = T0 - 6 * 3600          # settled: started 6h+ ago
    day = lambda d, k: (dt.date.fromisoformat(d) + dt.timedelta(days=k)).isoformat(); last = (now.astimezone(ZoneInfo('America/New_York')).date() - dt.timedelta(days=2)).isoformat()      # yesterday's late games may not be settled yet
    a = day(through, -OVERLAP); again = {lg: max(min(ds), day(through, -60)) for lg, ds in (A.get('short') or {}).items() if ds}          # days that came back short last time are read again
    stat = dict(markets=0, unread=0, by={}, tape=[]); found = {}; seen = set(); missed = A.get('missed') or []; A['missed'] = []
    if missed: add_all(A, missed, stat, PH)
    for tag in [t for t in PH.TAGS if t != 'ufc' and t not in NEVER] + list(PH.TAG_ALIAS):
        lg_ = {'bundesliga': 'bun'}.get(tag, PH.TAG_ALIAS.get(tag, tag)); frm = min(a, again.get(lg_, a))
        for E in gamma.pages(PH.G, tag_slug=tag, closed='true', order='endDate', ascending='true', end_date_min=f'{frm}T00:00:00Z'):
            for e in E:
                m = PH.GAME.match(e.get('slug') or '')
                if m and e['slug'] not in seen: seen.add(e['slug']); D = found.setdefault(m.group(1), {}); D[m.group(4)] = D.get(m.group(4), 0) + 1
            if time.time() - T0 > BUDGET_S: raise BadUpdate(f'out of time while reading {tag}')
            C = new_markets(E, A, frm, cutoff, PH)
            for c in C: c['tag'] = PH.TAG_ALIAS.get(tag, tag)
            add_all(A, C, stat, PH)
        print(f"[poly_agg] {tag}: {stat['markets']} new markets so far ({stat['unread']} unread), {time.time() - T0:.0f}s", flush=True)
    b = max(last, a); rows, P, short = compare_games(expected(a, b), found, a, b)
    P += [f"{NAME.get(lg, lg.upper())}: {f} games but no $10,000 market" for lg, e, f, s in rows if lg in BUSY and sum(n for d, n in (found.get(lg) or {}).items() if day(through, 2) <= d <= b) >= 5 and not stat['by'].get(lg)]
    if stat['unread'] > max(5, MAX_UNREAD * stat['markets']): P.append(f"trades could not be read for {stat['unread']} of {stat['markets']} new markets")
    new = build_list(A)
    if len(new['accounts']) < 200: P.append(f"the new list holds {len(new['accounts'])} accounts, not 200")
    if new['scored'] < old['scored']: P.append(f"accounts scored fell from {old['scored']} to {new['scored']} (the record only grows)")
    for r in rows: print(f"[poly_agg] games {r}", flush=True)
    if P: raise BadUpdate('; '.join(P))
    A['short'] = short; s60 = max(T0 - 60 * 86400, epoch(day(through, 0) + ' 00:00:00+00')); fc = flag_change(stat['tape'], old, new, s60); fc['since'] = dt.datetime.fromtimestamp(s60, dt.timezone.utc).strftime('%Y-%m-%d')
    new['proposal'] = dict(made=now.strftime('%Y-%m-%dT%H:%M:%SZ'), made_from=base, flags={k: v for k, v in fc.items() if k != 'lanes'}); text = report(old, new, rows, stat, fc, a, b, new['proposal']['made'], short)
    save(A, P_AGG); put(P_LIST, json.dumps(new, indent=0)); put(REPORT, text)
    print(f"[poly_agg] PROPOSAL saved, the list in use is unchanged: {new['scored']} accounts scored, {fc['old']} flags on the old list, {fc['gone'] + fc['added'] + fc['regraded']} different on the new one", flush=True)


if __name__ == '__main__':
    a_ = sys.argv[1:]
    try:
        if '--init' in a_: init()
        elif '--propose' in a_: propose()
        else: print(__doc__); sys.exit(2)
    except Exception as e:
        print(f"::error::No new proposal, the sharp account list in use is unchanged: {type(e).__name__}: {e}", flush=True); sys.exit(1)
