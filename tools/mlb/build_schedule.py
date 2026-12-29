#!/usr/bin/env python3
"""MLB schedule file for the PAPER MLB strikeouts props lane (sprint row F9, Kirk Dec 17).

Writes data/mlb/schedule.json in the SAME shape as the sharp-tracker's other data/<sport>/schedule.json files
(a dict of game entries, ESPN-style), because the readers live there:
  - sharp/props_loop.py games_soon(): iterates S.values(), reads e['start'] (ISO UTC) -> wakes the props loop
  - sharp/props_paper_1217.py sched_game()/played_day_before()/roster(): reads home_team/away_team .displayName and .id
    (ESPN team ids, used for ESPN roster URLs) and g['event_id'] (logged as the ESPN event id)
  - tools/betting/tracker_ci_watch.py games_within(): g['start'], g['completed']

Sources (both free, no key): MLB Stats API schedule (game list, status, probable pitchers; primary) + ESPN scoreboard/teams
(ESPN event id + ESPN team id, so the tracker's ESPN lookups stay correct). A game ESPN can't match keeps no event_id
(props_paper_1217 then falls back to its own ESPN lookup) and is keyed 'mlb-<gamePk>'.

Regular season -> data/mlb/schedule.json (what wakes the props job; the lane is 'from opening day').
Spring training -> data/mlb/spring_schedule.json (kept OUT of schedule.json so spring games never wake the props job).
Postponed/cancelled games, and games whose time MLB hasn't set yet (startTimeTBD), keep an entry but have no 'start',
so they never wake anything at a wrong time. Re-run the build to pick up set times, probables and postponements.

Usage:
  build_schedule.py                       fetch + write both files atomically (fails loud: exit 2 on fetch/parse errors)
  build_schedule.py --no-espn             skip the ESPN enrichment (faster; event_id/ESPN team ids left out)
  build_schedule.py --has-games 2027-04-01 [--include-spring]
                                          no network: prints yes/no from the file, exit 0 = yes, 1 = no, 2 = file unreadable
"""
import argparse, datetime as dt, json, os, sys, tempfile, time, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT_DIR = os.path.join(ROOT, 'data', 'mlb')
REG = os.path.join(OUT_DIR, 'schedule.json')
SPRING = os.path.join(OUT_DIR, 'spring_schedule.json')
META = os.path.join(OUT_DIR, 'schedule_meta.json')
ET = ZoneInfo('America/New_York')
STATS = ('https://statsapi.mlb.com/api/v1/schedule?sportId=1&startDate={a}&endDate={b}'
         '&gameType=S,R&hydrate=probablePitcher,team')
ESPN_TEAMS = 'https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/teams'
ESPN_DAY = 'https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/scoreboard?dates={d}&limit=100'
DEAD = {'Postponed', 'Cancelled', 'Canceled'}
MIN_ESPN_MATCH = 0.90          # below this share of regular-season games matched to ESPN -> fail loud (unless --allow-partial)


class Fail(Exception):
    pass


def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (kirk mlb schedule)'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise Fail(f'fetch failed after {tries} tries: {url} -> {type(last).__name__}: {last}')


def iso_z(s):
    """'2027-04-01T17:10:00Z' -> datetime UTC"""
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(dt.timezone.utc)


def zfmt(t):
    return t.strftime('%Y-%m-%dT%H:%MZ')          # same style as the ESPN-built files ('2026-10-28T23:00Z')


ALIAS = {'athleticsathletics': 'athletics', 'oaklandathletics': 'athletics'}   # ESPN scoreboard says 'Athletics Athletics'


def norm(name):
    n = ''.join(ch for ch in (name or '').lower() if ch.isalnum())
    return ALIAS.get(n, n)


def fetch_stats(season):
    a, b = f'{season}-01-01', f'{season}-12-31'
    d = get(STATS.format(a=a, b=b))
    if not isinstance(d, dict) or 'dates' not in d:
        raise Fail('MLB Stats API: unexpected response (no "dates")')
    games = []
    for day in d['dates']:
        for g in day.get('games') or []:
            games.append(g)
    if not games:
        raise Fail(f'MLB Stats API returned 0 games for {season} (schedule not published, or API changed)')
    return games


def espn_team_map():
    d = get(ESPN_TEAMS)
    try:
        teams = [t['team'] for t in d['sports'][0]['leagues'][0]['teams']]
    except Exception as e:
        raise Fail(f'ESPN teams: unexpected response ({e})')
    m = {}
    for t in teams:
        info = dict(id=str(t['id']), abbr=t.get('abbreviation'), displayName=t.get('displayName'),
                    shortDisplayName=t.get('shortDisplayName'), name=t.get('name'), location=t.get('location'))
        m[norm(t.get('displayName'))] = info
    if len(m) < 30:
        raise Fail(f'ESPN teams: only {len(m)} teams (expected 30)')
    return m


def espn_events(et_dates):
    """ESPN scoreboard for each ET date -> list of (et_date, start_utc, home_norm, away_norm, event_id). Per-day failures are counted, not fatal."""
    out, bad = [], []
    for day in sorted(et_dates):
        try:
            d = get(ESPN_DAY.format(d=day.replace('-', '')), tries=2)
        except Fail:
            bad.append(day); continue
        for e in d.get('events') or []:
            try:
                comp = (e.get('competitions') or [{}])[0]
                c = {x.get('homeAway'): norm((x.get('team') or {}).get('displayName')) for x in comp.get('competitors') or []}
                out.append((day, iso_z(e['date']), c.get('home'), c.get('away'), str(e['id'])))
            except Exception:
                continue
    return out, bad


def team_block(t, espn_map):
    nm = t.get('name')
    e = espn_map.get(norm(nm)) if espn_map else None
    blk = dict(e) if e else dict(displayName=nm, abbr=t.get('abbreviation'))
    blk['mlb_id'] = t.get('id')
    if not e:
        blk.pop('id', None)                         # never put an MLB team id where the tracker expects an ESPN id
    return blk


def build(season, use_espn, allow_partial):
    raw = fetch_stats(season)
    now = zfmt(dt.datetime.now(dt.timezone.utc))
    espn_map = espn_team_map() if use_espn else None

    # one entry per gamePk; a postponed game shows on its old date (Postponed) and again on the new date -> keep the live one
    by_pk = {}
    for g in raw:
        try:
            pk, gt = int(g['gamePk']), g['gameType']
            st = (g.get('status') or {}).get('detailedState') or ''
            start = iso_z(g['gameDate'])
            tbd = bool((g.get('status') or {}).get('startTimeTBD'))       # MLB puts a fake 07:33Z/08:33Z time on these
            home, away = g['teams']['home'], g['teams']['away']
        except Exception as e:
            raise Fail(f'MLB Stats API: game missing fields ({type(e).__name__}: {e}) in {json.dumps(g)[:200]}')
        prev = by_pk.get(pk)
        if prev and prev['_dead'] is False and st in DEAD:
            continue
        pp = {}
        for side, t in (('away', away), ('home', home)):
            p = t.get('probablePitcher') or {}
            pp[side] = dict(name=p.get('fullName'), mlb_id=p.get('id')) if p else None
        by_pk[pk] = dict(_dead=st in DEAD, _start=start, _tbd=tbd, _home=norm(home['team'].get('name')), _away=norm(away['team'].get('name')),
                         gamePk=pk, game_type=gt, status=st, abstract=(g.get('status') or {}).get('abstractGameState'),
                         completed=(g.get('status') or {}).get('abstractGameState') == 'Final' and st not in DEAD,
                         date_et=g.get('officialDate') or start.astimezone(ET).date().isoformat(), official_date=g.get('officialDate'),
                         start_tbd=tbd,
                         double_header=g.get('doubleHeader'), game_number=g.get('gameNumber'),
                         away_team=team_block(away['team'], espn_map), home_team=team_block(home['team'], espn_map),
                         away=None, home=None, venue=(g.get('venue') or {}).get('name'),
                         probable_pitchers=pp, fetched=now, league='mlb')
        e = by_pk[pk]
        e['away'], e['home'] = e['away_team'].get('abbr'), e['home_team'].get('abbr')

    # ESPN event ids (regular season only; that's what the paper lane logs)
    matched = 0
    reg_live = [e for e in by_pk.values() if e['game_type'] == 'R' and not e['_dead']]
    bad_days = []
    if use_espn and reg_live:
        ev, bad_days = espn_events({e['date_et'] for e in reg_live})
        # pair by (ET date, home, away); doubleheaders paired in start order (MLB TBD times sort last, ESPN TBD = 04:00Z sorts first,
        # so order by MLB game_number / ESPN event id instead of time when a TBD is present)
        E = {}
        for (day, s, h, a, eid) in ev:
            E.setdefault((day, h, a), []).append((s, eid))
        M = {}
        for e in reg_live:
            M.setdefault((e['date_et'], e['_home'], e['_away']), []).append(e)
        for k, games in M.items():
            cand = E.get(k) or []
            if not cand: continue
            games.sort(key=lambda x: (x.get('game_number') or 1, x['_start']))
            cand.sort(key=lambda x: (x[0], int(x[1])) if not any(g['_tbd'] for g in games) else int(x[1]))
            for g, (s, eid) in zip(games, cand):
                g['event_id'] = eid; matched += 1
        share = matched / len(reg_live)
        if share < MIN_ESPN_MATCH and not allow_partial:
            raise Fail(f'ESPN match only {matched}/{len(reg_live)} = {share:.0%} (< {MIN_ESPN_MATCH:.0%}); '
                       f'{len(bad_days)} ESPN day fetches failed. Re-run, or --allow-partial / --no-espn.')

    reg, spring = {}, {}
    for pk, e in sorted(by_pk.items(), key=lambda kv: kv[1]['_start']):
        if not e['_dead'] and not e['_tbd']:
            e['start'] = zfmt(e['_start'])           # postponed/cancelled/time-TBD: no 'start', so nothing wakes on a wrong time
        e['start_utc'] = None if e['_tbd'] else zfmt(e['_start'])
        for k in ('_dead', '_start', '_tbd', '_home', '_away'):
            e.pop(k)
        key = e.get('event_id') or f'mlb-{pk}'
        (reg if e['game_type'] == 'R' else spring)[key] = e
    if not reg:
        raise Fail('0 regular-season games after parsing')
    meta = dict(generated_at=now, source='statsapi.mlb.com/api/v1/schedule (gameType S,R, probablePitcher)'
                + (' + ESPN scoreboard/teams ids' if use_espn else ''), season=season,
                regular_games=len(reg), spring_games=len(spring),
                regular_first=min(e['date_et'] for e in reg.values()), regular_last=max(e['date_et'] for e in reg.values()),
                espn_matched=matched if use_espn else None, espn_failed_days=bad_days,
                postponed_or_cancelled=sum(1 for e in reg.values() if e['status'] in DEAD),
                regular_time_tbd=sum(1 for e in reg.values() if e['start_tbd']))
    return reg, spring, meta


def write_atomic(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.tmp_', suffix='.json')
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(obj, f, separators=(',', ':'), sort_keys=False)
            f.flush(); os.fsync(f.fileno())
        json.load(open(tmp))                                       # readback before replacing
        os.replace(tmp, path)
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise


def has_games(day, include_spring=False):
    """True if any non-postponed game's ET date is `day` (YYYY-MM-DD). Raises on unreadable file."""
    dt.date.fromisoformat(day)
    paths = [REG] + ([SPRING] if include_spring else [])
    for p in paths:
        S = json.load(open(p))
        for e in S.values():
            if isinstance(e, dict) and e.get('date_et') == day and e.get('status') not in DEAD:
                return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--season', type=int, default=None, help='default: next season from Oct on, else this year')
    ap.add_argument('--has-games', metavar='YYYY-MM-DD')
    ap.add_argument('--include-spring', action='store_true')
    ap.add_argument('--no-espn', action='store_true')
    ap.add_argument('--allow-partial', action='store_true')
    a = ap.parse_args()
    if a.has_games:
        try:
            yes = has_games(a.has_games, a.include_spring)
        except Exception as e:
            print(f'ERROR: cannot read MLB schedule ({type(e).__name__}: {e})', file=sys.stderr); return 2
        print('yes' if yes else 'no'); return 0 if yes else 1
    today = dt.datetime.now(ET).date()
    season = a.season or (today.year + 1 if today.month >= 10 else today.year)
    try:
        reg, spring, meta = build(season, not a.no_espn, a.allow_partial)
        write_atomic(REG, reg); write_atomic(SPRING, spring); write_atomic(META, meta)
    except Exception as e:
        print(f'ERROR: MLB schedule build FAILED, files not changed: {type(e).__name__}: {e}', file=sys.stderr); return 2
    print(json.dumps(meta))
    return 0


if __name__ == '__main__':
    sys.exit(main())
