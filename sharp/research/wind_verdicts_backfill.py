#!/usr/bin/env python3
"""12/17 (Sean via Kirk): write data/state/betlabs_wind_verdicts.json, Bet Labs' verdict for every wind fill whose game started.

Per fill (data/state/fills.jsonl, wind tags, not void), game on or before the past-picks file's complete_to date: counted if the game is on
Bet Labs' own 2026 past-picks list for the screen (data/research/betlabs_wind_picks_2026.json: read-only pulls 11/24 and 12/17 of each
saved screen's SportEvents.GetGames list). Later games get no verdict (the fill keeps the live lapse call, which follows the Bet Labs pull).
Check (review 12/17): each screen's 2026 W-L on the past-picks list must equal Bet Labs' saved this_season record; a mismatch writes
nothing and exits 1. The record is the one pulled with the past picks (the file's "season", 12/18 weekly job) when present, else
data/betlabs/records.json.
Runs weekly (12/18): tools/betting/wind_verdicts_job.sh pulls the past picks read-only, merges them (sharp/research/wind_picks_merge.py)
and re-runs this; sharp/research/wind_verdict_stale.py alerts when a played wind fill still has no verdict 3 days after the game.
Team names: ESPN display names from data/<sport>/schedule.json, else the season log abbreviation mapped through the schedule.
Usage (repo root): python3 sharp/research/wind_verdicts_backfill.py [--dry]"""
import collections, datetime as dt, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); sys.path.insert(0, ROOT)
from sharp import wind_verdict as WV
from sharp import systems as S          # _bsame: the same team-name match the live rules use

PAST_PICKS = os.path.join(ROOT, 'data', 'research', 'betlabs_wind_picks_2026.json')
RECORDS = os.path.join(ROOT, 'data', 'betlabs', 'records.json')


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def et_date(s): return (ts(s) - dt.timedelta(hours=5)).date().isoformat()


def same_game(a1, h1, a2, h2):
    return (S._bsame(a1, a2) and S._bsame(h1, h2)) or (S._bsame(a1, h2) and S._bsame(h1, a2))      # neutral sites list either way


def names():
    disp, ab = {}, {}
    for sp in ('nfl', 'cfb'):
        p = os.path.join(ROOT, 'data', sp, 'schedule.json')
        for ev, g in (json.load(open(p)) if os.path.exists(p) else {}).items():
            a, h = (g.get('away_team') or {}).get('displayName'), (g.get('home_team') or {}).get('displayName')
            if a and h: disp[(sp, ev)] = (a, h)
            for side, nm in (('away', a), ('home', h)):
                if g.get(side) and nm: ab[(sp, g[side])] = nm
        p = os.path.join(ROOT, 'data', sp, 'season.json')
        for ev, g in ((json.load(open(p)) if os.path.exists(p) else {}).get('games') or {}).items():
            if (sp, ev) not in disp and g.get('away') and g.get('home'):
                disp[(sp, ev)] = (ab.get((sp, g['away']), g['away']), ab.get((sp, g['home']), g['home']))
    return disp


def records_check(past, season=None, after=None):
    """[] when every wind screen's 2026 W-L on the past-picks list equals Bet Labs' saved this_season record, else the mismatches.
    season: {sid: [W, L, P]} pulled with the past picks (same moment); falls back to data/betlabs/records.json."""
    R = {} if season else (json.load(open(RECORDS)).get('screens') or {}); bad = []
    for sid in sorted({str(v) for v in WV.SCREEN.values()}):
        rows = [r for r in past.get(sid, []) if r[0] >= '2026-08-01']
        got = (sum(r[4] == 'W' for r in rows), sum(r[4] == 'L' for r in rows), sum(r[4] == 'P' for r in rows))
        if season:
            s3 = season.get(sid) or [None, None, None]; a3 = (after or {}).get(sid) or [0, 0, 0]      # graded games past complete_to
            want = tuple(None if x is None else x - y for x, y in zip((s3[0], s3[1], s3[2] or 0), a3))
        else:
            ts_ = (R.get(sid) or {}).get('this_season') or {}
            want = (ts_.get('w'), ts_.get('l'), ts_.get('p') or 0)
        if got != want: bad.append(f'screen {sid}: past picks {got} vs Bet Labs this_season {want}')
    return bad


def one_per_screen(V):
    """review r3 12/17 (must-fix): wind1014 and wind1014_cold read the same Bet Labs screen (1772775). Bet Labs counts a game once per screen,
    so at most one fill per screen, game and paper/live kind is counted: the fill live at kickoff (not lapsed), earliest flag first. In place."""
    grp = collections.defaultdict(list)
    for fid, v in V.items():
        if v['counted']: grp[(WV.SCREEN[v['rule']], v['event_id'], v.get('paper'))].append(fid)
    for k, ids in grp.items():
        if len(ids) < 2: continue
        keep = sorted(ids, key=lambda i: (V[i]['was_lapsed'], V[i]['ts'], i))[0]
        for i in ids:
            if i != keep: V[i].update(counted=False, src=f"Bet Labs counts this game once on its screen (counted on fill {keep})")
        print(f'[verdicts] one screen, one game: kept {keep}, uncounted {[i for i in ids if i != keep]}')
    return V


def main(dry=False):
    P = json.load(open(PAST_PICKS)); past = P['picks']; to = P.get('complete_to') or '2026-11-23'; disp = names()
    bad = records_check(past, P.get('season'), P.get('season_after_complete_to'))
    if bad:
        print('[verdicts] STOP: past picks do not match Bet Labs records: ' + '; '.join(bad)); sys.exit(1)
    lapsed = set(json.load(open(os.path.join(ROOT, 'data', 'state', 'lapsed_fills.json'))))
    now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'); V = {}; miss = []
    for l in open(os.path.join(ROOT, 'data', 'state', 'fills.jsonl')):
        f = json.loads(l); tag = str(f.get('rule_tag', '')).replace('paper:', '')
        if tag not in WV.WIND_TAGS or f.get('result') == 'void' or f.get('mclass', 'game') != 'game' or f['start_utc'] > now: continue
        sp = 'cfb' if tag.startswith('cfb') else 'nfl'; sid = WV.SCREEN[tag]; d = et_date(f['start_utc'])
        if d > to: continue
        nm = disp.get((sp, str(f['event_id'])))
        if not nm: miss.append(f['fill_id']); continue
        a, h = nm
        hit = [p for p in past.get(str(sid), []) if p[0] == d and same_game(p[1], p[2], a, h)]
        V[f['fill_id']] = dict(rule=tag, paper=str(f.get('rule_tag', '')).startswith('paper:'), event_id=str(f['event_id']), game=f'{a} @ {h}', start=f['start_utc'], ts=f['ts_utc'], result=f.get('result'),
                               was_lapsed=f['fill_id'] in lapsed, counted=bool(hit), wind=hit[0][3] if hit else None, bl_result=hit[0][4] if hit else None,
                               src=(f"Bet Labs past picks: counted at {hit[0][3]} mph" if hit else 'Bet Labs past picks: not counted'))
    one_per_screen(V)
    doc = dict(built=now, note=WV.__doc__.split('\n')[0], past_picks=P.get('pulls'), complete_to=to, fills=dict(sorted(V.items())))
    c = collections.Counter((v['rule'], v['counted'], v['was_lapsed'], v['ts'] >= WV.SWITCH_TS) for v in V.values())
    for k in sorted(c): print('[verdicts]', k, c[k])
    if miss: print(f'[verdicts] {len(miss)} fills without team names (no verdict): {miss}')
    if not dry:
        tmp = WV.PATH + '.tmp'; json.dump(doc, open(tmp, 'w'), indent=1); os.replace(tmp, WV.PATH); print(f'[verdicts] wrote {len(V)} fills -> {WV.PATH}')
    return doc


if __name__ == '__main__':
    main('--dry' in sys.argv)
