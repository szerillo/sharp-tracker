"""12/19 (Sean ~8:45 PM ET): live prop rows we did not bet because of the placer's own call stay on paper, OUT of the official record.

  "Reaves shouldn't be on the system tracker if Kalshi moved against the prop ... LaRavia threes and the other minimal-liquidity stuff
   shouldn't count for tracking - note why (limited market or whatever) but don't count toward the official record."

Source of truth = what the placer decided, pushed from the Mac (tools/betting/record_outcome.py, same push path as record_fill.py) to
data/state/placer_outcomes.jsonl, one JSON line per decision:
    {"pick": "pr:<props key>", "outcome": "scratched_kalshi" | "not_fillable" | "filled" | "counts", "why": "...", "t": "<UTC ISO>", "src": "..."}
  scratched_kalshi  the placer's Kalshi check on the PLAYER'S OWN Kalshi line (tools/betting/kalshi_prop_move.decide: first vs latest tight
                    two-sided price, 4+ points the other way) scratched the row before it was bet.
  not_fillable      we did not get down because of the market: no venue at / inside the price limit, the -250 heavy-favorite skip, a book
                    with low limits and no exchange fill.
  filled            the row was bet (written by the Mac for every fill it holds, so a fill not yet in placed.jsonl still wins).
  counts            Sean's call: count it anyway (e.g. he bet it himself at a book).

Rules (fail toward the old record, never toward dropping a bet):
  * Only rows of a lane in the record (src 'props') are touched; nothing else in the bet log changes.
  * A fill always wins: a row whose id is in placed.jsonl (any line, partial or top-up) or whose latest outcome is filled / counts stays in.
  * Latest line per pick (by t) wins; a decision stamped AFTER the game started is ignored (a move after the start never removes a row).
  * Unreadable file / bad line -> ignored (the row keeps its old record call).
Backtests are untouched (this reads only the bet log's live rows).
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SD = os.path.join(ROOT, 'data', 'state')
OUTCOMES = os.path.join(SD, 'placer_outcomes.jsonl')
PLACED = os.path.join(SD, 'placed.jsonl')
OFF = ('scratched_kalshi', 'not_fillable')
KEEP = ('filled', 'counts')
SCRATCH_WORDS = "scratched: Kalshi moved against this player's own line before we bet it"
UNFILL_WORDS = 'not fillable: limited market, we could not get it down'


def _lines(path):
    try:
        with open(path) as fh:
            for l in fh:
                l = l.strip()
                if not l: continue
                try: yield json.loads(l)
                except Exception: continue
    except OSError:
        return


def load(path=None):
    """pick -> its latest outcome line (by t). Lines with no pick / unknown outcome / no t are skipped."""
    O = {}
    for o in _lines(path or OUTCOMES):
        p, k, t = o.get('pick'), o.get('outcome'), o.get('t')
        if not isinstance(p, str) or not p.startswith('pr:') or k not in OFF + KEEP or not isinstance(t, str) or not t: continue
        if p not in O or _norm_t(t) >= _norm_t(O[p]['t']): O[p] = o     # review: compare cleaned-up times (Z / +00:00 / microseconds)
    return O


def fills(path=None):
    """Tracker row ids we hold a fill on (placed.jsonl 'match' and 'pick')."""
    F = set()
    for f in _lines(path or PLACED):
        for k in ('match', 'pick'):
            if isinstance(f.get(k), str): F.add(f[k])
    return F


def _norm_t(t):
    """'2026-12-20T01:11:37.345+00:00' / '...Z' -> comparable 'YYYY-MM-DDTHH:MM:SS' (UTC assumed)."""
    return str(t).replace('Z', '').split('+')[0].split('.')[0][:19]


def verdict(rid, start, O, F):
    """(off, kind, why) for one row id. off=False keeps the row as it is."""
    if rid in F: return False, 'filled', None
    o = O.get(rid)
    if not o or o['outcome'] in KEEP: return False, (o or {}).get('outcome'), None
    if not start or _norm_t(o['t']) >= _norm_t(start): return False, None, None    # decided after the start (or no start): ignored
    why = str(o.get('why') or '').strip()
    if o['outcome'] == 'scratched_kalshi':
        return True, 'scratched', SCRATCH_WORDS + (f' ({why})' if why else '')
    return True, 'not_fillable', UNFILL_WORDS + (f' ({why})' if why else '')


def stamp_all(bets, outcomes_path=None, placed_path=None):
    """Stamp record_off ('scratched' / 'not_fillable') + record_off_why on props rows; returns how many were stamped. Never raises."""
    try:
        O = load(outcomes_path); F = fills(placed_path)
    except Exception as e:
        print(f'[record_outcomes] unreadable, nothing stamped: {e!r}'); return 0
    n = 0
    for b in bets:
        b.pop('record_off', None); b.pop('record_off_why', None)
        if b.get('src') != 'props': continue
        try: off, kind, why = verdict(b.get('id'), b.get('start'), O, F)
        except Exception: continue
        if off:
            b['record_off'] = kind; b['record_off_why'] = why; n += 1
    return n


def board_override(b):
    """After board_status: a scratched row with no fill leaves the live bet list (status 'dropped'); a not-fillable row keeps its status
    with the reason as the note. Call only on rows stamp_all() marked."""
    k = b.get('record_off')
    if k == 'scratched':
        b['board_status'] = 'dropped'; b['board_why'] = b.get('record_off_why'); b.pop('held', None)
    elif k == 'not_fillable':
        b['board_why'] = b.get('record_off_why')


def board_rows(rows, outcomes_path=None, placed_path=None):
    """props_live board copy: a row whose latest placer outcome is a Kalshi scratch (no fill) goes off the live list: live False, tier
    'paper', scratched True + scratch_why. Not-fillable rows stay live (a later fill still counts) with not_fillable + why. Never raises."""
    try:
        O = load(outcomes_path); F = fills(placed_path)
    except Exception as e:
        print(f'[record_outcomes] board: unreadable, board unchanged: {e!r}'); return rows
    out = []
    for r in rows:
        try: off, kind, why = verdict('pr:' + str(r.get('key')), r.get('start'), O, F)
        except Exception: off = False
        if off and kind == 'scratched':
            r = dict(r, live=False, tier='paper', scratched=True, scratch_why=why)
        elif off and kind == 'not_fillable':
            r = dict(r, not_fillable=True, not_fillable_why=why)
        out.append(r)
    return out
