#!/usr/bin/env python3
"""Edge recheck for open prop rows (Sean 12/23 7:21 PM: "we need rechecks like 3x on each in that final hour"; 7:22-7:25 PM: every scan
pass in the final hour, stop 10 min before the start, bet and unbet rows alike, "Pinnacle no longer lists it" is its own state).

Before this, every prop lane checked its bar (EV vs Pinnacle's fair) only on the FIRST flag; later scans skipped the row (`key in seen`),
and the placers only compared the exchange price with the flagged book price. Now every scan pass (props_loop, every 2-4 min) re-scores
each open row of the live prop lanes from the odds that pass ALREADY fetched (no extra Odds API call, 0 credits), with exactly the rule
that row was flagged under, and stamps the row:

  row['recheck']       the latest verdict: t, at (ET clock), mb (minutes before the start), state, ok, why, fair, book, price, ev
  row['rechecks']      short history (first recheck, each T-45 / T-30 / T-15 bucket, every state change, else one per 10 min)
  row['recheck_text']  plain words for the board: "Edge rechecked 7:15 / 7:30 / 7:45: still 3.1% / 2.4% / gone"

States: pass (bar passes, placeable) | gone (bar fails: 'edge gone (recheck HH:MM)', not placeable) | pin_off (Pinnacle no longer lists
the line) | stale (Pinnacle's quote too old for the lane's freshness rule) | no_price (no FD / Caesars / DK price at the line). The last
three cannot judge the bar, so they KEEP the previous verdict (ok) and say so; a row with no previous verdict fails closed.
A row that fails and later passes is placeable again. A row placed before its edge went away stays placed (nothing here cancels or
sells); it is only stamped. Rechecks stop at STOP_MIN before the start, and the placement gate refuses prop orders inside it.

Lane rules (copied, not re-invented; see each function):
  main props_live rows (NHL saves / SOG, NBA threes gap)  EV 2%+ on Pinnacle's proportional fair at the row's line, best FD / Caesars /
       DK under, sharp.fairprice.check ok (Pinnacle <= 5 min old, positive EV on the strict fair); threes also 4%+ on the strict fair.
  props_paper_lanes rows (NHL assists)  EV 4%+ (the lane's ev_min) on the proportional fair at the row's line and side, fresh Pinnacle,
       strict-fair EV > 0, and (re-promoted lane) 4%+ on Pinnacle's Shin fair.
  props_paper_1217 pilot rows (dog-B2B threes, rebounds)  the flag rule of the lane's mode ('gap': EV 2%+; 'main': the row's line is still
       Pinnacle's main line), Pinnacle <= 10 min old, then props_paper_1217.rule_now on the current prices (-500 floor, trim, 3-book rule).
  Tags stamped once at flag time (underdog, back-to-back, position) are not re-read.

Research hook (paper only, no decision uses it; closing-line value is never a bet rule): every recheck is appended to
data/state/props_recheck.jsonl so 'edge gone before the start' can later be tested against results."""
import datetime as dt, json, os

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
LOG = os.path.join(ROOT, 'data', 'state', 'props_recheck.jsonl')
STOP_MIN = 10                 # Sean 12/23: stop rechecking / placing a game 10 min before its start
CHECKPOINTS = (45, 30, 15)    # minutes before the start: the history always keeps the first recheck inside each of these buckets
HIST_GAP_MIN = 10
HIST_MAX = 16
CARRY = ('pin_off', 'stale', 'no_price')
STATE_WORDS = {'pin_off': 'Pinnacle pulled the line', 'stale': 'Pinnacle quote stale', 'no_price': 'no US book price'}
BOOKS = {'fanduel': 'FD', 'williamhill_us': 'Caesars', 'draftkings': 'DK'}
PENDING = []                  # entries logged this pass (flush() appends them to LOG)


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def _ts(s): return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))


def et_clock(t):
    """'7:45' (ET, 12-hour, no am/pm: these are always inside a game's final hour)."""
    try:
        from zoneinfo import ZoneInfo
        x = t.astimezone(ZoneInfo('America/New_York'))
    except Exception:
        x = t - dt.timedelta(hours=5)
    return f"{x.hour % 12 or 12}:{x.minute:02d}"


def mins_before(row, now):
    try: return round((_ts(row['start']) - now).total_seconds() / 60, 1)
    except Exception: return None


def due(row, now, flagged_now=None):
    """True when this row should be rechecked this pass: open, more than STOP_MIN before the start, not flagged in this very pass."""
    if row.get('won') is not None: return False
    if flagged_now and row.get('flagged') == flagged_now: return False
    mb = mins_before(row, now)
    return mb is not None and mb > STOP_MIN


def _entry(now, row, state, why=None, fair=None, book=None, price=None, ev=None, kind='recheck', **extra):
    e = dict(t=iso(now), at=et_clock(now), mb=mins_before(row, now), kind=kind, state=state, ok=state == 'pass', why=why)
    for k, v in (('fair', fair), ('book', book), ('price', price), ('ev', ev)):
        if v is not None: e[k] = round(v, 4) if k == 'fair' else v
    e.update({k: v for k, v in extra.items() if v is not None})
    return e


def flag_entry(row, now):
    """The flag itself is the first verdict (it passed the lane bar to be flagged)."""
    return _entry(now, row, 'pass', fair=row.get('fair'), book=row.get('book'), price=row.get('price'), ev=row.get('ev'), kind='flag',
                  ev_strict=row.get('ev_strict'))


def stamp_flag(row, now):
    """Stamp a newly flagged row (never raises: an unstamped row is simply not placeable, fail closed)."""
    try:
        e = flag_entry(row, now)
        row['recheck'] = e; row['rechecks'] = [e]; row['recheck_text'] = text(row)
    except Exception as ex:
        print(f"[props_recheck] flag stamp failed for {row.get('key')}: {ex!r}")


def apply(row, e):
    """Record entry e on row (carry states keep the previous verdict). Returns e. Mutates row."""
    prev = row.get('recheck') if isinstance(row.get('recheck'), dict) else None
    if e['state'] in CARRY:
        pok = prev.get('ok') if prev else None
        e['ok'] = pok if isinstance(pok, bool) else False
        e['kept'] = (f"kept {'pass' if pok else 'edge gone'} from {prev.get('at')}" if isinstance(pok, bool)
                     else 'no earlier verdict (fail closed)')
    row['recheck'] = e
    H = row.get('rechecks') if isinstance(row.get('rechecks'), list) else []
    last = H[-1] if H else None
    keep = last is None or last.get('kind') == 'flag' or last.get('state') != e['state'] or last.get('ok') != e['ok']   # first recheck always kept
    if not keep and e.get('mb') is not None:
        for cp in CHECKPOINTS:
            if e['mb'] <= cp and not any(isinstance(h.get('mb'), (int, float)) and h.get('kind') == 'recheck' and h['mb'] <= cp
                                         and h['mb'] > cp - 15 for h in H):
                keep = True; break
    if not keep and last is not None:
        try: keep = (_ts(e['t']) - _ts(last['t'])).total_seconds() / 60 >= HIST_GAP_MIN
        except Exception: keep = True
    if keep:
        H = H + [e]
        if len(H) > HIST_MAX: H = H[:1] + H[-(HIST_MAX - 1):]
    row['rechecks'] = H
    row['recheck_text'] = text(row)
    PENDING.append(dict(logged=e['t'], key=row.get('key'), lane=row.get('lane') or _main_lane(row), sport=row.get('sport'), start=row.get('start'),
                        game=row.get('game'), player=row.get('player'), market=row.get('market'), line=row.get('line'), side=row.get('side') or 'under',
                        flag_price=row.get('price'), flag_book=row.get('book'), flag_ev=row.get('ev'), **{k: v for k, v in e.items() if k != 't'}))
    return e


def _word(h):
    if h.get('kind') == 'flag': return f"flagged {h['ev']:+.1f}%" if isinstance(h.get('ev'), (int, float)) else 'flagged'
    if h.get('state') == 'pass': return f"still {h['ev']:.1f}%" if isinstance(h.get('ev'), (int, float)) else 'still passes'
    if h.get('state') == 'gone': return 'gone'
    return f"{STATE_WORDS.get(h.get('state'), h.get('state'))} (kept {'pass' if h.get('ok') else 'gone'})"


def text(row):
    """'Edge rechecked 7:15 / 7:30 / 7:45: still 3.1% / 2.4% / gone' (+ the reason for the latest, when it is not a pass)."""
    H = [h for h in (row.get('rechecks') or []) if isinstance(h, dict) and h.get('kind') == 'recheck']
    L = row.get('recheck') if isinstance(row.get('recheck'), dict) else None
    if L and L.get('kind') == 'recheck' and (not H or H[-1].get('t') != L.get('t')): H = H + [L]
    if not H: return 'Edge not rechecked yet (flag-time check only)'
    H = H[-4:]
    W = [_word(h) for h in H]
    for i in range(1, len(H)):       # 'still 3.1% / 2.4% / gone': 'still' only on the first of a run of passes
        if H[i].get('state') == 'pass' and H[i - 1].get('state') == 'pass' and W[i].startswith('still ') and W[i][6:7].isdigit(): W[i] = W[i][6:]
    s = f"Edge rechecked {' / '.join(str(h.get('at')) for h in H)}: {' / '.join(W)}"
    if L and L.get('state') != 'pass' and L.get('why'): s += f" ({L['why']})"
    return s


def verdict(row):
    """(ok, why) from the row's latest recheck. Missing / unreadable -> (False, ...) (fail closed)."""
    r = row.get('recheck') if isinstance(row, dict) else None
    if not isinstance(r, dict) or not isinstance(r.get('ok'), bool):
        return False, 'edge recheck verdict unreadable (fail closed)'
    if r['ok'] is False:
        return False, f"edge gone (recheck {r.get('at')})" + (f": {r['why']}" if r.get('why') else '')
    return True, f"edge {'checked at the flag' if r.get('kind') == 'flag' else 'rechecked ' + str(r.get('at'))}" + (
        f" ({STATE_WORDS.get(r['state'])}: last verdict kept)" if r.get('state') in CARRY else '')


def _main_lane(r):
    if r.get('sport') == 'nba' and r.get('market') == 'player_threes': return 'nba_threes_under_gap'
    if r.get('sport') == 'nhl':
        from sharp.lane_tiers import PROPS_SPLIT
        return PROPS_SPLIT.get(r.get('market'), 'nhl_prop_under_gap')
    return f"{r.get('sport')}_prop_under_gap"


# ---- main props_live rows: Q = (market, player, line) -> book -> {'over', 'under', 'ts'} (props_live's own Q for the event)
def eval_main(row, Q, now, ev_min=0.02, threes_strict=4):
    from sharp.fairprice import check as fair_check
    B = Q.get((row['market'], row['player'], row['line'])) or {}
    P = B.get('pinnacle') or {}
    if 'over' not in P or 'under' not in P:
        return _entry(now, row, 'pin_off', why=f"Pinnacle no longer lists {row['player']} under {row['line']}")
    fu = (1 / P['under']) / (1 / P['over'] + 1 / P['under'])
    best = max(((bk, v['under']) for bk, v in B.items() if bk in BOOKS and 'under' in v), key=lambda x: x[1], default=None)
    if not best:
        return _entry(now, row, 'no_price', why=f"no FD / Caesars / DK under {row['line']}", fair=fu)
    bv = B[best[0]]; ev = fu * best[1] - 1
    fc = fair_check(P['under'], P['over'], best[1], bv.get('under'), bv.get('over'), P.get('ts'), bv.get('ts'), now, max_age=5)
    kw = dict(fair=fu, book=BOOKS[best[0]], price=best[1], ev=round(100 * ev, 1), ev_strict=fc['ev_strict'])
    if not fc['fresh']: return _entry(now, row, 'stale', why=fc['stale_why'], **kw)
    if ev < ev_min: return _entry(now, row, 'gone', why=f"EV {100 * ev:.1f}% below {100 * ev_min:g}%", **kw)
    if not fc['ok']: return _entry(now, row, 'gone', why=f"no edge on the strict Pinnacle fair ({fc['ev_strict']}%)", **kw)
    if row['market'] == 'player_threes' and fc['ev_strict'] < threes_strict:
        return _entry(now, row, 'gone', why=f"strict-fair EV {fc['ev_strict']}% below {threes_strict}% (threes)", **kw)
    return _entry(now, row, 'pass', **kw)


def recheck_main(rows, QM, now, flagged_now, ev_min=0.02):
    """props_live main rows: QM = odds_id -> Q fetched this pass. Rechecks every due row whose game was fetched. Returns count."""
    n = 0
    for r in rows:
        if r.get('rule') in ('outlier book', 'anytime td') or r.get('odds_id') not in QM or not due(r, now, flagged_now): continue
        try: apply(r, eval_main(r, QM[r['odds_id']], now, ev_min=ev_min))
        except Exception as ex: print(f"[props_recheck] main recheck failed for {r.get('key')}: {ex!r}")
        else: n += 1
    return n


# ---- props_paper_lanes rows (NHL assists): Q = props_paper_lanes.quotes(d), same shape as the main Q
def eval_lanes(row, Q, now):
    from sharp.fairprice import check as fair_check
    from sharp import props_paper_lanes as PPL
    from sharp.lane_tiers import RELIVE_1217, ASSISTS_SHIN_EV_MIN
    R = PPL.RULES[row['lane']]; side = row['side']; other = 'under' if side == 'over' else 'over'
    B = Q.get((row['market'], row['player'], row['line'])) or {}
    P = B.get('pinnacle') or {}
    if 'over' not in P or 'under' not in P:
        return _entry(now, row, 'pin_off', why=f"Pinnacle no longer lists {row['player']} {side} {row['line']}")
    fo = (1 / P['over']) / (1 / P['over'] + 1 / P['under']); f = fo if side == 'over' else 1 - fo
    best = max(((bk, v[side]) for bk, v in B.items() if bk in BOOKS and side in v), key=lambda x: x[1], default=None)
    if not best: return _entry(now, row, 'no_price', why=f"no FD / Caesars / DK {side} {row['line']}", fair=f)
    bv = B[best[0]]; ev = f * best[1] - 1
    fc = fair_check(P[side], P[other], best[1], bv.get(side), bv.get(other), P.get('ts'), bv.get('ts'), now, max_age=5)
    se = PPL.shin_ev(dict(row, pin_over=P['over'], pin_under=P['under'], price=best[1]))
    kw = dict(fair=f, book=BOOKS[best[0]], price=best[1], ev=round(100 * ev, 1), ev_strict=fc['ev_strict'],
              ev_shin=None if se is None else round(100 * se, 1))
    if not fc['fresh']: return _entry(now, row, 'stale', why=fc['stale_why'], **kw)
    if ev < R['ev_min']: return _entry(now, row, 'gone', why=f"EV {100 * ev:.1f}% below {100 * R['ev_min']:g}%", **kw)
    if not fc['ev_strict'] > 0: return _entry(now, row, 'gone', why=f"no edge on the strict Pinnacle fair ({fc['ev_strict']}%)", **kw)
    if row['lane'] in RELIVE_1217 and (row.get('start') or '') >= RELIVE_1217[row['lane']]:
        if se is None or not se >= ASSISTS_SHIN_EV_MIN:
            return _entry(now, row, 'gone', why=f"Shin EV {'unreadable' if se is None else f'{100 * se:.1f}%'} below {100 * ASSISTS_SHIN_EV_MIN:g}%", **kw)
    return _entry(now, row, 'pass', **kw)


def recheck_lanes(rows, d, now, live_lanes=None):
    """props_paper_lanes rows of event d (one Odds API response). Only rows of live lanes. Returns count."""
    from sharp import props_paper_lanes as PPL
    if not d: return 0
    if live_lanes is None:
        from sharp.lane_tiers import LIVE_LANES as live_lanes
    Q = PPL.quotes(d); n = 0
    for r in rows:
        if r.get('odds_id') != d.get('id') or r.get('lane') not in live_lanes or r.get('lane') not in PPL.RULES or not due(r, now, iso(now)): continue
        try: apply(r, eval_lanes(r, Q, now))
        except Exception as ex: print(f"[props_recheck] lanes recheck failed for {r.get('key')}: {ex!r}")
        else: n += 1
    return n


# ---- props_paper_1217 pilot rows: Q = props_paper_1217.quotes(d): (market, player) -> book -> {(side, line): price, 'ts', 'bad'}
def eval_1217(row, Q, now):
    from sharp import props_paper_1217 as P17
    R = P17.LANES[row['lane']]; books = R.get('books', P17.BOOKS); side, ln = row['side'], row['line']
    BB = Q.get((row['market'], row['player'])) or {}
    P = BB.get('pinnacle') or {}
    if P.get('bad'): return _entry(now, row, 'pin_off', why='Pinnacle quote unreadable for this player')
    if ('over', ln) not in P or ('under', ln) not in P:
        return _entry(now, row, 'pin_off', why=f"Pinnacle no longer lists {row['player']} {side} {ln}")
    fo = (1 / P[('over', ln)]) / (1 / P[('over', ln)] + 1 / P[('under', ln)]); f = fo if side == 'over' else 1 - fo
    best = max(((bk, B[(side, ln)]) for bk, B in BB.items() if bk in books and (side, ln) in B), key=lambda x: x[1], default=None)
    if not best: return _entry(now, row, 'no_price', why=f"no {' / '.join(books.values())} {side} {ln}", fair=f)
    ev = f * best[1] - 1; age = P17.age_min(P.get('ts'), now)
    kw = dict(fair=f, book=books[best[0]], price=best[1], ev=round(100 * ev, 1), pin_age_min=age)
    if age is None or age > P17.PIN_MAX_AGE_MIN:
        return _entry(now, row, 'stale', why=f"Pinnacle quote {age} min old (needs <= {P17.PIN_MAX_AGE_MIN})", **kw)
    if R['mode'] == 'gap' and ev < 0.02:
        return _entry(now, row, 'gone', why=f"EV {100 * ev:.1f}% below 2%", **kw)
    if R['mode'] == 'main':
        m = P17.pin_main(P)
        if not m or m[0] != ln: return _entry(now, row, 'gone', why=f"Pinnacle's main line is now {m[0] if m else 'none'} (row is at {ln})", **kw)
    cur = dict(row, price=best[1], book=books[best[0]], pin_age_min=age,
               book_prices={books[bk]: B[(side, ln)] for bk, B in BB.items() if bk in books and (side, ln) in B})
    if row['lane'] in P17.PGAP_LANES:
        try: cur['pgap'] = P17.pgap_stamp(BB, P, ln, best[0], best[1], f, books, side=side)
        except Exception: pass
    ok, why = P17.rule_now(cur)
    if not ok: return _entry(now, row, 'gone', why=why, **kw)
    return _entry(now, row, 'pass', **kw)


def recheck_1217(rows, d, now):
    """props_paper_1217 rows of event d in the pilot lanes (live-candidate rows; placed or not). Returns count."""
    from sharp import props_paper_1217 as P17
    from sharp.lane_tiers import PILOT_1217
    if not d: return 0
    Q = P17.quotes(d); n = 0
    for r in rows:
        if r.get('odds_id') != d.get('id') or r.get('lane') not in PILOT_1217 or r.get('lane') not in P17.LANES or not due(r, now, iso(now)): continue
        try: apply(r, eval_1217(r, Q, now))
        except Exception as ex: print(f"[props_recheck] pilot recheck failed for {r.get('key')}: {ex!r}")
        else: n += 1
    return n


def flush(path=LOG):
    """Append this pass's rechecks to the research log (paper only). Never raises."""
    global PENDING
    if not PENDING: return 0
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'a') as f:
            for e in PENDING: f.write(json.dumps(e) + '\n')
        n = len(PENDING); PENDING = []
        return n
    except Exception as ex:
        print(f'[props_recheck] research log write failed: {ex!r}')
        return 0
