#!/usr/bin/env python3
"""GFS MOS forecasts (Iowa State Mesonet JSON API, free, no key) for NFL games in the next 60 hours: the forecast the rain-under rule fires on
(sharp/rain_under.py, LIVE 0.25u from 12/18). Only the run the rule is pinned to is fetched (the latest 00/06/12/18Z cycle at least 10 h
before kickoff, rain_under.target_run), once it should be published (cycle + 4 h); one request per station x run, paced. One line per event x station x model run in data/nfl/weather/mos.jsonl:
  ts, espn_id, kickoff_utc, away, home, away_name, home_name, station, runtime, rows: [{ftime, p06, tmp, typ}] for forecast hours from
  kickoff - 8h to kickoff + 10h. A (event, station, runtime) already in the file is not written again. Indoor venues and teams with no
  station are skipped (dome); retractable roofs are pulled and left to the systems roof check. Never raises (the workflow keeps going)."""
import datetime as dt, json, os, sys, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..')
sys.path.insert(0, ROOT)
from sharp import rain_under as RU

OUT = os.path.join(ROOT, 'data', 'nfl', 'weather', 'mos.jsonl')
ESPN = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard'
IEM = 'https://mesonet.agron.iastate.edu/api/1/mos.json?station={st}&model=GFS&runtime={rt}'      # one model run per request (light)
HORIZON_H = 60
T0 = time.time(); BUDGET_S = float(os.environ.get('MOS_BUDGET_S', 180))


def get(url, timeout=30, as_json=True):
    for i in range(3):
        if time.time() - T0 > BUDGET_S: return None
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sharp-tracker-mos'}), timeout=timeout) as r:
                b = r.read().decode()
            if b.startswith('Too many'): time.sleep(15 * (i + 1)); continue
            return json.loads(b) if as_json else b
        except urllib.error.HTTPError as e:
            print(f'[mos] HTTP {e.code} {url.split("?")[0]}'); time.sleep(15 * (i + 1) if e.code == 429 else 3)
        except Exception as e:
            print(f'[mos] fetch error {type(e).__name__}: {str(e)[:120]}'); time.sleep(3 * (i + 1))
    return None


def seen_keys():
    s = set()
    if os.path.exists(OUT):
        for l in open(OUT):
            try: r = json.loads(l); s.add((str(r['espn_id']), r['station'], r['runtime']))
            except Exception: pass
    return s


def norm_t(x):
    """'2026-12-18T12:00:00.000' / '2026-12-18 12:00' -> '2026-12-18 12:00:00' (the backtest's format)."""
    x = str(x).replace('T', ' ')[:19]
    return x + ':00' if len(x) == 16 else x


def main():
    now = dt.datetime.now(dt.timezone.utc); ts = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    sb = get(ESPN) or {}
    have = seen_keys(); new = []; games = []
    for ev in sb.get('events', []):
        try:
            ko = dt.datetime.fromisoformat(ev['date'].replace('Z', '+00:00')); comp = ev['competitions'][0]
        except Exception: continue
        h = (ko - now).total_seconds() / 3600
        if not (0 < h <= HORIZON_H): continue
        v = comp.get('venue') or {}
        t = {c['homeAway']: c['team'] for c in comp['competitors']}
        home = t['home'].get('abbreviation'); stations = RU.STATIONS.get(home)
        if not stations or ((v.get('address') or {}).get('country') not in (None, '', 'USA', 'US')): continue      # dome / international: no rule
        games.append(dict(id=str(ev['id']), ko=ko, t=t, home=home, stations=stations))
    cache = {}; got = 0; waiting = 0
    for g_ in games:
        tr = RU.target_run(g_['ko'])
        if now < tr + dt.timedelta(hours=4): waiting += 1; continue          # not published yet
        rt = tr.strftime('%Y-%m-%d %H:%M:%S')
        for st in g_['stations']:
            if (g_['id'], st, rt) in have: got += 1; break
            if (st, rt) not in cache:
                d = get(IEM.format(st=st, rt=tr.strftime('%Y-%m-%dT%H:%MZ'))); time.sleep(1.0)
                cache[(st, rt)] = (d or {}).get('data') or []
            rows = [{'ftime': norm_t(r.get('ftime_utc') or r.get('ftime')), 'p06': r.get('p06'), 'tmp': r.get('tmp'), 'typ': r.get('typ')} for r in cache[(st, rt)]]
            rows = [r for r in rows if g_['ko'] - dt.timedelta(hours=8) <= RU.P(r['ftime']) <= g_['ko'] + dt.timedelta(hours=10)]   # review 2.1: a 6h period ending up to ko+9h15m counts
            if not rows: continue                                           # this station has no such run: try the fallback station
            t = g_['t']; have.add((g_['id'], st, rt)); got += 1
            new.append(dict(ts=ts, espn_id=g_['id'], kickoff_utc=g_['ko'].strftime('%Y-%m-%dT%H:%M:%SZ'), away=t['away'].get('abbreviation'), home=g_['home'],
                            away_name=t['away'].get('displayName'), home_name=t['home'].get('displayName'), station=st, runtime=rt, rows=rows))
            break
    if new:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        try:
            from sharp.log_rotate import rotate; rotate(OUT)
        except Exception: pass
        with open(OUT, 'a') as f:
            for r in new: f.write(json.dumps(r) + '\n')
    print(f'[nfl mos] {len(games)} outdoor/retractable games in {HORIZON_H} h: {got} have their pinned run ({len(new)} new), {waiting} not published yet')


if __name__ == '__main__':
    try: main()
    except Exception as e: print(f'[nfl mos] failed: {type(e).__name__}: {e}')
