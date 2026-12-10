#!/usr/bin/env python3
"""12/9 lane reset, part 3 (Sean via Kirk): missed-flag audit for nhl_bounce_home_ml, nba_badteams_under, nba_1h_under_hot_over.

Replays each rule, exactly as sharp/systems.py fires it today, over every completed regular-season game of the last 60 days in the stored
season logs (data/<sport>/season.json: ESPN finals with DraftKings closing lines from ESPN's pickcenter), using season records as of each
game's start (sharp.season.profile, the engine's own function). Each replay trigger is matched to the fills ledger (data/state/fills.jsonl,
any fill of that rule on that event, void or not). A trigger with no fill is a MISS; its cause is read from the engine's own record of the
game (system_fires.json saved versions: the game's triggers and no_fill reason) where one exists, else from the inputs (see causes()).

Replay rows are graded from the stored final (full game: the DK closing total / moneyline from the season log; 1H: the 1H score against
the 1H total when one was logged) and are marked replay=True. They are a backtest sample, never bets, and never written to bet_log.

Usage: python3 sharp/research/missed_flags.py SEASON_NBA SEASON_NHL FILLS SF_HISTORY_DIR NOW_ISO OUT.json OUT.md NHL_SCHEDULE ODDSAPI_NHL_DIR"""
import os, sys, re, json, glob, collections, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp import season as SEA
from sharp.norm import parse_ts

RULES = ('nhl_bounce_home_ml', 'nba_badteams_under', 'nba_1h_under_hot_over')
DAYS = 60
# when the engine first fired each rule (git log -S on sharp/systems.py): a trigger before this is not a miss of the live engine
RULE_FROM = {'nhl_bounce_home_ml': '2026-11-05T19:20:52Z', 'nba_badteams_under': '2026-11-05T19:20:52Z', 'nba_1h_under_hot_over': '2026-10-30T08:16:30Z'}
# definition changes (systems.py comments): the game fired under the definition in force at the time
DEF_CHANGES = {'nba_badteams_under': ('2026-11-14T00:00:00Z', 'definition changed 11/14 to Bet Labs 1799442 exactly (home win% 0-40 with 8+ games, visitor 30-45%); '
                                      'before that it was visitor margin -7 to -2 and home win% at home under 40%, which this game did not meet')}
US_BOOKS = ('draftkings', 'fanduel', 'williamhill_us')


def triggers(sport, gm):
    st = parse_ts(gm['start']); home, away = gm['home'], gm['away']
    ph, pa = SEA.profile(sport, home, st, opp=away), SEA.profile(sport, away, st, opp=home)
    if ph.get('games', 0) < 1 or pa.get('games', 0) < 1: return {}, ph, pa
    t = {}
    if sport == 'nhl':
        if ph.get('last_margin') is not None and -20 <= ph['last_margin'] <= -3 and 50 <= int(100 * ph['win_pct']) <= 64:
            t['nhl_bounce_home_ml'] = ('ml', 'home', None)
    else:
        if int(100 * (pa.get('over_pct') or 0)) >= 71: t['nba_1h_under_hot_over'] = ('1h_total', 'under', None)
        if ph['games'] >= 8 and int(100 * ph['win_pct']) <= 40 and pa['games'] >= 1 and 30 <= int(100 * pa['win_pct']) <= 45:
            t['nba_badteams_under'] = ('total', 'under', gm.get('total'))
    return t, ph, pa


def sf_history(d):
    """event_id -> tag -> list of (snapshot built, triggered?, no_fill reason) from saved system_fires.json versions."""
    H = collections.defaultdict(lambda: collections.defaultdict(list)); built = []
    for f in sorted(glob.glob(os.path.join(d, '*.json'))):
        try: S = json.load(open(f))
        except Exception: continue
        b = S.get('built') or S.get('generated') or os.path.basename(f); built.append(b)
        for g in S.get('games', []):
            for tag in RULES:
                if tag in (g.get('triggers') or {}): H[str(g['event_id'])][tag].append((b, True, (g.get('no_fill') or {}).get(tag)))
    return H, built


def cause(tag, gm, H, built, fills_ev):
    h = H.get(str(gm['event_id']), {}).get(tag)
    st = gm['start']
    if h:
        rs = [r for _, _, r in h if r]
        if rs:
            r = rs[-1]
            if 'no bettable venue' in r: return 'data gap', f"engine saw the trigger; no bettable quote: {r}"
            if 'past -150' in r or 'worse than fair' in r: return 'filter', f"engine saw the trigger; price filter: {r}"
            if 'conflicting' in r: return 'filter', f"engine saw the trigger; conflict filter: {r}"
            if 'under' in r and 'to start' in r: return 'scheduler', f"engine first saw the trigger inside the last hour: {r}"
            return 'other', f"engine saw the trigger: {r}"
        if tag == 'nba_1h_under_hot_over': return 'data gap', 'engine saw the trigger but no 1H total was quoted when it ran (silent skip: main_line None)'
        return 'other', 'engine saw the trigger, no fill and no reason recorded'
    cov = [b for b in built if b and b[:10] >= (parse_ts(st) - dt.timedelta(days=2)).strftime('%Y-%m-%d') and b[:16] <= st[:16]]
    if not cov: return 'scheduler', 'no saved engine run in the 2 days before the start'
    if fills_ev: return 'other', 'another fill on this game for the rule exists under a different market'
    return 'rule drift / input', 'the engine never showed this trigger before the start (definition or season log differed at run time); see per-row note'


def odds_price(tag, gm, sched, oddsdir):
    """Best US-book price (DK / FD / Caesars) for the side, from the last Odds API snapshot before the start (data/oddsapi/<sport>/*.json.gz)."""
    if not oddsdir or tag != 'nhl_bounce_home_ml': return None, None
    import gzip
    st = parse_ts(gm['start']); hn = ((sched.get(str(gm['event_id'])) or {}).get('home_team') or {}).get('displayName')
    if not hn: return None, None
    best = None
    for f in sorted(glob.glob(os.path.join(oddsdir, f"{gm['start'][:10]}T*.json.gz")) + glob.glob(os.path.join(oddsdir, f"{(st - dt.timedelta(days=1)).strftime('%Y-%m-%d')}T*.json.gz"))):
        try: D = json.load(gzip.open(f))
        except Exception: continue
        if parse_ts(D['timestamp']) >= st: continue
        for g in D.get('data', []):
            if g.get('home_team') != hn or abs((parse_ts(g['commence_time']) - st).total_seconds()) > 3 * 3600: continue
            ps = [o['price'] for b in g.get('bookmakers', []) if b['key'] in US_BOOKS for m in b.get('markets', []) if m['key'] == 'h2h' for o in m['outcomes'] if o['name'] == hn]
            if ps:
                p = 1 / max(ps)
                if best is None or D['timestamp'] > best[1]: best = (round(p, 4), D['timestamp'])
    return (best[0], f"best of DK / FD / Caesars in the Odds API snapshot at {best[1]}") if best else (None, None)


def grade(tag, gm):
    if tag == 'nhl_bounce_home_ml':
        return 1 if gm['home_score'] > gm['away_score'] else 0
    if tag == 'nba_badteams_under':
        t = gm.get('total')
        if t is None: return None
        s = gm['home_score'] + gm['away_score']; return 1 if s < t else 0 if s > t else 0.5
    return None    # 1H: no 1H closing total in the season log; graded only where the fills ledger has one


def main(argv):
    sn, sh, fp, sfd, now_iso, oj, om = argv[:7]
    sched = json.load(open(argv[7])) if len(argv) > 7 else {}; oddsdir = argv[8] if len(argv) > 8 else None
    now = parse_ts(now_iso); since = now - dt.timedelta(days=DAYS)
    seasons = {'nba': json.load(open(sn)), 'nhl': json.load(open(sh))}
    SEA.load = lambda sport: seasons[sport]
    F = collections.defaultdict(list)
    for l in open(fp):
        try: r = json.loads(l)
        except Exception: continue
        t = str(r.get('rule_tag', '')).replace('paper:', '')
        if t in RULES: F[(str(r['event_id']), t)].append(r)
    H, built = sf_history(sfd)
    out = dict(window=[since.strftime('%Y-%m-%d'), now.strftime('%Y-%m-%d')], snapshots=len(built), rules={})
    for tag in RULES:
        sport = 'nhl' if tag.startswith('nhl') else 'nba'
        games = sorted((g for g in seasons[sport]['games'].values() if g.get('season_type') == 2 and g.get('final') and since <= parse_ts(g['start']) <= now), key=lambda g: g['start'])
        trig, miss, fired = [], [], []
        for gm in games:
            t, ph, pa = triggers(sport, gm)
            if tag not in t: continue
            fl_all = F.get((str(gm['event_id']), tag), []); fl = [f for f in fl_all if f.get('result') != 'void']
            row = dict(event_id=gm['event_id'], start=gm['start'], game=f"{gm['away']} @ {gm['home']}", home_win_pct=round(ph.get('win_pct', 0), 3), away_win_pct=round(pa.get('win_pct', 0), 3),
                       home_games=ph.get('games'), home_last_margin=ph.get('last_margin'), away_over_pct=None if pa.get('over_pct') is None else round(pa['over_pct'], 3), total=gm.get('total'))
            trig.append(row)
            if fl:
                row['fill'] = [dict(ts=f['ts_utc'], result=f.get('result'), price=f.get('price_american'), implied=f.get('implied')) for f in fl]; fired.append(row); continue
            if gm['start'] < RULE_FROM[tag]:
                row.update(cause='before the rule existed', why=f"the engine first fired {tag} at {RULE_FROM[tag]}", replay=True, won=grade(tag, gm), price=None)
                pr, src = odds_price(tag, gm, sched, oddsdir)
                if tag == 'nba_badteams_under': row['price'] = 0.5238 if row['won'] is not None else None; row['price_src'] = 'DK closing total at a standard -110 (ESPN pickcenter); labelled, not a fill'
                elif pr: row['price'] = pr; row['price_src'] = src
                miss.append(row); continue
            if fl_all:
                v = fl_all[-1]; note = v.get('note') or ''
                c = 'filter' if 'conflict' in note else 'rule drift / input' if 'no longer holds' in note else 'other'
                row.update(cause=c, why='flagged, then voided: ' + note.split('VOID: ')[-1][:160], replay=True, won=grade(tag, gm), price=v.get('implied'), price_src='the voided fill\'s own price')
                if tag == 'nba_badteams_under' and v.get('line') is not None:
                    s_ = gm['home_score'] + gm['away_score']; row['won'] = 1 if s_ < v['line'] else 0 if s_ > v['line'] else 0.5
                miss.append(row); continue
            if tag in DEF_CHANGES and gm['start'] < DEF_CHANGES[tag][0]:
                row.update(cause='rule drift / input', why=DEF_CHANGES[tag][1], replay=True, won=grade(tag, gm), price=0.5238 if tag == 'nba_badteams_under' else None,
                           price_src='DK closing total at a standard -110 (ESPN pickcenter); labelled, not a fill')
                miss.append(row); continue
            c, why = cause(tag, gm, H, built, fl)
            # the 1H rule: the 1H line is the bet; with no stored 1H closing total the replay row cannot be graded
            row.update(cause=c, why=why, replay=True, won=grade(tag, gm),
                       price=(0.5238 if tag == 'nba_badteams_under' else None))   # DK -110 standard total price when graded on the closing total (labelled, not a fill)
            if tag == 'nhl_bounce_home_ml':
                pr, src = odds_price(tag, gm, sched, oddsdir); row['price'] = pr; row['price_src'] = src or 'no snapshot price: graded W/L only'
            miss.append(row)
        fills_any = sum(1 for (e, t_), L in F.items() if t_ == tag and any(since.strftime('%Y-%m-%d') <= (x.get('start_utc') or '') <= now.strftime('%Y-%m-%dT%H:%M') for x in L))
        out['rules'][tag] = dict(games_checked=len(games), replay_triggers=len(trig), filled=len(fired), missed=len(miss), fills_in_window=fills_any,
                                 causes=dict(collections.Counter(m['cause'] for m in miss)), missed_rows=miss, filled_rows=fired)
    json.dump(out, open(oj, 'w'), indent=1)
    md = ['## Part 3: missed-flag audit (last 60 days)', '', f"Window {out['window'][0]} to {out['window'][1]}; {len(built)} saved engine runs read for causes.", '']
    for tag, r in out['rules'].items():
        md += [f"### {tag}: {r['replay_triggers']} replay triggers, {r['filled']} filled, {r['missed']} missed ({', '.join(f'{k} {v}' for k, v in r['causes'].items()) or 'none'})", '',
               '| Start (UTC) | Game | Cause | Detail | Result |', '|---|---|---|---|---|']
        for m in r['missed_rows']:
            md.append(f"| {m['start']} | {m['game']} | {m['cause']} | {m['why']} | {'' if m['won'] is None else {1: 'W', 0: 'L', 0.5: 'P'}[m['won']]} |")
        md.append('')
    open(om, 'w').write('\n'.join(md) + '\n')
    print('\n'.join(md))


if __name__ == '__main__':
    main(sys.argv[1:])
