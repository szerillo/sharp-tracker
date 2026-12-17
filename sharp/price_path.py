#!/usr/bin/env python3
"""Price-path logging (12/17, Kirk for Sean; LOGGING ONLY). The signal hunt (research/process/TRACKER_SIGNAL_HUNT_RESULTS_2026-12-17.md,
S5 and T2) was blocked because nothing records prices after an alert. This module writes two row logs and nothing else:

  data/state/price_path/alerts_YYYY-MM.jsonl   one row per sharp-account alert (a sharp_paper.jsonl row) at +0, +5, +15, +30 and
                                               +60 minutes after it was logged: the best bettable price per venue from the board file
                                               the alert job already reads, each venue's quote time, the board's fair, and Pinnacle's
                                               price on the same line from the board ladder, plus the Polymarket ask the job already
                                               fetched this run. Written by sharp/sharp_live.py (prices_fast, every 5 minutes).
  data/state/price_path/sys_YYYY-MM.jsonl      one row per system fire at fire time ('fire') and one about 60 minutes before the start
                                               ('t60'): Pinnacle's quote on the fired line and side, the other side, and Pinnacle's own
                                               main line. Written by sharp/systems.py paper_fill (fire) and sharp/late_pass.py (t60).

Rules: no network calls, no Odds API credits (only data already in memory or on disk). Nothing here is read by any bet, alert, stake or
selection code. Every public function catches every exception, prints one warning per process per place, and returns; callers also wrap
the call. Growth is bounded: one file per month, at most a few rows per alert / fire, a per-run row cap, and writing stops (with a warning)
if a month file passes MAX_BYTES.

Marks are taken by whichever run first lands inside the mark's window; the row keeps the real age (age_min / min_to_start) and every
venue quote's own time, because the board can be up to ~30-40 minutes old. A mark with no run inside its window is simply missing."""
import os, json, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
DIR = os.path.join(ROOT, 'data', 'state', 'price_path')
ALERT_MARKS = {0: 5, 5: 7, 15: 10, 30: 15, 60: 30}      # mark (minutes after the alert) -> window length in minutes
T60_WINDOW = (40, 65)                                   # 't60' row: first run with 40 to 65 minutes left to the start
MAX_BYTES = 20_000_000                                  # a month file past this stops getting rows (warns once); normal is ~2-3 MB / month
MAX_ROWS_RUN = 400                                      # per call
LOOKBACK_MIN = 120                                      # alerts older than this are never looked at again
_warned = set()


def warn(where, e=None):
    """One warning per place per process; never raises."""
    try:
        if where in _warned: return
        _warned.add(where)
        print(f"::warning::price_path {where}: {type(e).__name__ + ': ' + str(e) if e is not None else ''} (logging only; bets and alerts unaffected)")
    except Exception:
        pass


def _ts(s):
    return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00').replace(' ', 'T'))


def _iso(d):
    return d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _path(kind, now, d=None):
    return os.path.join(d or DIR, f"{kind}_{now.strftime('%Y-%m')}.jsonl")


def _paths(kind, now, d=None):
    prev = (now.replace(day=1) - dt.timedelta(days=1))
    return [_path(kind, prev, d), _path(kind, now, d)]


def _done(kind, now, keyf, d=None):
    seen = set()
    for p in _paths(kind, now, d):
        if not os.path.exists(p): continue
        with open(p, errors='replace') as fh:
            for l in fh:
                try: seen.add(keyf(json.loads(l)))
                except Exception: continue
    return seen


def _append(kind, now, rows, d=None):
    if not rows: return 0
    p = _path(kind, now, d)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p) and os.path.getsize(p) > MAX_BYTES:
        warn(f'{kind} file over {MAX_BYTES} bytes, not writing', None); return 0
    rows = rows[:MAX_ROWS_RUN]
    blob = ''.join(json.dumps(r, separators=(',', ':'), default=str) + '\n' for r in rows)
    with open(p, 'a') as fh:
        fh.write(blob)
    return len(rows)


# ---------------------------------------------------------------- sharp alerts

def board_market(B, sport, ev, side, mtype, line):
    """(game, market) on a dashboard_<sport>.json board for this side, matched the same way as sharp_live.venue_prices."""
    for g_ in (B or {}).get('board') or []:
        if str(g_.get('event_id')) != str(ev): continue
        for m in g_.get('markets') or []:
            if m.get('market') != mtype or m.get('side') != side: continue
            if line is not None and m.get('line') != line: continue
            if line is None and m.get('line') not in (None, 0): continue
            return g_, m
    return None, None


def alert_snapshot(B, row):
    """Prices for one flagged side off the board: {venue: {cost, ts}}, fair, Pinnacle on the same line (ladder), board time."""
    import re
    num = re.findall(r'[-+]?\d+(?:\.\d+)?', row.get('bet') or '')
    line = float(num[-1]) if row.get('mtype') in ('spread', 'total') and num else None
    g_, m = board_market(B, row.get('sport'), row.get('event_id'), row.get('side_std'), row.get('mtype'), line)
    if not m: return None
    q = {b['venue']: dict(cost=round(b['cost'], 4), ts=b.get('ts')) for b in m.get('best') or [] if b.get('venue') and b.get('cost') is not None}
    pin = next((dict(p=x.get('p'), american=x.get('american'), age_min=x.get('age_min')) for x in m.get('ladder') or [] if x.get('venue') == 'Pinnacle'), None)
    nodk = {k: v['cost'] for k, v in q.items() if k != 'DK'}
    bv = min(nodk, key=nodk.get) if nodk else None
    return dict(board_at=(g_ or {}).get('priced_at') or (B or {}).get('built'), line=line, fair=m.get('fair'), q=q, pinnacle=pin,
                best_venue=bv, best_cost=nodk.get(bv) if bv else None)


def log_alerts(paper, rows, boards, now, d=None):
    """Called once per sharp_live run. paper: sharp_paper rows; rows: this run's flag rows (mapped: sport, event_id, side_std, ask);
    boards: {sport: dashboard dict}. Returns rows written. Never raises."""
    try:
        R = {r.get('cond'): r for r in rows or [] if isinstance(r, dict) and r.get('cond')}
        cand = []
        for p in paper or []:
            if not isinstance(p, dict): continue
            t0 = (p.get('first') or {}).get('logged') or p.get('logged')
            if not t0 or not p.get('cond'): continue
            try: age = (now - _ts(t0)).total_seconds() / 60
            except Exception: continue
            if not (0 <= age < LOOKBACK_MIN) or p.get('result'): continue
            mk = next((m for m, w in ALERT_MARKS.items() if m <= age < m + w), None)
            if mk is None: continue
            cand.append((p, t0, age, mk))
        if not cand: return 0
        seen = _done('alerts', now, lambda r: (r.get('cond'), r.get('side'), r.get('mark')), d)
        out = []
        for p, t0, age, mk in cand:
            if (p['cond'], p.get('side'), mk) in seen: continue
            r = R.get(p['cond']) or {}
            try: start = _ts(p['start'])
            except Exception: start = None
            if start is not None and start <= now: continue                      # game under way: no more pregame marks
            snap = None
            if r.get('sport') and r.get('event_id') and r.get('side_std'):
                try: snap = alert_snapshot(boards.get(r['sport']) if boards else None, r)
                except Exception as e: warn('alert snapshot', e)
            out.append(dict(kind='alert', cond=p['cond'], side=p.get('side'), slug=p.get('slug'), bet=p.get('bet'), mtype=p.get('mtype'), grade=p.get('grade'),
                            event_id=p.get('event_id') or r.get('event_id'), sport=r.get('sport'), alert_at=t0, mark=mk, at=_iso(now), age_min=round(age, 1),
                            min_to_start=round((start - now).total_seconds() / 60, 1) if start else None, alert_price=p.get('price'),
                            poly_ask=r.get('ask'), status=r.get('status'), venues=snap))
        return _append('alerts', now, out, d)
    except Exception as e:
        warn('log_alerts', e); return 0


# ---------------------------------------------------------------- system fires (Pinnacle)

def _q(r):
    return dict(ts=r[0], line=r[3], implied=r[5], american=r[10]) if r else None


def pinnacle_quotes(eq, market, line, side, ts_iso, part, max_age=240):
    """Pinnacle's latest quote (within max_age minutes) on the fired line and side, the other side of it, and Pinnacle's own main line
    for this side (its latest quote time; the line priced closest to even if several)."""
    from sharp import fair as F
    this = eq.latest('Pinnacle', market, line, side, ts_iso, max_age, part)
    other_side = F.OTHER.get(side)
    is_spread = market.endswith('spread') or market.endswith('rl')
    other_line = -line if (is_spread and line is not None) else line
    other_part = part
    if part is not None and eq.event and other_side in ('home', 'away'): other_part = eq.event[4] if other_side == 'home' else eq.event[3]
    other = eq.latest('Pinnacle', market, other_line, other_side, ts_iso, max_age, other_part) if other_side else None
    best = None
    for (v, m, l, s, p), L in eq.idx.items():
        if v != 'Pinnacle' or m != market or s != side or p != part: continue
        r = eq.latest(v, m, l, s, ts_iso, max_age, p)
        if not r or r[5] is None: continue
        k = (r[0], -abs(r[5] - 0.5))
        if best is None or k > best[0]: best = (k, r)
    return dict(this=_q(this), other=_q(other), main=_q(best[1]) if best else None)


def log_sys_fire(eq, row, now_iso, d=None):
    """Called from systems.paper_fill right after a fill is saved. Never raises."""
    try:
        now = _ts(now_iso)
        start = _ts(row['start_utc'])
        pin = pinnacle_quotes(eq, row['market'], row.get('line'), row['side'], now_iso, row.get('participant'))
        rec = dict(kind='sys', mark='fire', fill_id=row['fill_id'], tag=(row.get('rule_tag') or '').replace('paper:', ''), event_id=row.get('event_id'),
                   market=row['market'], line=row.get('line'), side=row['side'], at=now_iso, start=row['start_utc'],
                   min_to_start=round((start - now).total_seconds() / 60, 1), fill_venue=row.get('venue'), fill_implied=row.get('implied'), pinnacle=pin)
        return _append('sys', now, [rec], d)
    except Exception as e:
        warn('log_sys_fire', e); return 0


def log_sys_t60(conn, fired, now, d=None):
    """Called from late_pass on the soon database. One 't60' row per live system fire, the first run with 40-65 minutes left. Never raises."""
    try:
        from sharp import fair as F
        ev_start = {}
        for ev, sp, st, away, home in conn.execute("SELECT event_id, sport, start_utc, away, home FROM events").fetchall():
            try: m = (_ts(st) - now).total_seconds() / 60
            except Exception: continue
            if T60_WINDOW[0] <= m <= T60_WINDOW[1]: ev_start[str(ev)] = (st, m, away, home)
        if not ev_start: return 0
        todo = [(k, f) for k, f in (fired or {}).items() if isinstance(f, dict) and f.get('fill_id') and not f.get('void') and str(k).split(':')[0] in ev_start]
        if not todo: return 0
        seen = _done('sys', now, lambda r: (r['fill_id'], r['mark']), d)
        out, EQ = [], {}
        now_iso = _iso(now)
        for k, f in todo:
            if (f['fill_id'], 't60') in seen: continue
            ev = str(k).split(':')[0]; st, m, away, home = ev_start[ev]
            try:
                eq = EQ.get(ev) or EQ.setdefault(ev, F.EventQuotes(conn, ev))
                part = None if f['market'].endswith('total') else (home if f['side'] == 'home' else away if f['side'] == 'away' else None)
                pin = pinnacle_quotes(eq, f['market'], f.get('line'), f['side'], now_iso, part)
            except Exception as e:
                warn('t60 quotes', e); pin = None
            out.append(dict(kind='sys', mark='t60', fill_id=f['fill_id'], tag=f.get('tag'), event_id=ev, market=f.get('market'), line=f.get('line'),
                            side=f.get('side'), at=now_iso, start=st, min_to_start=round(m, 1), fire_at=f.get('ts'), pinnacle=pin))
        return _append('sys', now, out, d)
    except Exception as e:
        warn('log_sys_t60', e); return 0
