#!/usr/bin/env python3
"""Kalshi fade, PAPER lane (Sean 12/19: "Paper the fade - a system that bets the Kalshi moves against. Backtest it, then continue to
paper track it going forward").

When a tracked game row (system / curve / paper rule / sharp flag / watch signal; full-game or 1H/1Q/1P moneyline, spread or total;
never a player prop, team total or 3rd-period line) gets 'Kalshi move against' (bet_log ctx kalshi_move == 'against', the flag
block_check SCRATCHes on), this lane logs the OTHER side: the side Kalshi moved toward, on the Kalshi market that moved (flow_live.json
'moves': a 4+ point mid move since the first tight two-sided price), at that side's real Kalshi ask at detection PLUS the Kalshi taker
fee (price), with the raw ask, quote time, move size and the row it fades. One row per game + Kalshi market + side, first flag kept.
bet_log grades it from final scores like every other game row.

Store: data/state/kalshi_fade_paper.jsonl, append-only (merge=rowlog in .gitattributes: two jobs appending never drop a row).
bet_log reads it every build; the jobs that commit data/state (signals.yml list, tracker.yml) commit it; board.yml only reads it
(KALSHI_FADE_WRITE=0) because it resets to main before committing.

PAPER ONLY. Never in lane_tiers.LIVE_LANES (subtracted there), never in the record, size 0 in bet_log, no alert, no Action entry,
no order anywhere: this module only appends JSON lines to its own log. Making it real money takes Sean's word plus moving it into
LIVE_LANES and wiring a placer; nothing here does that.

Backtest (workspace research/process/KALSHI_FADE_2026-12-19.md; real Kalshi quotes rebuilt from the tracker's git tick history,
Nov 4 - Dec 18, taker fee in): 617 fades 349-268 +2.3% (z 0.6); older 70% +0.9%, newest 30% +5.6% (186) but -0.1% when entered at
the flag check (the holdout plus is 16 late entries); price against the Kalshi close -0.8c. Priced in; no proven edge."""
import os, re, json, datetime as dt
from sharp import constants as C

LANE = 'kalshi_fade'
ID_PREFIX = 'kfd:'
LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'state', 'kalshi_fade_paper.jsonl')
SNAP_S = 3600          # bet_log snaps a row's ctx in its first build within an hour of the flag; the backtest matched it
MIN_P, MAX_P = 0.02, 0.98
MAX_QUOTE_AGE_S = 20 * 60   # review fix: the newest tight Kalshi quote must be <= 20 min old at logging (flow_live allows 2 h)
BACKTEST_NOTE = ('Backtest Nov 4-Dec 18 at real Kalshi prices after the taker fee: 617 bets 349-268 +2.3% (z 0.6); older 70% +0.9%, '
                 'newest 30% +5.6% but -0.1% entered at the flag check; price vs Kalshi close -0.8c: priced in, no proven edge')
SIDES = {'ml': ('home', 'away'), 'spread': ('home', 'away'), 'total': ('over', 'under')}


def _ts(s):
    try: return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except Exception: return None


def _iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def _start(s):
    """Start time as the tracker writes it (seconds included): flow_live writes '2026-12-21T03:00Z'."""
    t = _ts(s)
    return _iso(t) if t else s


def is_prop(b):
    m = str(b.get('market') or '')
    return m.startswith(('prop_', 'player_')) or str(b.get('id') or '').startswith('pr:')


def base_market(market):
    """'ml' / 'spread' / 'total' for full-game and 1H/1Q/1P lines, else None. Team totals (tt_*) and 3rd-period lines are None: bet_log
    ctx() compares them with moneyline/spread moves, so their 'against' is always false (over/under never equals home/away)."""
    b = re.sub(r'^(1h|1q|1p)_', '', str(market or ''))
    return b if b in SIDES else None


def families(market):
    """The Kalshi markets bet_log.ctx() compares a row against, in its order (the LAST one with a move sets ctx.kalshi_move)."""
    b = base_market(market)
    return [] if b is None else ['total'] if b == 'total' else ['ml', 'spread']


def opposing_move(b, moves):
    """The flow_live move that made ctx say 'against' for row b, or None. Mirrors bet_log.ctx() (last market in families() wins) and
    checks the direction itself: the row's side and the move's side must be the same kind (home/away or over/under) and differ."""
    hit = None
    for mk in families(b.get('market')):
        for m in moves or []:
            if str(m.get('event_id')) == str(b.get('event_id')) and m.get('market') == mk: hit = m
    if hit is None: return None
    ok = SIDES[hit['market']]
    if b.get('side') not in ok or hit.get('side') not in ok or hit.get('side') == b.get('side'): return None
    return hit


def key(ev, market, side): return f"{ID_PREFIX}{ev}:{market}:{side}"


def _bet_text(side, market, line):
    if market == 'total': return f"{side.title()} {line}"
    if market == 'spread' and line is not None: return f"{side.title()} {line:+g}"
    return f"{side.title()} moneyline"


def candidates(bets, moves, now, logged=()):
    """New lane log entries for this build. Pure, no I/O. bets = bet_log rows after ctx; moves = flow_live.json 'moves'; now = aware
    UTC; logged = keys already held (dedupe: one per game + Kalshi market + side, the first flag wins)."""
    seen = set(logged); out = []
    for b in sorted(bets, key=lambda b: str(b.get('flagged') or '')):
        if b.get('rule') == LANE or str(b.get('id') or '').startswith(ID_PREFIX) or is_prop(b): continue
        if str(b.get('id') or '').startswith(('pbf:', 'pbk:')): continue      # 12/29: a test-lane row (sharp/probe_lanes.py) never starts a fade
        if str((b.get('ctx') or {}).get('kalshi_move', '')).lower() != 'against': continue
        fl, st = _ts(b.get('flagged')), _ts(b.get('start'))
        if not fl or not st or st <= now or not (0 <= (now - fl).total_seconds() <= SNAP_S): continue
        m = opposing_move(b, moves)
        if not m: continue
        k = key(m['event_id'], m['market'], m['side'])
        if k in seen: continue
        try: ask = float(m.get('ask')) / 100.0
        except (TypeError, ValueError): continue
        qt = _ts(m.get('now_ts'))
        if not (MIN_P <= ask <= MAX_P) or not qt or not (0 <= (now - qt).total_seconds() <= MAX_QUOTE_AGE_S): continue
        seen.add(k)
        fee = C.exch_fee('Kalshi', ask, m.get('now_ts'), board=False)
        out.append(dict(key=k, lane=LANE, logged=_iso(now), event_id=str(m['event_id']), sport=m.get('sport') or b.get('sport'),
                        game=b.get('game') or f"{m.get('away')} @ {m.get('home')}", start=_start(b.get('start') or m.get('start')),
                        market=m['market'], side=m['side'], line=m.get('line'), ticker=m.get('ticker'), ask=round(ask, 4), fee=round(fee, 4),
                        price=round(ask + fee, 4), quote_ts=m.get('now_ts'), quote_age_min=round((now - qt).total_seconds() / 60, 1),
                        move=m.get('move'), kalshi_open=m.get('open'), kalshi_now=m.get('now'), opp_id=b.get('id'), opp_src=b.get('src'),
                        opp_cat=b.get('cat'), opp_rule=b.get('rule'), opp_market=b.get('market'), opp_side=b.get('side'),
                        opp_flagged=b.get('flagged'), paper=True))
    return out


def load(path=LOG):
    """Log entries, first per key (a rebase can never make a duplicate count twice)."""
    out, seen = [], set()
    if not os.path.exists(path): return out
    for l in open(path):
        try: p = json.loads(l)
        except Exception: continue
        k = p.get('key') if isinstance(p, dict) else None
        if not k or k in seen or not str(k).startswith(ID_PREFIX): continue
        seen.add(k); out.append(p)
    return out


def log_new(bets, moves, now, path=LOG):
    """Append this build's new entries to the log (unless KALSHI_FADE_WRITE=0). Returns them. Never raises."""
    try:
        new = candidates(bets, moves, now, {p['key'] for p in load(path)})
        if new and os.environ.get('KALSHI_FADE_WRITE', '1') != '0':
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'a') as f:
                for p in new: f.write(json.dumps(p, separators=(',', ':')) + '\n')
        return new
    except Exception as e:
        print(f'[kalshi_fade] paper log skipped: {type(e).__name__}: {e}')
        return []


def bet_row(p):
    """bet_log row for one log entry: src 'paper', cat 'paper P', rule kalshi_fade; price = Kalshi ask + taker fee; won from the score."""
    return dict(id=p['key'], src='paper', cat='paper P', rule=LANE, sport=p.get('sport'), event_id=str(p['event_id']), game=p.get('game') or '',
                start=p.get('start'), market=p['market'], side=p['side'], line=p.get('line'), flagged=p.get('logged'), venue='Kalshi',
                price=p.get('price'), won=None, bet=f"{_bet_text(p['side'], p['market'], p.get('line'))} (fade: Kalshi moved {p.get('move')} pts against a {p.get('opp_src')} row)",
                fade_of=p.get('opp_id'), fade_src=p.get('opp_src'), fade_move=p.get('move'), fade_ask=p.get('ask'), fade_ticker=p.get('ticker'),
                fade_quote_ts=p.get('quote_ts'), lane_note=BACKTEST_NOTE, paper_only=True)


def bet_rows(entries):
    out = []
    for p in entries or []:
        if not p.get('key') or not p.get('event_id') or p.get('market') not in SIDES or p.get('side') not in SIDES[p['market']]: continue
        if not isinstance(p.get('price'), (int, float)) or not MIN_P <= p['price'] < 1: continue
        out.append(bet_row(p))
    return out
