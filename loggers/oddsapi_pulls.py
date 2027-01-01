#!/usr/bin/env python3
"""Odds API historical pulls 1-6 (Sean OK'd Dec 14; brief: research/data_audit/ODDSAPI_PULL_BRIEF.md in the workspace).
Spend the credits left before the 15M plan renews (~Jan 3-4) on six archives, in priority order, never below --floor credits.

  1 lines     hourly game lines (h2h, spreads, totals; regions us+us2), NFL NBA NHL NCAAF NCAAB MLB, 2020-06 -> now,
              T-24h..T-1h every hour + T-60..T-10 every 10 minutes + close (T-5)
  2 eu        Pinnacle + EU/UK books (regions eu,uk), same games, open / T-60 / T-15 / close
  3 props     NBA/NHL/NFL props (props_archive core + extra markets), open / T-180 / T-60 (+ close for the extra markets;
              the core close is already archived at T-10 in data/oddsapi/derivs/<sport>_props.jsonl.gz), 2023-05 -> now
  4 soccer    EPL, La Liga, Serie A, Bundesliga, Ligue 1, UCL, UEL: h2h (3-way), spreads, totals; open / T-60 / T-15 / close
  5 mma       h2h, every region, one board snapshot a day + T-60 / close per fight start, 2020-06 -> now
  6 mlbprops  MLB pitcher Ks / outs, batter hits / total bases / HR, 2023-2025, open / T-180 / T-60 (close already at T-10)

Board pulls (1, 2, 4, 5) ask for one sport at one instant: every game on the board comes back, so the cost is set by the number of
distinct asked times (rounded to the 5-minute snapshot grid and shared by every game that needs them), not the number of games.
Cost: historical odds = 10 credits x markets x regions per call (a bookmakers list of <= 10 books counts as one region).
Event pulls (3, 6) are one call per game per snapshot; the charge counts only markets that came back, so estimates are a ceiling.

Commands
  schedule                 build/extend data/archive/_schedule.json.gz (the game list; gaps filled from the events list, 1 credit a day)
  estimate [--budget N]    dry run, no API: calls and credits per pull/shard and the trims needed to fit N (default 12.4M)
  shards --pull N          JSON matrix of shards for the workflow
  run --pull N --shard S --floor F   pull one shard; resumable (asked times on disk are skipped); exit 0 done, 3 floor, 124 timeout
  credits                  credits left (free /v4/sports call)
Output: data/archive/<sport>/p<N>_<pull>_<shard>.jsonl.gz, compact rows (as loggers/oddsapi_bulk.py) + 'asked'; event pulls keep the
raw bookmaker payload per game. Done keys: data/archive/_done/p<N>_<shard>.txt. Status: data/archive/_status/p<N>_<shard>.json."""
import os, sys, json, gzip, time, signal, datetime as dt, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
signal.signal(signal.SIGTERM, lambda *a: sys.exit(124))     # close the open gzip member cleanly when `timeout` fires (derivs 11/6 lesson)
API = 'https://api.the-odds-api.com/v4'; KEY = os.environ.get('ODDS_API_KEY')
ARC = os.path.join(ROOT, 'data', 'archive'); SCHED = os.path.join(ARC, '_schedule.json.gz')
UTC = dt.timezone.utc; START = dt.datetime(2020, 6, 1, tzinfo=UTC)
H = dt.timedelta(hours=1); M = dt.timedelta(minutes=1)

LINES = {'nfl': 'americanfootball_nfl', 'nba': 'basketball_nba', 'nhl': 'icehockey_nhl', 'cfb': 'americanfootball_ncaaf', 'cbb': 'basketball_ncaab', 'mlb': 'baseball_mlb'}
SOCCER = {'epl': 'soccer_epl', 'laliga': 'soccer_spain_la_liga', 'seriea': 'soccer_italy_serie_a', 'bundesliga': 'soccer_germany_bundesliga',
          'ligue1': 'soccer_france_ligue_one', 'ucl': 'soccer_uefa_champs_league', 'uel': 'soccer_uefa_europa_league'}
MMA = {'mma': 'mma_mixed_martial_arts'}
KEYS = {**LINES, **SOCCER, **MMA}
EV_BOOKS = 'pinnacle,draftkings,fanduel,williamhill_us,betonlineag,lowvig,betrivers,bovada,circasports,betmgm'   # one region's worth
PROPS = {   # props_archive.yml core + extra (the markets props_live and the archive already use)
    'nba': ('player_points,player_rebounds,player_assists,player_threes,player_points_rebounds_assists,player_double_double',
            'player_turnovers,player_blocks_steals,player_points_alternate,player_rebounds_alternate,player_assists_alternate,player_threes_alternate'),
    'nhl': ('player_points,player_goal_scorer_anytime,player_shots_on_goal,player_assists,player_total_saves',
            'player_goals,player_points_alternate,player_assists_alternate,player_shots_on_goal_alternate,player_total_saves_alternate'),
    'nfl': ('player_pass_yds,player_pass_tds,player_pass_completions,player_pass_attempts,player_pass_interceptions,player_rush_yds,player_rush_attempts,player_receptions,player_reception_yds,player_anytime_td',
            'player_rush_tds,player_reception_tds,player_tackles_assists,player_sacks,player_pass_yds_alternate,player_pass_tds_alternate,player_rush_yds_alternate,player_reception_yds_alternate,player_receptions_alternate')}
MLB_PROPS = 'pitcher_strikeouts,pitcher_outs,batter_hits,batter_total_bases,batter_home_runs'
OPEN = {'nfl': 6 * 24, 'cfb': 6 * 24}       # board open in hours before the start; everything else 24h (soccer 72h)

# pull -> (name, kind, sports, markets, regions or None, bookmakers or None)
# Dec 16 budget call: the brief as written costs ~27M credits against ~12.4M spendable, and even the thinnest hourly grid on pull 1
# leaves pulls 2-6 over budget. So each board pull names its ten books (a list of <= 10 books bills as ONE region) instead of
# whole regions (us+us2 = 2 regions, eu+uk = 2, eu+uk+us = 3): half or a third of the cost, the same grid, the books that matter.
US10 = 'draftkings,fanduel,betmgm,williamhill_us,espnbet,fanatics,betrivers,hardrockbet,betonlineag,bovada'          # us + us2
EU10 = 'pinnacle,betfair_ex_eu,betfair_ex_uk,matchbook,williamhill,unibet_eu,marathonbet,onexbet,betsson,sport888'   # eu + uk
SOC10 = 'pinnacle,betfair_ex_eu,betfair_ex_uk,williamhill,unibet_eu,marathonbet,onexbet,draftkings,fanduel,betmgm'  # eu + uk + us
PULLS = {
    1: ('lines', 'board', LINES, 'h2h,spreads,totals', None, US10),
    2: ('eu', 'board', LINES, 'h2h,spreads,totals', None, EU10),
    3: ('props', 'event', {k: LINES[k] for k in PROPS}, None, None, EV_BOOKS),
    4: ('soccer', 'board', SOCCER, 'h2h,spreads,totals', None, SOC10),
    5: ('mma', 'board', MMA, 'h2h', 'us,us2,uk,eu,au', None),
    6: ('mlbprops', 'event', {'mlb': LINES['mlb']}, MLB_PROPS, None, EV_BOOKS),
}
# Jan 1 2027 (Sean: "fill in any and all gaps" before the plan drops to 5M): pulls 7-14, on branch odds-pulls-0101 only. Same rules: never
# below the 1.5M floor, resumable. Event pulls bill only the markets that come back.
EX10 = 'novig,prophetx,kalshi,polymarket,polymarket_us,betopenly'                                                    # us_ex: what we could really bet
PER = {'nba': 'totals_h1,spreads_h1,h2h_h1,team_totals,totals_q1,spreads_q1', 'nhl': 'totals_p1,spreads_p1,h2h_p1,team_totals',
       'nfl': 'totals_h1,spreads_h1,h2h_h1,team_totals,totals_q1,spreads_q1', 'cfb': 'totals_h1,spreads_h1,h2h_h1,team_totals,totals_q1',
       'cbb': 'totals_h1,spreads_h1,h2h_h1', 'mlb': 'totals_1st_5_innings,spreads_1st_5_innings,h2h_1st_5_innings,totals_1st_1_innings,team_totals'}
NEWP = {'nba': 'player_first_basket,player_first_team_basket,player_points_rebounds,player_points_assists,player_rebounds_assists,player_steals,player_blocks,player_triple_double,player_frees_made,player_field_goals',
        'nfl': 'player_1st_td,player_last_td,player_kicking_points,player_field_goals,player_pats,player_reception_longest,player_rush_longest,player_pass_longest_completion,player_rush_reception_yds,player_pass_rush_yds,player_solo_tackles',
        'nhl': 'player_power_play_points,player_blocked_shots,player_goal_scorer_first'}
LIVEP = {'nba': 'player_threes,player_rebounds', 'nhl': 'player_total_saves'}                                         # the prop markets we bet: more looks
EXP = {'nba': 'player_points,player_rebounds,player_assists,player_threes', 'nhl': 'player_total_saves,player_shots_on_goal,player_assists,player_points',
       'nfl': 'player_pass_yds,player_rush_yds,player_rush_attempts,player_receptions,player_reception_yds,player_anytime_td'}
COLP = {'cfb': 'player_pass_yds,player_pass_tds,player_rush_yds,player_receptions,player_reception_yds,player_anytime_td', 'cbb': 'player_points,player_rebounds,player_assists,player_threes'}
ALT = 'alternate_spreads,alternate_totals'
MLB26 = MLB_PROPS + ',pitcher_hits_allowed,pitcher_walks,pitcher_earned_runs,batter_strikeouts'
_ev = lambda D: {k: LINES[k] for k in D}
PULLS.update({
    7: ('pinsteps', 'board', LINES, 'h2h,spreads,totals', None, EU10),           # Pinnacle + EU between the open and the last hour
    8: ('periods', 'event', _ev(PER), None, None, EV_BOOKS),                     # halves, quarters, periods, first 5, team totals at T-180 / T-60
    9: ('newprops', 'event', _ev(NEWP), None, None, EV_BOOKS),                   # prop markets never pulled + more looks at the ones we bet
    10: ('mlb26props', 'event', {'mlb': LINES['mlb']}, None, None, EV_BOOKS),    # MLB props for 2026
    11: ('alts', 'event', {k: LINES[k] for k in ('nfl', 'nba', 'cfb', 'nhl', 'mlb')}, None, None, EV_BOOKS),
    12: ('exch', 'board', LINES, 'h2h,spreads,totals', None, EX10),              # exchange game lines
    13: ('exchprops', 'event', _ev(EXP), None, None, EX10),                      # exchange props
    14: ('colprops', 'event', _ev(COLP), None, None, EV_BOOKS),                  # college props
})
# Jan 1 2027, 3 PM: pulls 15-20, what no pull had yet, sized for the ~360k credits left above the floor. Their game list is its own file
# (_schedule_extra.json.gz, `extra-schedule`): WNBA, and tennis per tournament (the API has one sport key per tournament).
XSCHED = os.path.join(ARC, '_schedule_extra.json.gz')
TEN10 = 'pinnacle,betfair_ex_eu,draftkings,fanduel,betmgm,betonlineag,betrivers,novig,kalshi,polymarket'
SOCH = 'alternate_totals,team_totals,totals_h1,spreads_h1,h2h_h1'
WPER = 'totals_h1,spreads_h1,team_totals,totals_q1'
WPROPS = 'player_points,player_rebounds,player_assists,player_threes,player_points_rebounds_assists'
PULLS.update({
    15: ('soccerhalves', 'event', SOCCER, None, None, EV_BOOKS),                  # 2026-27 only: first half, team and alternate totals, T-180 / T-60
    16: ('wnbalines', 'board', {'wnba': 'basketball_wnba'}, 'h2h,spreads,totals', None, US10.replace('espnbet', 'pinnacle')),   # 2026: no lines at all so far
    17: ('wnbaevents', 'event', {'wnba': 'basketball_wnba'}, None, None, EV_BOOKS),          # 2026: halves / team totals T-180 + T-60, props T-180
    18: ('tennis', 'board', {'tennis': None}, 'h2h', None, TEN10),                # match price at T-60 / close, 2026 also T-180 (we had 12:00Z and 22:00Z)
    19: ('tennisset1', 'event', {'tennis': None}, None, None, EV_BOOKS),          # first-set winner at T-60 (the API has it from 2025)
    20: ('socceralts', 'event', SOCCER, None, None, EV_BOOKS),                    # older seasons at T-60: alternate + team totals, newest first
})
NEW = range(7, 21)
ORDER = [12, 13, 8, 9, 10, 7, 11, 14, 2, 3, 4, 5, 6, 1, 16, 15, 17, 18, 19, 20]
MARGIN = 5000       # pulls 15+ stop this far above the floor: ten shards run at once and each only sees the balance of its own last call
GKEY = {}           # tennis game id -> tournament key, filled by games()
_d = lambda y, m, d: dt.datetime(y, m, d, tzinfo=UTC)
SINCE = {3: _d(2023, 5, 3), 6: _d(2023, 5, 3), 8: _d(2023, 5, 3), 9: _d(2023, 5, 3), 10: _d(2026, 1, 1), 11: _d(2023, 5, 3), 12: _d(2024, 8, 1), 13: _d(2024, 8, 1), 14: _d(2023, 5, 3),
         15: _d(2026, 7, 1), 16: _d(2026, 1, 1), 17: _d(2026, 1, 1), 18: _d(2021, 1, 1), 19: _d(2025, 1, 1), 20: _d(2023, 5, 3)}
UNTIL = {6: dt.datetime(2026, 1, 1, tzinfo=UTC), 20: _d(2026, 7, 1)}
# pull 1 grid levels (the trim ladder: older seasons step down first)
#   0 full: every hour T-24..T-1, every 10 min T-60..T-10, close T-5
#   1: every 2 hours T-24..T-7, every hour T-6..T-1, 10-min last hour, close
#   2: T-24, T-18, T-12, T-8, T-6, T-4, T-3, T-2, 10-min last hour, close
#   3: T-24, T-12, T-6, T-3, T-2, T-60, T-30, T-15, close
TRIM = os.path.join(ARC, '_trim.json')      # {"<sport>_<season>": level}, written by `estimate`, read by `run`


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')
def pt(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
def g5(t): return t.replace(minute=t.minute - t.minute % 5, second=0, microsecond=0)
def hr(t): return t.replace(minute=0, second=0, microsecond=0)
def arg(n, d=None): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


def season(sport, t):
    if sport in ('mlb', 'mma', 'wnba', 'tennis'): return str(t.year)
    return str(t.year if t.month >= 7 else t.year - 1)       # 2024 = the 2024-25 season


def load_sched():
    S = json.load(gzip.open(SCHED, 'rt')) if os.path.exists(SCHED) else {}
    if os.path.exists(XSCHED): S.update(json.load(gzip.open(XSCHED, 'rt')))      # wnba + tennis_* (never written back to SCHED: cmd_schedule reads its own file)
    return S        # {sport: {game_id: [start, home, away]}}


def games(S, sport, now, since=START, until=None):
    out = []
    if sport == 'tennis':
        for k in S:
            if k.startswith('tennis_'):
                last = {}       # the API re-lists a match under a new id once the real start is set; the placeholder (often midnight) goes
                for g in games(S, k, now, since, until): last[(g[1].year, frozenset(g[2:]))] = g
                for g in last.values(): GKEY[g[0]] = k; out.append(g)
        return sorted(out, key=lambda g: g[1])
    for gid, (s, h, a) in S.get(sport, {}).items():
        t = pt(s)
        if since <= t < now and (until is None or t < until): out.append((gid, t, h, a))
    return sorted(out, key=lambda g: g[1])


def offsets_lines(level):
    m = [60, 50, 40, 30, 20, 10, 5]
    if level == 0: return [h * 60 for h in range(24, 1, -1)] + m, True
    if level == 1: return [h * 60 for h in range(24, 6, -2)] + [h * 60 for h in range(6, 1, -1)] + m, True
    if level == 2: return [h * 60 for h in (24, 18, 12, 8, 6, 4, 3, 2)] + m, False
    return [h * 60 for h in (24, 12, 6, 3, 2)] + [60, 30, 15, 5], False


def g10(t): return t.replace(minute=t.minute - t.minute % 10, second=0, microsecond=0)


def board_times(pull, sport, G, level=0):
    """asked times (UTC) for a board pull over games G. Times sit on a shared wall-clock grid (whole hours, then :00/:10/.../:50) so
    one board call serves every game that needs that moment: 'T-60' is the 10-minute mark 60-69 min out, 'close' the last 10-minute
    mark before the start (0-9 min out), T-15 the mark 15-24 min out."""
    T = set()
    if pull == 1:
        offs, hourly = offsets_lines(level)
        for _, t, _, _ in G:
            for o in offs:
                if o >= 120: T.add(hr(t - o * M))
            if level <= 2:
                for o in (60, 50, 40, 30, 20, 10): T.add(g10(t - o * M))
            else:
                for o in (60, 30, 15): T.add(g10(t - o * M))
            T.add(g10(t - M))
    elif pull in (2, 4):
        op = 72 if pull == 4 else OPEN.get(sport, 24)
        for _, t, _, _ in G:
            T.add(hr(t - op * H)); T.add(g10(t - 60 * M)); T.add(g10(t - M))
            if level == 0: T.add(g10(t - 15 * M))          # trim level 1 drops T-15 (older seasons first)
    elif pull in (7, 12):
        for _, t, _, _ in G:
            for h in ((24,) if pull == 7 and sport in OPEN else ()) + (12, 6, 3, 2): T.add(hr(t - h * H))
            for m in (30, 15) if pull == 7 else (60, 30, 15, 1): T.add(g10(t - m * M))
        if pull == 7: T -= board_times(2, sport, G, 1)          # pull 2 has those already
    elif pull == 16:
        for _, t, _, _ in G:
            for h in (24, 6, 3): T.add(hr(t - h * H))
            for m in (60, 30, 1): T.add(g10(t - m * M))
    elif pull == 18:
        for _, t, _, _ in G:
            for m in (180, 60, 1) if t.year >= 2026 else (60, 1): T.add(g10(t - m * M))      # T-180 for 2026 only: the older years have to fit
    elif pull == 5:
        T |= {dt.datetime.combine(d, dt.time(16, 0), UTC) for d in daterange(START.date(), dt.datetime.now(UTC).date() - dt.timedelta(days=1))}
        for _, t, _, _ in G:
            T.add(g10(t - 60 * M)); T.add(g10(t - M))
    return T


def board_asks(pull, sp, G, level=0):
    """[(done key, asked time, API sport key)]. Tennis asks one board per tournament; every other sport has one key for all its games."""
    if sp != 'tennis': return [(iso(w), w, PULLS[pull][2][sp]) for w in sorted(board_times(pull, sp, G, level))]
    by = {}
    for g in G: by.setdefault(GKEY[g[0]], []).append(g)
    return sorted(((f'{k}|{iso(w)}', w, k) for k, v in by.items() for w in board_times(pull, sp, v, level)), key=lambda x: (x[1], x[2]))


def event_snaps(pull, sport, level=0):
    """[(label, minutes before start, markets)] per game for event pulls. Trim level 1 drops the T-24h 'open' (props mostly post
    the morning of the game, so the T-180 snapshot is the practical open)."""
    if pull == 8:
        return [('t360', 360, PER[sport]), ('t60', 60, PER[sport])] if sport == 'cbb' else [('t180', 180, PER[sport]), ('t60', 60, PER[sport])]
    if pull == 9: return [('t60', 60, NEWP[sport]), ('close', 5, NEWP[sport])] + [(f't{o}', o, LIVEP[sport]) for o in (360, 120, 30) if sport in LIVEP]
    if pull == 10: return [('t180', 180, MLB26), ('t60', 60, MLB26), ('close', 5, MLB26)]
    if pull == 11: return [('t60', 60, ALT)]
    if pull == 13: return [('t180', 180, EXP[sport]), ('t60', 60, EXP[sport]), ('t15', 15, EXP[sport])]
    if pull == 14: return [('t60', 60, COLP[sport])]
    if pull == 15: return [('t60', 60, SOCH), ('t180', 180, SOCH)]
    if pull == 17: return [('t180', 180, WPER + ',' + WPROPS), ('t60', 60, WPER)]
    if pull == 19: return [('t60', 60, 'h2h_s1')]
    if pull == 20: return [('t60', 60, 'alternate_totals,team_totals')]
    if pull == 3:
        core, extra = PROPS[sport]; both = core + ',' + extra
        S = [('open', 24 * 60, both), ('t180', 180, both), ('t60', 60, both), ('close', 5, extra)]
    else:
        S = [('open', 24 * 60, MLB_PROPS), ('t180', 180, MLB_PROPS), ('t60', 60, MLB_PROPS)]
    return S if level == 0 else S[1:]


def daterange(a, b):
    while a <= b: yield a; a += dt.timedelta(days=1)


def ncost(markets, regions, books):
    return 10 * len(markets.split(',')) * (len(regions.split(',')) if regions else 1)


def window(pull, sport):
    """keep games starting in (asked, asked + window] from a board snapshot (the board also lists games days out)."""
    if pull in (1, 7, 12, 16, 18): return 25 * H
    if pull == 2: return (OPEN.get(sport, 24) + 1) * H
    if pull == 4: return 73 * H
    return 30 * 24 * H


def shards(pull, S, now):
    name, kind, sports, *_ = PULLS[pull]; out = []
    for sp in sports:
        G = games(S, sp, now, SINCE.get(pull, START), UNTIL.get(pull))
        for se in sorted({season(sp, g[1]) for g in G}): out.append(f'{sp}_{se}')
        if pull == 5 and not G: out.append(f'{sp}_all')
    if pull in NEW: out.sort(key=lambda s: s.rsplit('_', 1)[1], reverse=True)      # newest seasons first
    return out


def shard_games(pull, sh, S, now):
    sp, se = sh.rsplit('_', 1)
    G = games(S, sp, now, SINCE.get(pull, START), UNTIL.get(pull))
    return sp, (G if se == 'all' else [g for g in G if season(sp, g[1]) == se])


def trim_levels():
    return json.load(open(TRIM)) if os.path.exists(TRIM) else {}


def plan_shard(pull, sh, S, now, levels=None):
    """(calls, credits ceiling) for a shard."""
    name, kind, sports, mk, rg, bk = PULLS[pull]; sp, G = shard_games(pull, sh, S, now)
    lv = (levels or {}).get(f'p{pull}:{sh}', 0)
    if kind == 'board':
        T = [w for _, w, _ in board_asks(pull, sp, G, lv) if w < now]
        if pull == 5: T = [w for w in T if season(sp, w) == sh.rsplit('_', 1)[1]]
        return len(T), len(T) * ncost(mk, rg, bk)
    calls = cr = 0
    for _ in G:
        for lab, o, m in event_snaps(pull, sp, lv): calls += 1; cr += ncost(m, None, bk)
    return calls, cr


# ---------------------------------------------------------------- API

def get(url):
    """(json, cost, remaining, status) status ok | none (404/422) | fail."""
    for i in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sharp-tracker'}), timeout=90) as r:
                return json.load(r), int(r.headers.get('x-requests-last') or 0), int(r.headers.get('x-requests-remaining') or -1), 'ok'
        except urllib.error.HTTPError as e:
            if e.code in (404, 422):
                body = e.read().decode('utf-8', 'replace')[:300]
                if 'INVALID_MARKET' in body or 'INVALID_BOOKMAKERS' in body: raise SystemExit(f'[pulls] the request itself is wrong: {body}')
                return None, 0, None, 'none'
            if e.code == 401: raise SystemExit('[pulls] 401: key rejected or out of credits')
            time.sleep(min(60, 2 ** i) if e.code == 429 else 3 * (i + 1))
        except Exception:
            time.sleep(3 * (i + 1))
    return None, 0, None, 'fail'


def credits():
    d, _, left, st = get(f'{API}/sports/?apiKey={KEY}')     # free call; the header carries the balance
    return left


# ---------------------------------------------------------------- schedule

def cmd_schedule():
    """Seed from the existing archives (compact board files + derivs/_games.json.gz), then fill each sport's gaps up to now from the
    historical events list (1 credit a call, one call a day at 12:00Z)."""
    S = json.load(gzip.open(SCHED, 'rt')) if os.path.exists(SCHED) else {}; now = dt.datetime.now(UTC)
    inv = {v: k for k, v in KEYS.items()}
    for src in [a for a in sys.argv[2:] if a.endswith('.gz')]:          # seed files given on the command line (local build)
        if src.endswith('_games.json.gz'):
            for g in json.load(gzip.open(src, 'rt')):
                sp = inv.get(g['key'])
                if sp: S.setdefault(sp, {}).setdefault(g['game_id'], [g['start'], g['home'], g['away']])
        else:
            for l in gzip.open(src, 'rt'):
                try: r = json.loads(l)
                except Exception: continue
                if not isinstance(r, dict): continue
                sp = inv.get(r.get('key'))
                if sp: S.setdefault(sp, {})[r['id']] = [r['start'], r['home'], r['away']]
    if KEY and '--fill' in sys.argv:
        from concurrent.futures import ThreadPoolExecutor
        floor = int(arg('--floor', '1500000')); left = credits(); print(f'[schedule] {left:,} credits left before the fill', flush=True)
        if left is not None and 0 <= left < floor: raise SystemExit(3)
        jobs = []
        for sp, key in KEYS.items():
            G = S.setdefault(sp, {}); have = sorted(v[0] for v in G.values() if v[0] < iso(now))
            first = pt(have[0]) if have else now; last = pt(have[-1]) if have else START
            spans = ([(START.date(), first.date())] if (first - START).days > 20 else []) + [((last - dt.timedelta(days=2)).date(), now.date())]
            if '--all' in sys.argv: spans = [(START.date(), now.date())]           # Jan 1: every day again, finds games missing in the middle
            jobs += [(sp, key, d) for a_, b_ in spans for d in daterange(a_, b_)]
        print(f'[schedule] filling with {len(jobs)} events calls (1 credit each)', flush=True)
        def one(j):
            sp, key, d = j
            return sp, get(f'{API}/historical/sports/{key}/events?apiKey={KEY}&date={d}T12:00:00Z')
        spent = 0; added = {}
        with ThreadPoolExecutor(12) as ex:
            for i, (sp, (js, c, l2, st)) in enumerate(ex.map(one, jobs)):
                spent += c
                for e in ((js or {}).get('data') or []):
                    if e['commence_time'] < iso(now):
                        if e['id'] not in S[sp]: added[sp] = added.get(sp, 0) + 1
                        S[sp][e['id']] = [e['commence_time'], e['home_team'], e['away_team']]
                if i % 500 == 0: print(f'[schedule] {i}/{len(jobs)} calls, {spent} credits, {l2} left', flush=True)
        print(f'[schedule] fill done: {spent} credits, added {added}', flush=True)
    os.makedirs(ARC, exist_ok=True)
    tmp = SCHED + '.tmp'; json.dump(S, gzip.open(tmp, 'wt')); os.replace(tmp, SCHED)
    for sp in KEYS: print(f'[schedule] {sp}: {len(S.get(sp, {}))} games, last {max((v[0] for v in S.get(sp, {}).values()), default="-")}')


def cmd_extra_schedule():
    """WNBA + tennis game list: seed files (.gz args), then the events list at 12:00Z (1 credit a call). Known tournaments: every day of their
    2026 window +- 10 days, 2021-2026. Tournaments the API lists that we have no window for: one look every 4 days since 2025."""
    from concurrent.futures import ThreadPoolExecutor
    from oddsapi_tennis import TENNIS
    now = dt.datetime.now(UTC); X = json.load(gzip.open(XSCHED, 'rt')) if os.path.exists(XSCHED) else {}
    want = lambda k: 'wnba' if k == 'basketball_wnba' else k if (k or '').startswith('tennis_') else None
    for src in [a for a in sys.argv[2:] if a.endswith('.gz')]:
        try:
            if src.endswith('_games.json.gz'): R = [(g['key'], g['game_id'], g['start'], g['home'], g['away']) for g in json.load(gzip.open(src, 'rt'))]
            else: R = [(r.get('key'), r['id'], r['start'], r['home'], r['away']) for r in map(json.loads, gzip.open(src, 'rt'))]
        except Exception as e: raise SystemExit(f'[extra] seed {src} unreadable: {e}')
        for k, i, s, h, a in R:
            if want(k): X.setdefault(want(k), {})[i] = [s, h, a]
    print('[extra] seeded', {('wnba' if k == 'wnba' else 'tennis'): sum(len(v) for q, v in X.items() if (q == 'wnba') == (k == 'wnba')) for k in X}, flush=True)
    floor = int(arg('--floor', '1500000')) + MARGIN; left = credits(); print(f'[extra] {left:,} credits left', flush=True)
    if left is None or left < floor + 15000: raise SystemExit(3)
    js, _, _, st = get(f'{API}/sports/?apiKey={KEY}&all=true')                   # free
    listed = sorted(s['key'] for s in (js or []) if s['key'].startswith('tennis_') and not s.get('has_outrights'))
    jobs = []; D1 = dt.timedelta(days=1)
    for y in range(2021, 2027):
        jobs += [('basketball_wnba', d) for d in daterange(dt.date(y, 5, 1), dt.date(y, 11, 5))]
        for k, (a, b) in TENNIS.items():
            a, b = (dt.date.fromisoformat(z).replace(year=y) for z in (a, b)); jobs += [(k, d) for d in daterange(a - 10 * D1, b + 10 * D1)]
    new = [k for k in listed if k not in TENNIS]; print(f'[extra] {len(listed)} tennis keys listed, no window for: {new}', flush=True)
    for k in new: jobs += [(k, d) for d in list(daterange(dt.date(2025, 1, 1), now.date()))[::4]]
    jobs = [j for j in jobs if j[1] <= now.date()]; print(f'[extra] {len(jobs)} events calls (1 credit each at most)', flush=True)
    def one(j): return j[0], get(f'{API}/historical/sports/{j[0]}/events?apiKey={KEY}&date={j[1]}T12:00:00Z')
    spent = fails = 0
    with ThreadPoolExecutor(12) as ex:
        for k, (js, c, _, st) in ex.map(one, jobs):
            spent += c; fails += st == 'fail'
            for e in ((js or {}).get('data') or []):
                if e['commence_time'] < iso(now): X.setdefault(want(k), {})[e['id']] = [e['commence_time'], e['home_team'], e['away_team']]
    tmp = XSCHED + '.tmp'; json.dump(X, gzip.open(tmp, 'wt')); os.replace(tmp, XSCHED)
    print(f'[extra] done: {spent} credits, {fails} failed calls', flush=True)
    for y in range(2021, 2027): print(f'[extra] {y}: wnba', sum(v[0][:4] == str(y) for v in X.get('wnba', {}).values()), 'tennis', sum(v[0][:4] == str(y) for k in X if k != 'wnba' for v in X[k].values()))


# ---------------------------------------------------------------- estimate

def cmd_estimate():
    S = load_sched(); now = dt.datetime.now(UTC); budget = int(arg('--budget', '12400000'))
    rows = {p: {sh: plan_shard(p, sh, S, now) for sh in shards(p, S, now)} for p in PULLS}
    fill = float(arg('--event-fill', '0.7'))      # event pulls bill only markets that came back; alternates/early snapshots are often empty
    rest = sum(c * (fill if PULLS[p][1] == 'event' else 1) for p in PULLS if p != 1 for _, c in rows[p].values())
    # trim ladder, oldest seasons first, until the expected total fits: pull 1 grid levels 1-3, then pull 2 drops T-15, then pull 3/6 drop
    # the T-24h open. Nothing is skipped outright.
    levels = {}
    def exp(p, sh): c = plan_shard(p, sh, S, now, levels)[1]; return c * (fill if PULLS[p][1] == 'event' else 1)
    cost = {(p, sh): exp(p, sh) for p in PULLS for sh in rows[p]}
    ladder = [(1, lv) for lv in (1, 2, 3)] + [(2, 1), (3, 1), (6, 1)]
    for p, lv in ladder:
        if sum(cost.values()) <= budget: break
        for se in sorted({sh.rsplit('_', 1)[1] for sh in rows[p]}):
            if sum(cost.values()) <= budget: break
            for sh in rows[p]:
                if sh.endswith('_' + se): levels[f'p{p}:{sh}'] = lv; cost[(p, sh)] = exp(p, sh)
    rows = {p: {sh: plan_shard(p, sh, S, now, levels) for sh in rows[p]} for p in PULLS}
    tot = 0; out = []
    for p in PULLS:
        c = sum(v[1] for v in rows[p].values()); n = sum(v[0] for v in rows[p].values()); ex = int(c * (fill if PULLS[p][1] == 'event' else 1)); tot += ex
        out.append(dict(pull=p, name=PULLS[p][0], calls=n, credits_ceiling=c, credits_expected=ex, shards={sh: dict(calls=v[0], credits=v[1], level=levels.get(f'p{p}:{sh}', 0)) for sh, v in rows[p].items()}))
        print(f'pull {p} {PULLS[p][0]:9s} {n:>8,} calls {c:>12,} credits ceiling {ex:>12,} expected')
    print(f'total expected {tot:,} credits (budget {budget:,}); pull-1 trims: {levels or "none"}')
    if '--write' in sys.argv:
        os.makedirs(ARC, exist_ok=True); json.dump(levels, open(TRIM, 'w'), indent=1)
        json.dump(dict(made=iso(now), budget=budget, total=tot, pulls=out), open(os.path.join(ARC, '_estimate.json'), 'w'), indent=1)


# ---------------------------------------------------------------- run

def cmd_run():
    from oddsapi_bulk import compact
    from sharp.log_rotate import rotate_gz
    if not KEY: raise SystemExit('ODDS_API_KEY not set')
    pull = int(arg('--pull')); sh = arg('--shard'); floor = int(arg('--floor'))
    # Dec 16 (Sean OK'd spending the room to finish pull 6): pull 6 alone may go down to 1,300,000 (needed ~160k + 10% buffer); every
    # other pull keeps the brief's 1,500,000 hard rule.
    if floor < (1300000 if pull == 6 else 1500000): raise SystemExit('[pulls] --floor too low: 1,500,000 minimum (pull 6 only: 1,300,000)')
    name, kind, sports, mk, rg, bk = PULLS[pull]; S = load_sched(); now = dt.datetime.now(UTC)
    if pull >= 15: floor += MARGIN
    sp, G = shard_games(pull, sh, S, now); key = sports[sp]; akey = {}
    lv = 0 if '--upgrade' in sys.argv else trim_levels().get(f'p{pull}:{sh}', 0)
    for d in ('_done', '_status', sp): os.makedirs(os.path.join(ARC, d), exist_ok=True)
    donef = os.path.join(ARC, '_done', f'p{pull}_{sh}.txt'); statf = os.path.join(ARC, '_status', f'p{pull}_{sh}.json')
    outp = os.path.join(ARC, sp, f'p{pull}_{name}_{sh}.jsonl.gz')
    done = set(open(donef).read().split()) if os.path.exists(donef) else set()
    st = json.load(open(statf)) if os.path.exists(statf) else dict(pull=pull, shard=sh, spent=0, calls=0, rows=0)
    if kind == 'board':
        A = [x for x in board_asks(pull, sp, G, lv) if x[1] < now]
        if pull == 5 and not sh.endswith('_all'): A = [x for x in A if season(sp, x[1]) == sh.rsplit('_', 1)[1]]
        akey = {x[0]: x[2] for x in A}; todo = [(k, w, None, mk) for k, w, _ in A if k not in done]
    else:
        todo = []
        for gid, t, h, a in G:
            for lab, o, m in event_snaps(pull, sp, lv):
                k = f'{gid}|{lab}'
                if k not in done: todo.append((k, t - o * M, (gid, t, h, a, lab), m))
    if pull >= 15: todo.reverse()          # newest first: what the floor cuts is the oldest
    total = len(todo) + len(done)
    print(f'[pulls] p{pull} {name} {sh}: {total} asks, {len(done)} done, {len(todo)} to pull', flush=True)
    left = credits(); st['left_at_start'] = left
    cost1 = ncost(mk or 'x', rg, bk) if kind == 'board' else 10 * max(len(x[3].split(',')) for x in todo) if todo else 0
    state = 'done'; n = 0; t0 = time.time()

    def save():
        st.update(left=left, done=len(done), total=total, state=state, updated=iso(dt.datetime.now(UTC)))
        tmp = statf + '.tmp'; json.dump(st, open(tmp, 'w'), indent=1); os.replace(tmp, statf)

    rotate_gz(outp)
    try:
        with gzip.open(outp, 'at') as out, open(donef, 'a') as df:
            for k, w, ev, m in todo:
                if left is not None and left >= 0 and left - cost1 < floor:
                    state = 'floor'; print(f'[pulls] stopping at the {floor:,} floor ({left:,} left)', flush=True); break
                if kind == 'board':
                    key = akey[k]; q = f'regions={rg}' if rg else f'bookmakers={bk}'
                    d, c, l2, s = get(f'{API}/historical/sports/{key}/odds/?apiKey={KEY}&{q}&markets={m}&oddsFormat=decimal&date={iso(w)}')
                    if s == 'fail': continue
                    win = window(pull, sp); nr = 0
                    for r in (compact(sp, key, d) if d else []):
                        st0 = pt(r['start'])
                        if pull == 5 or w < st0 <= w + win:
                            r['asked'] = iso(w); out.write(json.dumps(r, separators=(',', ':')) + '\n'); nr += 1
                else:
                    gid, t, h, a, lab = ev
                    if sp == 'tennis': key = GKEY[gid]
                    d, c, l2, s = get(f'{API}/historical/sports/{key}/events/{gid}/odds?apiKey={KEY}&bookmakers={bk}&markets={m}&oddsFormat=decimal&date={iso(w)}')
                    if s == 'fail': continue
                    e = (d or {}).get('data') or {}
                    out.write(json.dumps(dict(game_id=gid, sport=sp, start=iso(t), home=h, away=a, snap=lab, asked=iso(w), ts=(d or {}).get('timestamp'),
                                              markets=m, status=s, bookmakers=e.get('bookmakers') or []), separators=(',', ':')) + '\n'); nr = 1
                df.write(k + '\n'); done.add(k)
                st['spent'] += c; st['calls'] += 1; st['rows'] += nr; n += 1
                left = l2 if l2 is not None and l2 >= 0 else left
                if n % 100 == 0:
                    out.flush(); df.flush(); save()
                    print(f'[pulls] p{pull} {sh}: {n}/{len(todo)} this pass, {st["spent"]:,} credits on this shard, {left} left, {time.time() - t0:.0f}s', flush=True)
                time.sleep(0.25)
            else:
                state = 'done'
            if state == 'done' and len(done) < total: state = 'partial'     # some asks failed; the next pass retries them
    except SystemExit:
        state = 'partial'; save(); raise
    save()
    print(f'[pulls] p{pull} {sh}: {state}; {n} calls this pass, {st["spent"]:,} credits on this shard, {left} left', flush=True)
    sys.exit(3 if state == 'floor' else 0 if state == 'done' else 2)


def cmd_next():
    """after a pass: 'next' (all shards done -> next pull), 'again' (unfinished, progress made), 'floor', 'stall'."""
    pull = int(arg('--pull')); S = load_sched(); now = dt.datetime.now(UTC)
    states = []
    for sh in shards(pull, S, now):
        f = os.path.join(ARC, '_status', f'p{pull}_{sh}.json')
        states.append(json.load(open(f)) if os.path.exists(f) else dict(shard=sh, state='missing', done=0))
    if any(s.get('state') == 'floor' for s in states): print('floor'); return
    if all(s.get('state') == 'done' for s in states): print('next'); return
    before = int(arg('--done-before', '-1')); after = sum(s.get('done', 0) for s in states)
    print('stall' if before >= 0 and after <= before else 'again')


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'schedule': cmd_schedule()
    elif c == 'extra-schedule': cmd_extra_schedule()
    elif c == 'estimate': cmd_estimate()
    elif c == 'shards':
        S = load_sched(); print(json.dumps(shards(int(arg('--pull')), S, dt.datetime.now(UTC))))
    elif c == 'run': cmd_run()
    elif c == 'next': cmd_next()
    elif c == 'done-count':
        p = int(arg('--pull')); print(sum(json.load(open(os.path.join(ARC, '_status', f))).get('done', 0) for f in os.listdir(os.path.join(ARC, '_status')) if f.startswith(f'p{p}_')) if os.path.isdir(os.path.join(ARC, '_status')) else 0)
    elif c == 'after':
        p = int(arg('--pull')); i = ORDER.index(p); print(ORDER[i + 1] if i + 1 < len(ORDER) else 'stop')
    elif c == 'plan':           # dry run, no API: credits per pull at its stored trim
        S = load_sched(); now = dt.datetime.now(UTC); L = trim_levels(); tot = 0
        for p in ORDER:
            r = [plan_shard(p, sh, S, now, L) for sh in shards(p, S, now)]; c = sum(x[1] for x in r); tot += c if p in NEW else 0
            print(f'pull {p:>2} {PULLS[p][0]:10s} {len(r):>3} shards {sum(x[0] for x in r):>8,} calls {c:>11,} credits ceiling')
        up = sum(plan_shard(1, sh, S, now, {f'p1:{sh}': int(arg('--level', '0'))})[1] for sh in shards(1, S, now)); print(f'new pulls ceiling {tot:,}; pull 1 full grid {up:,} in all')
    elif c == 'credits': print(credits())
