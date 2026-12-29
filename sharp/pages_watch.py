"""Fail-loud check that GitHub Pages is publishing (Kirk, 11/25: Pages failed every deploy from 20:10Z to 23:30Z while main kept fresh
data). Compares the 'built' time of the live bet_log.json on the site with the one on main. If main is newer and the live copy is more
than LAG_MIN minutes old, send one phone alert (ntfy, NTFY_TOPIC) per hour and note it in data/state/pages_watch.json.
11/26 (Kirk): the same check for the state files Kirk's jobs read. tennis_watch.json sat 42 hours unbuilt (its script crashed every run
after 11/24 10:09Z) while bet_log.json stayed fresh, and only one default-priority audit ping went out. Runs right after the bet tracker:
any file in WATCH whose 'built' trails this run's bet_log by more than LAG_MIN minutes (2 or more missed builds) alerts, once an hour per file."""
import os, json, urllib.request, datetime as dt
LIVE = 'https://szerillo.github.io/sharp-tracker/data/state/bet_log.json'
OUT = os.path.join(os.path.dirname(__file__), '..', 'data', 'state', 'pages_watch.json')
WATCH = ('data/state/tennis_watch.json', 'data/state/props_live.json')
LAG_MIN = 45      # 12/26: was 30. The board is saved only when it changed, so a quiet hour can leave a good board about 25 min old
def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
def main():
    now = dt.datetime.now(dt.timezone.utc)
    try: st = json.load(open(OUT))
    except Exception: st = {}
    main_built = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'data', 'state', 'bet_log.json')))['built']
    try:
        live_built = json.loads(urllib.request.urlopen(urllib.request.Request(LIVE + f'?t={int(now.timestamp())}', headers={'Cache-Control': 'no-cache'}), timeout=30).read())['built']
    except Exception as e:
        live_built = None
    lag = (ts(main_built) - ts(live_built)).total_seconds() / 60 if live_built else None
    stale = live_built is None or ((now - ts(live_built)).total_seconds() > LAG_MIN * 60 and ts(main_built) > ts(live_built))
    st.update(checked=now.strftime('%Y-%m-%dT%H:%M:%SZ'), live_built=live_built, main_built=main_built, lag_min=round(lag) if lag is not None else None, stale=stale)
    if stale and (not st.get('alerted') or (now - ts(st['alerted'])).total_seconds() > 3600):
        msg = (f"Pages is not publishing: the live board's bet log is from {live_built or 'unknown (fetch failed)'}, main has {main_built}. "
               "The board's data still loads from main; check the pages workflow.")
        topic = os.environ.get('NTFY_TOPIC')
        if topic:
            try: urllib.request.urlopen(urllib.request.Request(f'https://ntfy.sh/{topic}', data=msg.encode(), headers={'Title': 'Board not publishing', 'Priority': 'high'}), timeout=15); st['alerted'] = st['checked']
            except Exception as e: print('ntfy failed', e)
        print('ALERT', msg)
    if not stale: st.pop('alerted', None)
    lag_files = {}
    for f in WATCH:
        try: b = json.load(open(os.path.join(os.path.dirname(__file__), '..', f))).get('built')
        except Exception: b = None
        lag_ = (ts(main_built) - ts(b)).total_seconds() / 60 if b else None
        lim = LAG_MIN
        if f.endswith('props_live.json'):     # 12/4: built by the props job (2-minute loop in the slate, an hourly idle pass otherwise)
            try:
                import importlib; PL = importlib.import_module("props_loop") if __package__ in (None, "") else importlib.import_module("sharp.props_loop")
                if not PL.games_soon(now, 65): lim = 75
            except Exception: pass
        bad = lag_ is None or lag_ > lim
        prev = (st.get('files') or {}).get(f) or {}
        rec = dict(built=b, lag_min=round(lag_) if lag_ is not None else None, stale=bad)
        if bad:
            rec['alerted'] = prev.get('alerted')
            if not prev.get('alerted') or (now - ts(prev['alerted'])).total_seconds() > 3600:
                msg = (f"{f.split('/')[-1]} is not rebuilding: built {b or 'unknown'}, the bet log is {main_built} ({rec['lag_min']} min behind). "
                       "Jobs that read this file are working from old rows; check its step in the signals log.")
                topic = os.environ.get('NTFY_TOPIC')
                if topic:
                    try: urllib.request.urlopen(urllib.request.Request(f'https://ntfy.sh/{topic}', data=msg.encode(), headers={'Title': 'State file stale', 'Priority': 'high'}), timeout=15); rec['alerted'] = st['checked']
                    except Exception as e: print('ntfy failed', e)
                else:
                    # 12/8: props_live.json sat 74 hours stale with 'alerted': null. The check saw it every run, but NTFY_TOPIC was empty in
                    # this job, so no phone alert was ever sent and nothing said so. Say it, and fail the step's annotation loudly.
                    rec['alert_unsent'] = 'NTFY_TOPIC is not set in this job: the phone alert was NOT sent'
                    print('::error::' + rec['alert_unsent'] + ' (' + f.split('/')[-1] + ')')
                print('ALERT', msg)
        lag_files[f] = rec
    st['files'] = lag_files
    json.dump(st, open(OUT, 'w'), indent=1); print('[pages_watch]', json.dumps(st))
if __name__ == '__main__': main()
