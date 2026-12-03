#!/usr/bin/env python3
"""Backup final scores when ESPN has none (12/3, Sean approved from Kirk's ESPN risk audit).

ESPN keys every game and supplies every final; if it blocks GitHub's IPs, bets stop grading. sharp/results.py calls fill() after its
ESPN pass: any game that started BACKUP_AFTER_H hours ago and still has no final gets one from a backup source, mapped to our ESPN-keyed
game by team names + start time.

  NHL     the official NHL API (api-web.nhle.com/v1/score/<date>): final score and first-period goals; no key, no credits.
  others  the Odds API scores endpoint (/v4/sports/<key>/scores?daysFrom=3; 2 credits a call), only for a sport that has a missing
          final, so a normal day spends nothing. NFL, NBA, WNBA, CFB, CBB and the soccer leagues.
  MLB     already graded from MLB StatsAPI (sharp/results.py), not ESPN.

A backup final carries full-game scores only (plus the first period for the NHL), with source='oddsapi' or 'nhl_api'. The bet tracker
grades moneyline, spread and total from it; halves, quarters, team totals, player props and tennis stay pending with a reason
(pending_why) instead of being guessed. When ESPN later has the final, sharp/results.py replaces the backup row with ESPN's.
Never prints a URL that holds the key.
Usage: python3 -m sharp.results_backup verify [--days 7] [--sports nhl,nba]   (compares backup finals with ESPN's on games both have)"""
import collections, datetime as dt, json, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
SD = os.path.join(ROOT, 'data', 'state')
BACKUP_AFTER_H = 6          # an NBA or NFL final is on ESPN within minutes; 6 hours means it is not coming
MATCH_WINDOW_S = 3 * 3600
ODDS_KEYS = {'nfl': ['americanfootball_nfl'], 'nba': ['basketball_nba'], 'wnba': ['basketball_wnba'], 'cfb': ['americanfootball_ncaaf'],
             'cbb': ['basketball_ncaab'],
             'soccer': ['soccer_epl', 'soccer_uefa_champs_league', 'soccer_uefa_europa_league', 'soccer_usa_mls', 'soccer_germany_bundesliga',
                        'soccer_spain_la_liga', 'soccer_italy_serie_a', 'soccer_france_ligue_one', 'soccer_mexico_ligamx']}
FULL_ONLY = 'final from a backup feed (ESPN had none): full-game score only, so this market waits for ESPN or an official source'


def nm(x):
    import unicodedata
    x = unicodedata.normalize('NFKD', x or '').encode('ascii', 'ignore').decode()      # Montréal -> Montreal
    return re.sub(r'[^a-z0-9]', '', x.lower())


def ts(s): return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00')) if s else None


def get(u, tries=3):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker'}), timeout=30))
        except urllib.error.HTTPError as e:
            print(f'[results_backup] HTTP {e.code} from {u.split("?")[0]}')          # never the query string (it may hold the key)
            if e.code in (401, 403, 422, 429): return None
        except Exception: pass
        time.sleep(1.5 * (i + 1))
    return None


def schedule(sport):
    try: return json.load(open(os.path.join(ROOT, 'data', sport, 'schedule.json')))
    except Exception: return {}


def team_names(t):
    t = t or {}
    return {nm(t.get(k)) for k in ('displayName', 'shortDisplayName', 'name', 'abbr') if t.get(k)} - {''}


def match(S, home, away, start, window=MATCH_WINDOW_S):
    """ESPN event id for a backup game, or (None, None). Returns (espn_id, swapped): swapped when the feeds list home and away the other
    way round (neutral sites), so scores are swapped back.
    Tier 1: each name equals ESPN's full display name, short name, nickname or code. Tier 2 (the feeds spell places differently: "Los
    Angeles Clippers" / "LA Clippers", "Illinois St Redbirds" / "Illinois State Redbirds"): each backup name ends with that team's ESPN
    nickname, and exactly one game in the time window fits, so two games of "Tigers" never get confused."""
    h, a, st = nm(home), nm(away), ts(start)
    exact, loose = [], []
    for k, e in S.items():
        try:
            d = abs((ts(e['start'].replace('Z', ':00Z') if len(e['start']) == 17 else e['start']) - st).total_seconds())
        except Exception: continue
        if d > window: continue
        H, A = team_names(e.get('home_team')), team_names(e.get('away_team'))
        if h in H and a in A: exact.append((d, k, False))
        elif h in A and a in H: exact.append((d, k, True))
        else:
            ht, at = e.get('home_team') or {}, e.get('away_team') or {}
            hn, an = nm(ht.get('name')), nm(at.get('name'))
            if not hn or not an: continue
            def fits(full, nick, t):           # ends with the nickname, and the place starts with the same letter (NC Central Eagles != Georgia Southern Eagles)
                place, loc = full[:-len(nick)], nm(t.get('location')) or nm(t.get('displayName'))
                return full.endswith(nick) and bool(place) and bool(loc) and place[0] == loc[0]
            if fits(h, hn, ht) and fits(a, an, at): loose.append((d, k, False))
            elif fits(h, an, at) and fits(a, hn, ht): loose.append((d, k, True))
    if exact: d, k, sw = min(exact); return k, sw
    if len(loose) == 1: return loose[0][1], loose[0][2]
    return None, None


# ---- the NHL's own feed
def nhl_day(day):
    d = get(f'https://api-web.nhle.com/v1/score/{day:%Y-%m-%d}') or {}
    out = []
    for g in d.get('games') or []:
        if g.get('gameState') not in ('OFF', 'FINAL'): continue
        H, A = g['homeTeam'], g['awayTeam']
        p1 = collections.Counter(x.get('teamAbbrev', {}).get('default') if isinstance(x.get('teamAbbrev'), dict) else x.get('teamAbbrev')
                                 for x in g.get('goals') or [] if (x.get('periodDescriptor') or {}).get('number', x.get('period')) == 1)
        so = (g.get('periodDescriptor') or {}).get('periodType') == 'SO'
        out.append(dict(home=(H.get('name') or {}).get('default'), away=(A.get('name') or {}).get('default'), start=g['startTimeUTC'],
                        home_score=H.get('score'), away_score=A.get('score'), p1_home=p1.get(H.get('abbrev'), 0), p1_away=p1.get(A.get('abbrev'), 0),
                        shootout=so, src_id=str(g['id'])))
    return out


# ---- the Odds API scores feed
def oddsapi_scores(sport_key, key, days=3):
    d = get(f'https://api.the-odds-api.com/v4/sports/{sport_key}/scores/?daysFrom={days}&dateFormat=iso&apiKey={key}') or []
    out = []
    for e in d if isinstance(d, list) else []:
        if not e.get('completed') or not e.get('scores'): continue
        sc = {s.get('name'): s.get('score') for s in e['scores']}
        try: hs, as_ = int(float(sc[e['home_team']])), int(float(sc[e['away_team']]))
        except Exception: continue
        out.append(dict(home=e['home_team'], away=e['away_team'], start=e['commence_time'], home_score=hs, away_score=as_, src_id=e['id']))
    return out


def mapped(S, G):
    """backup games -> {espn_id: (game, swapped)}; an ESPN game two backup games both claim is left out (ambiguous, never guessed)."""
    M = collections.defaultdict(list)
    for g in G:
        eid, sw = match(S, g['home'], g['away'], g['start'])
        if eid: M[eid].append((g, sw))
    return {e: v[0] for e, v in M.items() if len(v) == 1}


def as_result(espn_id, g, swapped, source):
    hs, as_ = (g['away_score'], g['home_score']) if swapped else (g['home_score'], g['away_score'])
    r = dict(event_id=espn_id, status='final', source=source, actual_start=g['start'], home_score=hs, away_score=as_, f5_home=None, f5_away=None,
             rfi=None, players={}, backup_note=FULL_ONLY, backup_id=g['src_id'])
    if 'p1_home' in g:
        r['p1_home'], r['p1_away'] = (g['p1_away'], g['p1_home']) if swapped else (g['p1_home'], g['p1_away'])
    return r


def backup_games(sport, days, key=None):
    if sport == 'nhl':
        today = dt.datetime.now(dt.timezone.utc).date()
        return [g for i in range(days + 1) for g in nhl_day(today - dt.timedelta(days=i))], 'nhl_api'
    if sport in ODDS_KEYS and key:
        return [g for k in ODDS_KEYS[sport] for g in oddsapi_scores(k, key, min(days, 3))], 'oddsapi'
    return [], None


def fill(have, events, now=None, key=None, after_h=BACKUP_AFTER_H):
    """have: event_id -> result row (sharp/results.py); events: [(event_id, start, sport)]. Returns the new backup rows."""
    now = now or dt.datetime.now(dt.timezone.utc)
    key = key if key is not None else os.environ.get('ODDS_API_KEY')
    due = collections.defaultdict(list)
    for pk, start, sport in events:
        r = have.get(pk)
        if r and r.get('status') in ('final', 'postponed'): continue
        st = ts(start)
        if not st or st > now - dt.timedelta(hours=after_h) or st < now - dt.timedelta(days=3): continue
        due[sport].append(pk)
    new = []
    for sport, pks in due.items():
        G, source = backup_games(sport, 3, key)
        if not G: continue
        S = schedule(sport); want = set(pks)
        for eid, (g, sw) in mapped(S, G).items():
            if eid in want:
                new.append(as_result(eid, g, sw, source)); want.discard(eid)
        print(f'[results_backup] {sport}: {len(pks)} finals missing after {after_h}h; {len(pks) - len(want)} filled from {source}')
    return new


def grade(b, r):
    """Moneyline / spread / total only, exactly as sharp/bet_log.py grades from results.jsonl. None = cannot grade from this row."""
    m = b.get('market') or ''
    if re.match(r'^(1h|1q|1p)_', m) or m.startswith(('tt_', 'prop_')) or not b.get('side'): return None
    h_, a_ = r['home_score'], r['away_score']; L = float(b.get('line') or 0)
    if m == 'total': mg = (L - (h_ + a_)) if b['side'] == 'under' else ((h_ + a_) - L)
    elif m == 'spread': mg = ((h_ - a_) if b['side'] == 'home' else (a_ - h_)) + L
    elif m == 'ml': mg = (h_ - a_) if b['side'] == 'home' else (a_ - h_)
    else: return None
    return 1 if mg > 0 else 0 if mg < 0 else 0.5


def verify(days=7, sports=('nhl',), key=None):
    """Backup finals vs ESPN finals on games both have, and the bet tracker's graded full-game bets re-graded from the backup."""
    R = {}
    for l in open(os.path.join(SD, 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') == 'final' and r.get('home_score') is not None and not r.get('source'): R[r['event_id']] = r
    BL = json.load(open(os.path.join(SD, 'bet_log.json')))['rows']
    rep = {}
    for sp in sports:
        G, source = backup_games(sp, days, key)
        S = schedule(sp)
        mapped = {eid: as_result(eid, g, sw, source) for eid, (g, sw) in globals()['mapped'](S, G).items()}
        both = [e for e in mapped if e in R]
        same = [e for e in both if (mapped[e]['home_score'], mapped[e]['away_score']) == (R[e]['home_score'], R[e]['away_score'])]
        bets = [b for b in BL if b.get('sport') == sp and b.get('event_id') in mapped and b.get('won') in (0, 1, 0.5)]
        g2 = [(b, grade(b, mapped[b['event_id']])) for b in bets]
        g2 = [(b, w) for b, w in g2 if w is not None]
        rep[sp] = dict(source=source, backup_finals=len(G), mapped=len(mapped), unmapped=len(G) - len(mapped), with_espn_final=len(both),
                       same_score=len(same), diff=[(e, (mapped[e]['home_score'], mapped[e]['away_score']), (R[e]['home_score'], R[e]['away_score'])) for e in both if e not in same],
                       bets_regraded=len(g2), bets_same_grade=sum(1 for b, w in g2 if w == b['won']),
                       bets_diff=[(b['id'], b['market'], b['side'], b.get('line'), b['won'], w) for b, w in g2 if w != b['won']])
    return rep


def main():
    a = sys.argv[1:]
    if not a or a[0] != 'verify': print(__doc__); return 2
    days = int(a[a.index('--days') + 1]) if '--days' in a else 7
    sports = (a[a.index('--sports') + 1] if '--sports' in a else 'nhl,nba,nfl,cfb,cbb').split(',')
    rep = verify(days, sports)
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
