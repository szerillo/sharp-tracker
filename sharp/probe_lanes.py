#!/usr/bin/env python3
"""Small NBA test lanes (Dec 29 2026). Top-down: judged on return at the price really paid, with a range. No closing-line measure anywhere here.

  nba_fade_momentum   the OTHER side of every nba_momentum flag (sharp/systems.py late_rules: a Novig or Kalshi two-sided mid moved 3c+
                      in six hours, the rule bets with the move inside 90 minutes of tip). Other side: moneyline = the other team;
                      spread = the other team at minus the flag's line; total = same line, the other of over / under.
                      Reference price = 1 - the momentum fill's price + 1 cent (what the Dec 29 study priced the fade at), row price =
                      that plus the exchange fee. Price limit: reference + 3 cents BEFORE the fee (cap_raw).
  nba_kalshi_follow   WITH an NBA Kalshi move (sharp/flow_live.py kalshi_moves: the busiest Kalshi market's two-sided mid moved 4+ points
                      since its first tight price). Row price = that side's Kalshi ask plus Kalshi's taker fee. Price limit: that
                      after-fee price or better on any exchange (cap_fee_incl).
                      PAPER: its board call stays 'paper' and nothing places it. The row is logged from the move as it stands 20 to 75
                      minutes before tip (what the +4.0% on 587 measured).

Each lane keeps its own append-only log (data/state/probe_lanes.jsonl, merge=rowlog), one entry per game + market, the FIRST entry kept
and never rewritten: side, line and price are frozen when logged. bet_log reads it every build and grades the rows from final scores.

On the board the rows are paper rows in every existing rule (cat 'paper P': never a system against anything, never in the record, no
alert, no ping). A fade row has its own call, board_status 'probe'; the follow lane stays 'paper'. Their record
(out['probe_lanes']) counts from the first row logged here, never the backtest.
Nothing in this file knows what was really bet, at what price or for how much: that stays on the Mac (sharp/private_guard.py)."""
import os, re, json, datetime as dt
from sharp import constants as C

FADE, KMOVE, UNDER = 'nba_fade_momentum', 'nba_kalshi_follow', 'nba_unders_bol'      # UNDER: rows come from sharp/nba_unders.py, its own log
ID = {FADE: 'pbf:', KMOVE: 'pbk:', UNDER: 'pbu:'}
LANES = (FADE, KMOVE, UNDER)
LABEL = {FADE: 'NBA momentum fade (test)', KMOVE: 'NBA Kalshi move follow (paper)', UNDER: 'NBA unders v BetOnline (test)'}
LIVE = (FADE, UNDER)                # the lanes with the board call 'probe'. Nothing about money is written here (sharp/private_guard.py)
STATUS = 'probe'
STATUS_WHY = 'test lane: a flag of the rule, tracked from its first flag; not a recommendation'
LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'state', 'probe_lanes.jsonl')
KMOVE_ENTRY = 'late'          # None = no Kalshi-follow rows | 'first' = the first build that sees the move | 'late' (Kirk, Dec 29)
FADE_SNAP_S = 45 * 60         # a momentum flag older than this when a build first sees it is not logged (stale price)
KMOVE_SNAP_S = 60 * 60        # 'first': the move was first seen within this long
KMOVE_LATE_MIN = (20, 75)     # 'late': minutes before tip
MAX_QUOTE_AGE_S = 20 * 60     # the Kalshi quote behind a follow row is at most this old (same as sharp/kalshi_fade.py)
FADE_SPREAD = 0.01            # the study's assumed half-spread on the other side
FADE_SLACK = 0.03             # bet-to: reference + up to 3 cents before the fee (research/process/betting_plan_1229, section 3)
MIN_P, MAX_P = 0.02, 0.98
SIDES = {'ml': ('home', 'away'), 'spread': ('home', 'away'), 'total': ('over', 'under')}
OTH = {'home': 'away', 'away': 'home', 'over': 'under', 'under': 'over'}
NOTE = {FADE: 'Study Dec 29 (this season, 206 flags, at the other side plus 1 cent plus the fee): +19.7%, range +5.2% to +34.2%; found by '
              'looking, inside what luck gives the best of this many rules. A small test, read again at 100 bets.',
        KMOVE: 'Study Dec 29 (this season, 587 flags, at the Kalshi ask plus the fee): +4.0%, range -4.3% to +12.7%. The weakest of them: '
               'on paper, read again at 100 flags.'}


def _ts(s):
    try: return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except Exception: return None


def _iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def _start(s):
    t = _ts(s)
    return _iso(t) if t else s


def _num(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def is_probe(b):
    return isinstance(b, dict) and (b.get('rule') in LANES or str(b.get('id') or '').startswith(tuple(ID.values())))


def key(lane, ev, market): return f"{ID[lane]}{ev}:{market}"


def other_side(market, side, line):
    """(side, line) of the other side of a flag, or None when the flag is not one this lane knows."""
    if market not in SIDES or side not in SIDES[market]: return None
    ln = _num(line)
    if market == 'ml': return OTH[side], None
    if ln is None: return None
    return OTH[side], (-ln if market == 'spread' else ln)


def bet_text(side, market, line, away=None, home=None):
    who = {'home': home, 'away': away}.get(side) or side.title()
    if market == 'total': return f"{side.title()} {line:g}"
    if market == 'spread': return f"{who} {line:+g}"
    return f"{who} moneyline"


def _teams(game):
    m = re.match(r'^\s*(.+?)\s*@\s*(.+?)\s*$', str(game or ''))
    return (m.group(1), m.group(2)) if m else (None, None)


def fade_candidates(bets, now, logged=()):
    """New fade entries for this build. Pure. bets = bet_log rows; one per game + market, the first flag kept."""
    seen = set(logged); out = []
    for b in sorted(bets, key=lambda b: str(b.get('flagged') or '')):
        if b.get('rule') != 'nba_momentum' or str(b.get('sport') or '').lower() != 'nba' or is_probe(b): continue
        if b.get('won') is not None or b.get('excluded') or b.get('lapsed'): continue
        fl, st, p = _ts(b.get('flagged')), _ts(b.get('start')), _num(b.get('price'))
        if not fl or not st or st <= now or not (0 <= (now - fl).total_seconds() <= FADE_SNAP_S): continue
        if p is None or not MIN_P <= p <= MAX_P or b.get('venue') not in ('Novig', 'Kalshi'): continue
        o = other_side(b.get('market'), b.get('side'), b.get('line'))
        if not o: continue
        k = key(FADE, b.get('event_id'), b['market'])
        if k in seen: continue
        ref = round(min(0.999, 1 - p + FADE_SPREAD), 4)
        if not MIN_P <= ref <= MAX_P: continue
        seen.add(k)
        fee = C.exch_fee(b['venue'], ref, _iso(now), board=False)
        out.append(dict(key=k, lane=FADE, logged=_iso(now), event_id=str(b.get('event_id')), sport='nba', game=b.get('game') or '',
                        start=_start(b.get('start')), market=b['market'], side=o[0], line=o[1], venue=b['venue'], ref_price=ref,
                        fee=round(fee, 4), price=round(ref + fee, 4), cap_raw=round(ref + FADE_SLACK, 4), of_id=b.get('id'),
                        of_side=b.get('side'), of_line=b.get('line'), of_price=p, of_flagged=b.get('flagged')))
    return out


def kmove_candidates(bets, moves, now, logged=(), entry=None):
    """New Kalshi-follow entries for this build. Pure. moves = flow_live.json 'moves'. entry None -> nothing."""
    entry = KMOVE_ENTRY if entry is None else entry
    if entry not in ('first', 'late'): return []
    seen = set(logged); out = []
    first = {(str(b.get('event_id')), b.get('market')): (b.get('side'), _ts(b.get('flagged'))) for b in bets
             if b.get('rule') == 'Kalshi move' and b.get('cat') == 'watch' and str(b.get('sport') or '').lower() == 'nba'}
    for m in sorted(moves or [], key=lambda m: str(m.get('start') or '')):
        if str(m.get('sport') or '').lower() != 'nba' or m.get('market') not in SIDES or m.get('side') not in SIDES[m['market']]: continue
        st, qt, ask = _ts(m.get('start')), _ts(m.get('now_ts')), _num(m.get('ask'))
        if not st or st <= now or not qt or ask is None: continue
        ask = ask / 100.0
        if not MIN_P <= ask <= MAX_P or not (0 <= (now - qt).total_seconds() <= MAX_QUOTE_AGE_S): continue
        ln = _num(m.get('line'))
        if m['market'] != 'ml' and ln is None: continue
        mins = (st - now).total_seconds() / 60
        if entry == 'late':
            if not KMOVE_LATE_MIN[0] <= mins <= KMOVE_LATE_MIN[1]: continue
        else:
            w = first.get((str(m.get('event_id')), m['market']))       # the board's own first-seen time, on this side
            if not w or w[0] != m['side'] or not w[1] or not (0 <= (now - w[1]).total_seconds() <= KMOVE_SNAP_S): continue
        k = key(KMOVE, m.get('event_id'), m['market'])
        if k in seen: continue
        seen.add(k)
        fee = C.exch_fee('Kalshi', ask, m.get('now_ts'), board=False)
        out.append(dict(key=k, lane=KMOVE, logged=_iso(now), event_id=str(m.get('event_id')), sport='nba',
                        game=f"{m.get('away')} @ {m.get('home')}", start=_start(m.get('start')), market=m['market'], side=m['side'],
                        line=(None if m['market'] == 'ml' else ln), venue='Kalshi', ref_price=round(ask, 4), fee=round(fee, 4),
                        price=round(ask + fee, 4), cap_fee_incl=round(ask + fee, 4), ticker=m.get('ticker'), quote_ts=m.get('now_ts'),
                        move=m.get('move'), kalshi_open=m.get('open'), kalshi_now=m.get('now'), entry=entry, mins_to_start=round(mins)))
    return out


def load(path=LOG):
    """Log entries, the first per key."""
    out, seen = [], set()
    if not os.path.exists(path): return out
    for l in open(path):
        try: p = json.loads(l)
        except Exception: continue
        k = p.get('key') if isinstance(p, dict) else None
        if not k or k in seen or not str(k).startswith((ID[FADE], ID[KMOVE])) or p.get('lane') not in (FADE, KMOVE): continue
        seen.add(k); out.append(p)
    return out


def log_new(bets, moves, now, path=LOG):
    """Append this build's new entries (unless PROBE_LANES_WRITE=0). Returns them. Never raises."""
    try:
        have = {p['key'] for p in load(path)}
        new = fade_candidates(bets, now, have) + kmove_candidates(bets, moves, now, have)
        if new and os.environ.get('PROBE_LANES_WRITE', '1') != '0':
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'a') as f:
                for p in new: f.write(json.dumps(p, separators=(',', ':')) + '\n')
        return new
    except Exception as e:
        print(f'[probe_lanes] log skipped: {type(e).__name__}: {e}')
        return []


def bet_row(p):
    lane = p['lane']; a, h = _teams(p.get('game'))
    r = dict(id=p['key'], src='paper', cat='paper P', rule=lane, sport='nba', event_id=str(p['event_id']), game=p.get('game') or '',
             start=p.get('start'), market=p['market'], side=p['side'], line=p.get('line'), flagged=p.get('logged'), venue=p.get('venue'),
             price=p.get('price'), won=None, bet=bet_text(p['side'], p['market'], p.get('line'), a, h) + f" ({LABEL[lane]})",
             probe=lane in LIVE, probe_lane=lane, probe_label='test' if lane in LIVE else 'paper', probe_ref=p.get('ref_price'), lane_note=NOTE[lane], paper_only=lane not in LIVE)
    if lane == FADE: r.update(cap_raw=p.get('cap_raw'), fade_of=p.get('of_id'), fade_of_price=p.get('of_price'))
    else: r.update(cap_fee_incl=p.get('cap_fee_incl'), kalshi_ticker=p.get('ticker'), kalshi_quote_ts=p.get('quote_ts'), kalshi_move=p.get('move'),
                   kalshi_entry=p.get('entry'))
    return r


def bet_rows(entries):
    out = []
    for p in entries or []:
        if p.get('lane') not in LANES or not p.get('key') or not p.get('event_id'): continue
        if p.get('market') not in SIDES or p.get('side') not in SIDES[p['market']]: continue
        if not isinstance(p.get('price'), (int, float)) or not MIN_P <= p['price'] < 1: continue
        if p['market'] != 'ml' and _num(p.get('line')) is None: continue
        out.append(bet_row(p))
    return out


def stamp_status(bets):
    """After bet_log.board_status(): a row of a live test lane the board calls 'paper' gets the lane's own call. Dropped / excluded rows keep theirs."""
    n = 0
    for b in bets:
        if is_probe(b) and b.get('rule') in LIVE and b.get('board_status') == 'paper':
            b['board_status'], b['board_why'] = STATUS, STATUS_WHY; n += 1
    return n


def summary(bets, units_fn):
    """The two lanes' own record, from the first row logged under this rule (never the backtest). Flat 1 unit at the row price."""
    out = {}
    for lane in LANES:
        L = [b for b in bets if b.get('rule') == lane and str(b.get('id') or '').startswith(ID[lane]) and not b.get('excluded')]
        G = [b for b in L if b.get('won') is not None]
        out[lane] = dict(label=LABEL[lane], n=len(L), graded=len(G), w=sum(1 for b in G if b['won'] == 1),
                         l=sum(1 for b in G if b['won'] == 0), p=sum(1 for b in G if b['won'] == 0.5),
                         units_1u=round(sum(units_fn(b['price'], b['won'], 1.0) or 0 for b in G), 2),
                         first=min((b.get('flagged') for b in L if b.get('flagged')), default=None),
                         counts_from='the first flag logged under this rule (not the backtest)',
                         **({'entry': KMOVE_ENTRY or 'not chosen: no rows yet'} if lane == KMOVE else {}))
    return out
