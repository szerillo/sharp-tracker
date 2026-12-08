#!/usr/bin/env python3
"""12/8 (Sean): what the props lane would have flagged during its 12/5-12/8 outage (props_live crashed on every check: loggers/ was
missing from props.yml's sparse checkout). Replays the UNCHANGED sharp/props_live.main over Odds API historical snapshots:
  - a clock steps every STEP minutes from START to END; at each step props_live.NOW is the clock and its `get` is answered from the
    historical endpoints at that time (events list = historical events, event odds = historical event odds at the clock time)
  - the lane's own window (0.15 < h <= 1), first-sighting dedupe, fair checks, close check (<= 12 min) and ESPN box-score grading all run
    as written; only the data source changes
  - every event-odds call also asks for the exchange books (novig, prophetx, kalshi, polymarket) so the row can show the exchange price at
    the same moment; props_live ignores them (not in its BOOKS)
Differences from the live lane (stated in the report): the clock steps every 8 minutes, not 4; a historical snapshot is the latest at or
before the clock time (5-minute snapshots), so staleness is judged against snapshot age the same way the live job judges it.
Usage: ODDS_API_KEY=... python3 sharp/research/props_replay.py 2026-12-05T04:30:00Z 2026-12-08T18:00:00Z out.json"""
import os, sys, json, time, urllib.request, urllib.parse, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
from sharp import props_live as PL
KEY = os.environ['ODDS_API_KEY']; API = 'https://api.the-odds-api.com/v4'
EXCH = 'novig,prophetx,kalshi,polymarket'; STEP = int(os.environ.get('REPLAY_STEP_MIN', 8))
CACHE = {}; SPENT = [0]; LAST = [None]


def raw(u):
    if u in CACHE: return CACHE[u]
    for i in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker-replay'}), timeout=40)
            SPENT[0] += int(r.headers.get('x-requests-last') or 0); LAST[0] = r.headers.get('x-requests-remaining')
            CACHE[u] = json.load(r); return CACHE[u]
        except urllib.error.HTTPError as e:
            if e.code in (401, 404, 422): CACHE[u] = None; return None
            time.sleep(2 * (i + 1))
        except Exception: time.sleep(2 * (i + 1))
    return None


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


EVENTS = {}       # sport key -> {id: event}


def events_for(sk, start, end):
    """Historical events lists every 6 hours across the window (1 credit each); the union is the slate."""
    if sk in EVENTS: return
    E = {}; t = start - dt.timedelta(hours=6)
    while t <= end:
        d = raw(f"{API}/historical/sports/{sk}/events?apiKey={KEY}&date={iso(t)}")
        for e in (d or {}).get('data') or []: E[e['id']] = e
        t += dt.timedelta(hours=6)
    EVENTS[sk] = E


SNAPS = {}        # (event id, clock) -> raw historical payload incl. exchanges


def fake_get(u):
    now = PL.NOW
    if u.startswith('https://site.api.espn.com'): return raw(u)
    p = urllib.parse.urlparse(u); q = dict(urllib.parse.parse_qsl(p.query)); parts = p.path.split('/')
    # /v4/sports/{sk}/events  or  /v4/sports/{sk}/events/{id}/odds
    sk = parts[3]
    if parts[-1] == 'events':
        return [e for e in EVENTS.get(sk, {}).values() if PL.ts(e['commence_time']) > now - dt.timedelta(hours=4)]
    eid = parts[5]
    books = q['bookmakers'] + ',' + EXCH
    d = raw(f"{API}/historical/sports/{sk}/events/{eid}/odds?apiKey={KEY}&bookmakers={books}&markets={q['markets']}&oddsFormat=decimal&date={iso(now)}")
    if not d: return None
    SNAPS[(eid, iso(now), q['markets'])] = d
    data = d.get('data') or {}
    keep = set(q['bookmakers'].split(','))
    return dict(data, bookmakers=[b for b in data.get('bookmakers') or [] if b['key'] in keep])


def exchange_quote(row):
    """The exchange prices for the row's player / line / side in the snapshot that flagged it."""
    out = {}
    for (eid, clock, mk), d in SNAPS.items():
        if eid != row['odds_id'] or clock != row['flagged'] or row['market'] not in mk.split(','): continue
        for b in (d.get('data') or {}).get('bookmakers') or []:
            if b['key'] not in EXCH.split(','): continue
            for m in b['markets']:
                if m['key'] != row['market']: continue
                for o in m['outcomes']:
                    if PL.nm(o.get('description')) != PL.nm(row['player']): continue
                    if row['market'] == 'player_anytime_td':
                        if o['name'] == 'Yes': out[b['key']] = o['price']
                    elif o.get('point') == row['line'] and o['name'].lower() == row.get('side', 'under'): out[b['key']] = o['price']
    return out


def main():
    start, end, out = PL.ts(sys.argv[1]), PL.ts(sys.argv[2]), sys.argv[3]
    tmp = os.path.join(ROOT, '_replay'); os.makedirs(tmp, exist_ok=True)
    PL.PAPER = os.path.join(tmp, 'props_paper.jsonl'); PL.OUT = os.path.join(tmp, 'props_live.json')
    open(PL.PAPER, 'w').close()
    PL.get = fake_get; PL.KEY = KEY
    for sp, (sk, _, _) in PL.PLAN.items(): events_for(sk, start, end + dt.timedelta(hours=2))
    print(f"[replay] events: { {sk: len(v) for sk, v in EVENTS.items()} }", flush=True)
    t = start; steps = 0
    while t <= end:
        PL.NOW = t
        soon = any(0 < (PL.ts(e['commence_time']) - t).total_seconds() / 3600 <= 1.2 for E in EVENTS.values() for e in E.values())
        if soon:
            PL.main(); steps += 1
        t += dt.timedelta(minutes=STEP)
    # grading pass at the real time (box scores)
    PL.NOW = dt.datetime.now(dt.timezone.utc); PL.main()
    rows = [json.loads(l) for l in open(PL.PAPER)]
    for r in rows: r['exchange'] = exchange_quote(r)
    json.dump(dict(window=[sys.argv[1], sys.argv[2]], step_min=STEP, steps_run=steps, credits=SPENT[0], remaining=LAST[0],
                   events={sk: len(v) for sk, v in EVENTS.items()}, rows=rows), open(out, 'w'), indent=1)
    print(f"[replay] {len(rows)} rows, {steps} steps, {SPENT[0]} credits, {LAST[0]} left -> {out}")


if __name__ == '__main__':
    main()
