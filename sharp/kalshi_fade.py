#!/usr/bin/env python3
"""Kalshi fade, PAPER lane (Sean 12/19: "Paper the fade - a system that bets the Kalshi moves against. Backtest it, then continue to
paper track it going forward").

When a tracked row (system / curve / paper rule / sharp flag / watch signal; game lines only, never a player prop) gets 'Kalshi move
against' (bet_log ctx kalshi_move == 'against', the same flag block_check SCRATCHes on), this lane logs the OTHER side: the side Kalshi
moved toward, on the Kalshi market that moved (flow_live.json 'moves': the 4+ point mid move since the first tight two-sided price),
at that side's real Kalshi ask at detection (flow_live 'ask', from the newest tight tick), with the time and the move size. One row per
game + Kalshi market + side (first flag kept). Graded by bet_log from final scores like every other game row.

PAPER ONLY. Never in lane_tiers.LIVE_LANES (subtracted there), never in the record, size 0 (bet_log), no alert, no Action entry, no
order anywhere: this module only builds bet_log row dicts (kept in data/state/bet_log.json). To make it real money Sean would have to say so and
someone would have to move it into LIVE_LANES and wire a placer; nothing here does that.

Backtest (workspace research/process/KALSHI_FADE_2026-12-19.md, real Kalshi quotes rebuilt from the tracker's git tick history,
Nov 4 - Dec 18, Kalshi taker fee in): 662 graded fades, 373-289, +2.2% (z 0.6); train (older 70%) +0.2% on 463, holdout +6.9% on
199 (z 1.0). Price against the Kalshi close -0.7c: the move is priced in; no proven edge. Logged to see whether that holds forward."""
import datetime as dt

LANE = 'kalshi_fade'
ID_PREFIX = 'kfd:'
SNAP_S = 3600          # same window bet_log uses to snap a row's ctx (first build within an hour of the flag); the backtest matched it
MIN_P, MAX_P = 0.02, 0.98
MAX_QUOTE_AGE_S = 2 * 3600   # flow_live drops a move whose newest tight Kalshi price is older than 2 h; same guard here
BACKTEST_NOTE = ('Backtest Nov 4-Dec 18 at real Kalshi prices after the taker fee: 662 bets 373-289 +2.2% (z 0.6); older 70% +0.2%, '
                 'newest 30% +6.9% (199, z 1.0); price vs Kalshi close -0.7c: priced in, no proven edge')
OTHER = {'home': 'away', 'away': 'home', 'over': 'under', 'under': 'over'}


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


def families(market):
    """The Kalshi markets bet_log.ctx() compares a row against, in its order (the LAST one with a move sets ctx.kalshi_move)."""
    base = market.split('_', 1)[1] if str(market)[:3] in ('1h_', '1q_', '1p_') else str(market)
    return ['total'] if base == 'total' else ['ml', 'spread']


def opposing_move(b, moves):
    """The flow_live move that made ctx say 'against' for row b, or None. Mirrors bet_log.ctx(): last market in families() wins."""
    hit = None
    for mk in families(b.get('market') or ''):
        for m in moves or []:
            if str(m.get('event_id')) == str(b.get('event_id')) and m.get('market') == mk: hit = m
    if hit is None or hit.get('side') == b.get('side'): return None
    return hit


def key(ev, market, side): return f"{ID_PREFIX}{ev}:{market}:{side}"


# The fields a lane row keeps from build to build (bet_log.json is the store: every build re-reads the previous bet_log.json, exactly how
# the tracker keeps ctx / closes; no separate file, so every job that rebuilds the board keeps the rows).
CORE = ('id', 'src', 'cat', 'rule', 'sport', 'event_id', 'game', 'start', 'market', 'side', 'line', 'flagged', 'venue', 'price', 'bet',
        'fade_of', 'fade_src', 'fade_move', 'fade_ticker', 'fade_quote_ts', 'fade_kalshi_open', 'fade_kalshi_now', 'lane_note', 'paper_only')


def _bet_text(side, market, line):
    if market == 'total': return f"{side.title()} {line}"
    if market == 'spread' and line is not None: return f"{side.title()} {line:+g}"
    return f"{side.title()} moneyline"


def candidates(bets, moves, now, logged=()):
    """New lane rows (bet_log row dicts) for this build. Pure, no I/O. bets = bet_log rows after ctx; moves = flow_live.json 'moves';
    now = aware UTC; logged = ids already held (dedupe: one row per game + Kalshi market + side, the first flag wins)."""
    seen = set(logged); out = []
    for b in sorted(bets, key=lambda b: str(b.get('flagged') or '')):
        if b.get('rule') == LANE or str(b.get('id') or '').startswith(ID_PREFIX) or is_prop(b): continue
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
        if not (MIN_P <= ask <= MAX_P) or not qt or (now - qt).total_seconds() > MAX_QUOTE_AGE_S: continue
        seen.add(k)
        out.append(dict(id=k, src='paper', cat='paper P', rule=LANE, sport=m.get('sport') or b.get('sport'), event_id=str(m['event_id']),
                        game=b.get('game') or f"{m.get('away')} @ {m.get('home')}", start=_start(b.get('start') or m.get('start')), market=m['market'],
                        side=m['side'], line=m.get('line'), flagged=_iso(now), venue='Kalshi', price=round(ask, 4), won=None,
                        bet=f"{_bet_text(m['side'], m['market'], m.get('line'))} (fade: Kalshi moved {m.get('move')} pts against a {b.get('src')} row)",
                        fade_of=b.get('id'), fade_src=b.get('src'), fade_move=m.get('move'), fade_ticker=m.get('ticker'), fade_quote_ts=m.get('now_ts'),
                        fade_kalshi_open=m.get('open'), fade_kalshi_now=m.get('now'), lane_note=BACKTEST_NOTE, paper_only=True))
    return out


def from_old(rows):
    """This lane's rows from the previous bet_log.json: the logged core plus a settled result (an open row is graded from the score)."""
    out = []
    for r in rows or []:
        if not isinstance(r, dict) or r.get('rule') != LANE or not str(r.get('id') or '').startswith(ID_PREFIX): continue
        if not r.get('event_id') or not r.get('market') or not r.get('side'): continue
        b = {k: r.get(k) for k in CORE}
        b.update(src='paper', cat='paper P', rule=LANE, venue='Kalshi', paper_only=True, won=r.get('won') if r.get('won') in (0, 0.5, 1) else None)
        out.append(b)
    return out
