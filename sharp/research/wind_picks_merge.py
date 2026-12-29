#!/usr/bin/env python3
"""Merge a read-only Bet Labs wind past-picks pull into data/research/betlabs_wind_picks_2026.json (12/17, Sean via Kirk: weekly refresh).

Input: the JSON returned by sharp/betlabs_wind_past.js (run in Sean's signed-in Bet Labs page by tools/betting/wind_verdicts_job.sh):
  {"pulled": ISO, "screens": {sid: {"rows": [[date, visitor, home, wind, result, units, line, vscore, hscore], ...], "season": [W, L, P]}},
   "errors": [...]}
Rules (fail loud, never write a half file):
  - every wind screen (sharp/wind_verdict.py SCREEN) must be in the pull without an error; otherwise nothing is written, exit 2
  - each screen's 2026 W-L-P on the pulled list must equal Bet Labs' saved this-season record pulled at the same moment; otherwise exit 3
  - Bet Labs is the source, so its list replaces the old one per screen. Rows that left or joined a screen for games already in the old
    file (a Bet Labs revision) are printed as REVISED, never silently.
  - complete_to = the pull's Eastern date minus one day (games on or before it are graded on Bet Labs)
The file keeps the pulled season records under "season" (and the graded games dated after complete_to, which that record already
includes, under "season_after_complete_to") so wind_verdicts_backfill.records_check compares against the same pull.
Usage (repo root): python3 sharp/research/wind_picks_merge.py PULL.json [--dry]"""
import datetime as dt, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); sys.path.insert(0, ROOT)
from sharp import wind_verdict as WV

PAST_PICKS = os.path.join(ROOT, 'data', 'research', 'betlabs_wind_picks_2026.json')
FROM = '2026-08-01'


def et_date(iso):
    t = dt.datetime.fromisoformat(iso.replace('Z', '+00:00'))
    try:
        from zoneinfo import ZoneInfo
        return t.astimezone(ZoneInfo('America/New_York')).date()
    except Exception:
        return (t - dt.timedelta(hours=5)).date()


def merge(pull, old):
    """(new doc, revisions) or raises ValueError with the reason."""
    if not isinstance(pull, dict) or not isinstance(pull.get('screens'), dict) or not pull.get('pulled'):
        raise ValueError('pull file is not a Bet Labs wind pull')
    errs = pull.get('errors') or []
    sids = sorted({str(v) for v in WV.SCREEN.values()})
    bad = [e for e in errs if any(str(e).startswith(s) for s in sids)] + [f'{s}: missing from pull' for s in sids if s not in pull['screens']]
    if bad: raise ValueError('screens failed: ' + '; '.join(map(str, bad)))
    to = (et_date(pull['pulled']) - dt.timedelta(days=1)).isoformat()
    picks, season, after, rev = {}, {}, {}, []
    for s in sids:
        sc = pull['screens'][s]; rows = sc.get('rows'); want = sc.get('season')
        if not isinstance(rows, list) or not all(isinstance(r, list) and len(r) == 9 for r in rows):
            raise ValueError(f'{s}: rows are not a list of 9-field rows')
        if not (isinstance(want, list) and len(want) == 3 and all(isinstance(x, int) for x in want)):
            raise ValueError(f'{s}: no Bet Labs season record in the pull')
        rows = sorted([r for r in rows if r[0] >= FROM and r[0] <= to and r[4] in ('W', 'L', 'P')], key=lambda r: (r[0], r[1], r[2]))
        got = [sum(r[4] == x for r in rows) for x in 'WLP']
        # games dated after complete_to can already be graded; the saved season record counts them too
        late = [r for r in sc['rows'] if r[0] > to and r[4] in ('W', 'L', 'P')]
        got_all = [got[i] + sum(r[4] == x for r in late) for i, x in enumerate('WLP')]
        if got_all != want: raise ValueError(f'{s}: past picks {got_all[0]}-{got_all[1]}-{got_all[2]} vs Bet Labs season record {want[0]}-{want[1]}-{want[2]}')
        oldk = {(r[0], r[1], r[2]): r for r in (old.get('picks') or {}).get(s, [])}
        newk = {(r[0], r[1], r[2]): r for r in rows}
        for k in sorted(set(oldk) - set(newk)):
            if k[0] <= to: rev.append(f'{s}: Bet Labs no longer lists {k[0]} {k[1]} @ {k[2]}')
        for k in sorted(set(newk) - set(oldk)):
            if k[0] <= (old.get('complete_to') or ''): rev.append(f'{s}: Bet Labs now lists {k[0]} {k[1]} @ {k[2]} ({newk[k][3]} mph)')
        for k in sorted(set(newk) & set(oldk)):
            if newk[k][4] != oldk[k][4]: rev.append(f'{s}: result changed {k[0]} {k[1]} @ {k[2]}: {oldk[k][4]} -> {newk[k][4]}')
        picks[s] = rows; season[s] = want; after[s] = [g - h for g, h in zip(got_all, got)]
    pulls = list(old.get('pulls') or []) + [pull['pulled']]
    note = old.get('note') or 'Bet Labs past picks, 2026 season, wind screens'
    if 'weekly' not in note: note += '; from 12/18 refreshed by tools/betting/wind_verdicts_job.sh (sharp/research/wind_picks_merge.py)'
    doc = dict(note=note, complete_to=max(to, old.get('complete_to') or ''), pulls=pulls[-30:], season=season, season_after_complete_to=after, picks=picks)
    return doc, rev


def main(path, dry=False):
    pull = json.load(open(path))
    old = json.load(open(PAST_PICKS)) if os.path.exists(PAST_PICKS) else {}
    try: doc, rev = merge(pull, old)
    except ValueError as e:
        print(f'[wind picks] STOP: {e}'); return 2 if 'failed' in str(e) or 'missing' in str(e) else 3
    for r in rev: print('[wind picks] REVISED', r)
    n = {s: len(v) for s, v in doc['picks'].items()}
    print(f"[wind picks] pull {pull['pulled']}: complete_to {doc['complete_to']}, rows {n}, season {doc['season']}")
    if not dry:
        tmp = PAST_PICKS + '.tmp'; json.dump(doc, open(tmp, 'w'), separators=(',', ':')); os.replace(tmp, PAST_PICKS)
    return 0


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if not a: print(__doc__); sys.exit(64)
    sys.exit(main(a[0], '--dry' in sys.argv))
