"""NFL rain-forecast under (Barrett's rule), LIVE at 0.25u from 12/18 (Sean: "NFL rain live at 0.25u yeah").

Research: workspace research/nfl/NFL_RAIN_UNDER_2026-12-18.md (pre-reg v2 6ddec7f4, 2022-26: 68-43-2, +17.4% at real closing prices on 113).
Rule (exactly the backtest's forecast logic, research/nfl/rain_under_1218/scripts/analyze.py forecast()):
  - NFL regular season, outdoor stadium or retractable roof listed OPEN (the wind rules' roof check, sharp/roofs.py).
  - Forecast = GFS MOS (Iowa State Mesonet), the home stadium's airport station (fallback station if the first has no run).
    The run used is the LATEST model run whose cycle time is at least 10 h before kickoff (runs are 00/06/12/18Z), so the call is pinned
    to one run and never changes once that run is in. No bet until that run has been pulled.
  - Fires when the highest 6-hour rain chance (P06) in any 6-hour period overlapping kickoff .. kickoff + 3h15m is 50% or more.
  - Skip when any forecast hour from kickoff - 1.5h to the window end + 1.5h is 34F or colder, or shows snow / freezing rain (typ S or Z).
  - Bet: full-game UNDER, 0.25u. One bet per game: if wind1014 (or any higher-priority rule) already bets the game's total under, this
    rule does not add a second bet (systems.py 'taken' guard; this rule is last in the priority order).
  - Stop: after RAIN_LIVE_MAX (40) live bets, new fires go to the paper lane nfl_rain_under_paper for Sean's review.
"""
import datetime as dt, gzip, json, os

LIVE_TAG = 'nfl_rain_under'
PAPER_TAG = 'nfl_rain_under_paper'
LIVE_FROM = '2026-12-18T22:00:00Z'      # 5 PM ET Fri 12/18 (no NFL game qualifies this weekend; first live bets are next week's games)
RAIN_LIVE_MAX = 40
POP_MIN = 50.0
LEAD_H = 10
COLD_F = 34.0
WINDOW = dt.timedelta(hours=3, minutes=15)
# home team (ESPN abbreviation) -> GFS MOS stations, primary first (research/nfl/rain_under_1218/scripts/mos_pull.py STATION, by stadium).
# Dome / fixed-roof teams are not listed (no forecast -> no bet); retractable-roof teams are listed so an OPEN roof can fire.
STATIONS = {'BUF': ['KBUF'], 'GB': ['KGRB'], 'PIT': ['KAGC', 'KPIT'], 'PHI': ['KPHL'], 'NYG': ['KTEB', 'KEWR'], 'NYJ': ['KTEB', 'KEWR'],
            'NE': ['KOWD', 'KBOS'], 'WSH': ['KADW', 'KDCA'], 'WAS': ['KADW', 'KDCA'], 'BAL': ['KBWI'], 'CLE': ['KBKL', 'KCLE'],
            'CIN': ['KLUK', 'KCVG'], 'TEN': ['KBNA'], 'CAR': ['KCLT'], 'TB': ['KTPA'], 'MIA': ['KOPF', 'KMIA'], 'JAX': ['KJAX'],
            'KC': ['KMKC', 'KMCI'], 'DEN': ['KDEN'], 'SEA': ['KBFI', 'KSEA'], 'SF': ['KSJC'], 'CHI': ['KMDW'],
            'LAC': ['KCQT', 'KLAX'], 'LAR': ['KCQT', 'KLAX'],
            # retractable roofs (fire only when sharp/roofs.py says the roof is open)
            'ATL': ['KATL'], 'HOU': ['KHOU'], 'IND': ['KIND'], 'DAL': ['KDFW'], 'ARI': ['KPHX']}


def P(s):
    return dt.datetime.strptime(s[:19].replace('T', ' '), '%Y-%m-%d %H:%M:%S').replace(tzinfo=dt.timezone.utc)


def fnum(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def target_run(ko):
    """The latest 00/06/12/18Z cycle at least LEAD_H hours before kickoff."""
    t = ko - dt.timedelta(hours=LEAD_H)
    return t.replace(hour=t.hour - t.hour % 6, minute=0, second=0, microsecond=0)


def evaluate(rows_by_station, ko, stations, require_target=True):
    """rows_by_station: {station: [{'runtime','ftime','p06','tmp','typ'}, ...]} (any number of runs). Returns a dict:
    status 'fire' | 'no' | 'wait' (the pinned run is not in yet) | 'no_data'; plus station, run, lead_h, pop, cold, snow, tmin.
    Same selection as the backtest: the first station that HAS a run at or before kickoff - LEAD_H, its latest such run.
    require_target=True (live): that run must be the pinned target cycle, else 'wait' (a newer run that still counts may come)."""
    tr = target_run(ko); end = ko + WINDOW
    for st in stations:
        rows = rows_by_station.get(st) or []
        runs = sorted({r['runtime'] for r in rows if r.get('runtime') and P(r['runtime']) <= ko - dt.timedelta(hours=LEAD_H)})
        if not runs: continue
        rt = runs[-1]
        if require_target and P(rt) < tr: return dict(status='wait', station=st, run=rt, target=tr.strftime('%Y-%m-%d %H:%M:%S'))
        pop = None; cold = False; snow = False; temps = []
        for r in rows:
            if r.get('runtime') != rt: continue
            ft = P(r['ftime'])
            p = fnum(r.get('p06'))
            if p is not None and ft - dt.timedelta(hours=6) < end and ft > ko:
                pop = max(pop if pop is not None else -1.0, p)
            if ko - dt.timedelta(hours=1.5) <= ft <= end + dt.timedelta(hours=1.5):
                t = fnum(r.get('tmp'))
                if t is not None:
                    temps.append(t)
                    if t <= COLD_F: cold = True
                if (r.get('typ') or '').strip() in ('S', 'Z'): snow = True
        if pop is None: continue
        out = dict(station=st, run=rt, lead_h=round((ko - P(rt)).total_seconds() / 3600, 1), pop=pop, cold=cold, snow=snow,
                   tmin=min(temps) if temps else None, tmax=max(temps) if temps else None)
        out['status'] = 'fire' if (pop >= POP_MIN and not cold and not snow) else 'no'
        return out
    return dict(status='no_data')


def why_text(res, away_name, home_name):
    """Plain-words trigger line with FULL team names (Sean: full names in alerts)."""
    run = P(res['run'])
    t = f", {res['tmin']:.0f}-{res['tmax']:.0f}F" if res.get('tmin') is not None else ''
    return (f"{away_name} @ {home_name}: rain chance {res['pop']:.0f}% in the game window (GFS MOS {res['station']}, "
            f"{run:%m/%d %H}Z run, {res['lead_h']:.0f} h before kickoff{t}); full-game under 0.25u")


def load_mos(path, event_id):
    """({station: rows}, home abbreviation) for one ESPN event from data/nfl/weather/mos.jsonl (one line per event x station x model run)."""
    out = {}; home = None
    if not path or not os.path.exists(path): return out, home
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt') as f:
        for l in f:
            try: r = json.loads(l)
            except Exception: continue
            if str(r.get('espn_id')) != str(event_id): continue
            home = r.get('home') or home
            out.setdefault(r['station'], []).extend(dict(x, runtime=r['runtime']) for x in r.get('rows') or [])
    return out, home


def trigger(path, event_id, ko, now, away_name, home_name, fired):
    """(tag, why) when the rule fires for this game, else None. Pinned run; if it is still missing inside the last 2 hours the latest run at
    least LEAD_H before kickoff is used (still a forecast from 10+ h out, as the rule says)."""
    rows, home = load_mos(path, event_id)
    if not rows: return None
    stations = [s for s in (STATIONS.get(home) or []) if s in rows] or sorted(rows)
    res = evaluate(rows, ko, stations, require_target=True)
    if res['status'] == 'wait' and (ko - now).total_seconds() <= 2 * 3600:
        res = evaluate(rows, ko, stations, require_target=False)
    if res['status'] != 'fire': return None
    return tag_for(fired, event_id), why_text(res, away_name, home_name)


def live_count(fired):
    """Live nfl_rain_under fills so far (not voided, not stacked)."""
    return sum(1 for k, f in fired.items() if isinstance(f, dict) and f.get('tag') == LIVE_TAG and f.get('fill_id') and not f.get('void') and not f.get('stacked'))


def tag_for(fired, event_id):
    """LIVE_TAG until RAIN_LIVE_MAX live bets exist; a game that already has a live rain fill keeps LIVE_TAG (so it never shows as lapsed)."""
    if f"{event_id}:{LIVE_TAG}" in fired: return LIVE_TAG
    return LIVE_TAG if live_count(fired) < RAIN_LIVE_MAX else PAPER_TAG
