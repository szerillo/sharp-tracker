#!/usr/bin/env python3
"""Board and tracker audit (Sean, 11/4: "how do we stop this from happening / ensure data quality of the board and the tracker").

Runs after every signals and tracker job and checks the published data against the records, so a problem shows on the board (red
banner) and on the phone (ntfy, when NTFY_TOPIC is set) the run it happens, instead of being noticed by eye hours later.

  freshness      each board file's build time vs how often its job runs (inside the 10 AM to 2 AM ET window)
  sharp feed     the newest Polymarket sharp fill is recent (the Data API v1 retirement stopped it silently for a day on 11/2)
  open bets      every open system bet in the fills ledger is on the board (the NBA unders vanished twice on 11/4)
  tennis picks   every open set-1 pick in the paper log is on the tennis watch
  duplicates     one live fill per rule per game x market; one tennis pick per match
  bet tracker    every flagged bet in the three records is in the bet tracker
  graded         every bet on a finished game has a result a day later, or a written reason (12/26; ungraded() below)
  data feeds     ESPN, Pinnacle and Action Network answered this job's requests (12/3; data/state/fetch_health_<job>.json)
Writes data/state/audit.json: {built, ok, checks: [{name, ok, level, detail}]}. Alerts only when a check newly fails; the graded check once
per row (data/state/audit_alerted.jsonl).
Usage: python3 sharp/audit.py"""
import os, sys, json, hashlib, subprocess, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
SD = os.path.join(ROOT, 'data', 'state'); OUT = os.path.join(SD, 'audit.json')
NOW = dt.datetime.now(dt.timezone.utc); ET = __import__('zoneinfo').ZoneInfo('America/New_York')
ACTIVE = NOW.astimezone(ET).hour >= 10 or NOW.astimezone(ET).hour < 2


def ts(s):
    if not s: return None
    return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00').replace(' ', 'T'))


def load(p, default=None):
    try: return json.load(open(os.path.join(ROOT, p)))
    except Exception: return default


def jl(p):
    try: return [json.loads(l) for l in open(os.path.join(ROOT, p)) if l.strip()]
    except Exception: return []


def pub(i):
    """The form of a bet's id in the public files this writes: the same for every kind of bet. The Mac's watcher (tools/betting/tracker_ci_watch.py) makes
    the same form from each id in the bet log to find the row, so change both together."""
    return 'b:' + hashlib.sha256(str(i).encode()).hexdigest()[:16]


# 12/26: bets (as pub(id)) with no result to come, each looked up by hand (ESPN status; Polymarket refunded every college market below at 50-50)
NO_RESULT = {
    'b:e6acf8137c0011ae': 'Oral Roberts @ Creighton 12/1 canceled',
    'b:faec6a32c78180b3': 'Pepperdine @ Oregon 11/15 canceled',
    'b:f397ba54390f025f': 'Pepperdine @ Oregon 11/15 canceled',
    'b:025619990c0d57d3': 'Pepperdine @ Oregon 11/15 canceled',
    'b:800f8ed0aaa8d1d7': 'Washington @ Utah 11/14 moved to 12/5, market refunded',
    'b:113223180387881f': 'Louisiana @ UNCW 11/14 postponed',
    'b:d2d12af6b81c38a1': 'UNC Greensboro @ Cornell 11/14 postponed',
}
GRADE_BY_H = 28      # hours after the listed start: a day after the final whistle (no game we bet runs over 4 hours)


def ungraded(bl, now=None):
    """Bets with no result GRADE_BY_H hours after the start: board bets, rows in the public record, and our own fills. A row left out by rule
    says so in `excluded` (lapsed wind, roof, void, bad price) and is not a missing grade. -> [(id, is a real bet)]"""
    now = now or NOW; out = []; rows = bl.get('rows') or []; by = {r.get('id'): r for r in rows}
    held = {f.get('match') for f in (bl.get('placed') or {}).get('rows') or [] if f.get('won') is None}      # a paper row with an open real bet on it counts as a real bet
    def late(r):
        for k in ('start', 'flagged', 'placed'):      # no readable start: go by when it was logged, never skip it
            try:
                t = ts(r.get(k))
                if t: return (now - (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc))).total_seconds() > GRADE_BY_H * 3600
            except ValueError: continue
        return True
    for r in rows:
        bet = r.get('board_status') == 'bet'
        if r.get('won') is None and (bet or r.get('in_record')) and not r.get('excluded') and pub(r.get('id')) not in NO_RESULT and late(r):
            out.append((r.get('id'), bet or r.get('id') in held))
    for f in (bl.get('placed') or {}).get('rows') or []:
        m = by.get(f.get('match')) or {}
        if m and m.get('won') is None and not m.get('excluded') and (m.get('board_status') == 'bet' or m.get('in_record')): continue   # same bet: its row speaks for it
        if f.get('won') is None and not str(m.get('excluded') or '').startswith('void') and pub(f.get('id')) not in NO_RESULT and late(f):
            out.append((f.get('id'), True))
    return out


ALERTED = 'data/state/audit_alerted.jsonl'      # {pub(id), at}: every row already sent to the phone. A row log, so when two jobs push at once git
KEEP_DAYS = 90                                    # keeps both jobs' rows (append_merge.py); inside audit.json 21 of 27 test merges lost one


def alerted_rows():
    """The rows already sent: this checkout's list plus main's now (the ledger check just fetched it; another job may have alerted since)."""
    try: mine = open(os.path.join(SD, os.path.basename(ALERTED))).read()
    except OSError: mine = ''
    try: main_ = subprocess.run(['git', 'show', f'origin/main:{ALERTED}'], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout
    except Exception: main_ = ''
    out = {}
    for l in (mine + '\n' + main_).split('\n'):
        try: r = json.loads(l); out.setdefault(r['id'], r)
        except (ValueError, KeyError, TypeError): continue
    return out


def save_alerted(told, sent, still_open):
    """Add the rows just sent. A row stays KEEP_DAYS, or for as long as it still has no result, so the list cannot grow without limit."""
    told = dict(told, **{i: dict(id=i, at=NOW.strftime('%Y-%m-%dT%H:%M:%SZ')) for i in sent}); old = (NOW - dt.timedelta(days=KEEP_DAYS)).strftime('%Y-%m-%d')
    with open(os.path.join(SD, os.path.basename(ALERTED)), 'w') as f:
        f.writelines(json.dumps(r) + '\n' for i, r in told.items() if i in still_open or str(r.get('at') or '') >= old)


def newly_failing(checks, prev, told=()):
    """Checks to alert on: failing now and fine last time. A check that names its rows in `ids` alerts once per row, ever (`told` = rows
    already sent), so a row that drops out of the bet log and comes back is not sent again. `new` = the rows to name."""
    old = {c['name'] for c in prev.get('checks') or [] if not c['ok']}; out = []
    for c in checks:
        new = [i for i in c.get('ids') or [] if i not in told]
        if new or (not c['ok'] and not c.get('ids') and c['name'] not in old): out.append(dict(c, new=new))
    return out


def main():
    C = []
    def check(name, ok, detail, level='error'): C.append(dict(name=name, ok=bool(ok), level=level, detail=detail))
    # ---- freshness (minutes allowed since the last build, while the jobs run)
    if ACTIVE:
        for f, key, mins, what in (('data/state/sharp_accounts.json', 'built', 20, 'sharp signals (5-minute job)'),
                                   ('data/state/flow_live.json', 'built', 60, 'big money / Kalshi moves (20-minute job)'),
                                   ('data/state/tennis_watch.json', 'built', 60, 'tennis watch (20-minute job)'),
                                   ('data/state/bet_log.json', 'built', 60, 'bet tracker (20-minute job)'),
                                   ('data/state/system_fires.json', 'built', 5 * 60, 'system bets (3 runs a day)')):
            b = ts((load(f) or {}).get(key)); age = None if not b else (NOW - b).total_seconds() / 60
            check(f'fresh: {what}', age is not None and age <= mins, f"last built {round(age) if age is not None else '?'} min ago (allowed {mins})")
    # ---- Polymarket sharp feed
    fills = jl('data/polymarket/sharp_fills.jsonl')
    last = max((r.get('ts') or 0 for r in fills), default=0)
    if ACTIVE and fills:
        hrs = (NOW.timestamp() - last) / 3600
        check('sharp feed: Polymarket fills arriving', hrs <= 6, f"newest sharp fill {hrs:.1f} h ago", level='warn' if hrs <= 12 else 'error')
    # 12/30: requests refused or failing (loggers/poly_sharps.py health()): open after 3 bad runs in a row until an hour without a bad run
    h = (load('data/polymarket/_sharp_state.json') or {}).get('_health')
    if h: check('sharp accounts readable', not h.get('open'), h.get('what') or '' if h.get('open') else 'the last run read them')
    # ---- open system bets on the board
    view = load('data/state/system_fires.json') or {}
    shown = {f.get('fill_id') for g in view.get('games') or [] for f in g.get('fills') or []}
    ledger = jl('data/state/fills.jsonl')
    open_ = [r for r in ledger if str(r.get('rule_tag', '')).startswith('paper:') and r.get('result') is None and ts(r['start_utc']) and ts(r['start_utc']) > NOW]
    tiers = {k: (v.get('evidence') or {}).get('tier') for k, v in (view.get('rules') or {}).items()}
    missing = [r for r in open_ if r['fill_id'] not in shown and tiers.get(r['rule_tag'][6:]) in ('A', 'B', 'C')]
    check('open system bets all on the board', not missing, f"{len(open_)} open, {len(missing)} missing" + (': ' + ', '.join(f"{r['rule_tag'][6:]} {r['event_id']}" for r in missing[:6]) if missing else ''))
    # ---- duplicates
    seen = {}; dups = []
    for r in ledger:
        if r.get('result') == 'void' or not str(r.get('rule_tag', '')).startswith('paper:'): continue
        k = (r['event_id'], r['rule_tag'], r['market'])
        if k in seen: dups.append(k)
        seen[k] = 1
    tp = jl('data/tennis/fs_paper.jsonl'); tk = {}; tdup = 0
    for p in tp:
        k = (frozenset((p.get('fav_name'), p.get('opp_name'))), (p.get('start') or '')[:10])
        tdup += k in tk; tk[k] = 1
    check('no duplicate bets in the records', not dups and not tdup, f"{len(dups)} duplicate system fills, {tdup} duplicate tennis picks")
    # ---- tennis picks on the watch
    tw = load('data/state/tennis_watch.json') or {}
    rows = {r.get('event_id') for r in tw.get('rows') or []}
    topen = [p for p in tp if ts(p.get('start')) and ts(p['start']) > NOW]
    tmiss = [p for p in topen if p['event_id'] not in rows]
    check('open tennis picks on the tennis watch', not tmiss, f"{len(topen)} open, {len(tmiss)} not on the watch" + (': ' + ', '.join(p.get('fav_name') or '?' for p in tmiss[:5]) if tmiss else ''), level='warn')
    # ---- bet tracker completeness
    bl = load('data/state/bet_log.json') or {}
    ids = {r.get('id') for r in bl.get('rows') or []}
    want = {'s:' + r['fill_id'] for r in ledger if r.get('result') != 'void' and r.get('mclass', 'game') == 'game' and str(r.get('rule_tag', '')).startswith('paper:')}
    _seen = set()    # 11/9: the tracker counts one sharp bet per game, market and side (the first line logged), same here
    for p in sorted(jl('data/state/sharp_paper.jsonl'), key=lambda p: p.get('logged') or ''):
        k = (p.get('slug'), p.get('mtype'), p.get('side'))
        if k not in _seen: _seen.add(k); want.add('p:' + p['cond'])
    gap = want - ids
    check('bet tracker has every flagged bet', not gap, f"{len(want)} in the records, {len(gap)} missing from the tracker", level='warn' if len(gap) <= 3 else 'error')
    try: ug = ungraded(bl); ug_err = None
    except Exception as e: ug = []; ug_err = f"could not read the bet log rows ({type(e).__name__})"      # never stops the other checks
    check('every finished bet is graded', not ug and not ug_err, ug_err or f"{len(ug)} with no result {GRADE_BY_H - 4} hours after the game",
          level='error' if ug else 'warn')      # one level for every kind of row: paper = warn, ours = error would tell a visitor which paper rows we bet
    C[-1]['ids'] = sorted(pub(i) for i, _ in ug)      # public file: a count and neutral ids, nothing that names a bet, tells one kind from another or (sorted) shows where it came from
    check('bet log rows readable', not ug_err, ug_err or 'read')      # its own error: the graded check above can only say warn when it could not look
    # 12/16 (Duet 9.5d): rows with no sport land in an 'Other' bucket and drop off every sport tab (923 did, from the 5-minute board job)
    nosp = [r.get('id') for r in bl.get('rows') or [] if not r.get('sport')]
    check('every bet-tracker row has a sport', not nosp, f"{len(nosp)} rows with no sport" + (': ' + ', '.join(str(i) for i in nosp[:5]) if nosp else ''))
    # 12/16 (wind roof fix review): a broken data/<sport>/roof_status.json makes listed-open games count as unknown (no wind play): say so
    rse = (load('data/state/system_fires.json') or {}).get('roof_status_errors') or []
    check('roof status file readable', not rse, 'no problems' if not rse else ' | '.join(str(x) for x in rse[:3]))
    # ---- 11/27: every listing on a screen the tool bets straight from (wind, CBB under) reached the tool
    try:
        sys.path.insert(0, HERE); import labs_match as LM
        bp = load('data/state/betlabs_picks.json') or {}
        fresh = ts(bp.get('pulled')) and (NOW - ts(bp['pulled'])).total_seconds() / 3600 <= 16
        if fresh:
            miss = LM.unmatched(bp.get('picks'), view.get('games'))
            check('Bet Labs list games on the board', not miss, f"{len(miss)} of today's list-bet listings not on the board" + (': ' + '; '.join(f"{r} {g} ({w})" for r, g, w in miss[:4]) if miss else ''),
                  level='error' if any(w.startswith('not on the board') for _, _, w in miss) else 'warn')      # no game matched = the bet is lost; a rule that did not trigger can be right
    except Exception as e: print(f"[audit] labs match failed: {e}")
    try:                                              # 11/27 td_append_guard: a push that drops paper-ledger rows (sharp/ledger_watch.py)
        import ledger_watch as LW
        drop = LW.check()
        check('paper ledgers kept every row', not drop, 'no ids lost since the last audit' if not drop else
              'rows dropped by a push: ' + ', '.join(f"{os.path.basename(f)} {n}" for f, n in drop.items()), level='warn')
    except Exception as e: print(f"[audit] ledger watch failed: {e}")
    try:                                              # 12/29 [tennis tour only]: a damaged store = tour bets slowly leave the record; bet_log goes on without it, this check says so
        import lane_tiers as LT_
        try: n_ = len(LT_.read_level_store(ROOT)); check('tennis level store', True, f'{n_} matches kept')
        except LT_.LevelStoreError as e: check('tennis level store', False, f'damaged, not used and not overwritten: {str(e)[-160:]}')
    except Exception as e: print(f"[audit] tennis level store check failed: {e}")
    pm = max((x for x in (load('data/polymarket/log/_status.json'), load('data/polymarket/_status.json')) if x), key=lambda x: x.get('at') or '', default=None)      # 12/30: loggers/polymarket.py; it was refused for seven weeks and nothing said so
    if pm and ACTIVE:
        a_ = (NOW - ts(pm['ok_at'])).total_seconds() / 3600 if pm.get('ok_at') else None
        check('Polymarket price log', a_ is not None and a_ <= 3, f"last full read {f'{a_:.1f} h ago' if a_ is not None else 'never'}; {pm.get('refused') or ''}")
    try:                                              # 12/3: ESPN / Pinnacle / Action Network blocked or failing (sharp/fetch_health.py)
        import fetch_health as FH
        bad = FH.audit_lines(SD)
        check('outside data feeds', not bad, 'ESPN, Pinnacle and Action Network answered' if not bad else ' | '.join(bad))
    except Exception as e: print(f"[audit] feed health failed: {e}")
    ok = all(c['ok'] or c['level'] == 'warn' for c in C)
    prev = load('data/state/audit.json') or {}
    told = alerted_rows(); new_bad = newly_failing(C, prev, told)
    for c in new_bad:
        if c.get('new'): c['detail'] = f"{len(c['new'])} new with no result"
    json.dump(dict(built=NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), ok=ok, checks=C), open(OUT, 'w'), indent=1)
    topic = os.environ.get('NTFY_TOPIC')
    if new_bad and topic:
        msg = '\n'.join(f"{c['name']}: {c['detail']}" for c in new_bad)
        try:
            urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{topic}", data=msg.encode(), method='POST', headers={'Title': 'Board check failed', 'Tags': 'warning', 'Priority': 'default'}), timeout=15)
            save_alerted(told, [i for c in new_bad for i in c['new']], {pub(i) for i, _ in ug})      # only once sent: a failed send is tried again
        except Exception as e: print(f"[audit] ntfy failed: {e}")
    print(f"[audit] {'OK' if ok else 'PROBLEMS'}: " + '; '.join(f"{c['name']}={'ok' if c['ok'] else c['detail']}" for c in C))


if __name__ == '__main__':
    main()
