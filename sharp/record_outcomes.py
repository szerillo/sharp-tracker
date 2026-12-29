"""12/19 (Sean): live prop rows that never became a bettable price stay on paper, OUT of the official record.
12/26 (private bets): the Mac (tools/betting/record_outcome.py) works out the list and sends only its result, data/state/record_off.json:
    {"rows": {"pr:<props key>": {"off": "scratched" | "not_fillable", "t": "<UTC ISO>"}}}
  scratched      Kalshi moved 4+ points against the player's own line before the flag could be bet
  not_fillable   limited market: no venue at or inside the price limit
A row that should count is simply not in the list; the list never says why it left. The wording below is fixed, so no reason text is published.

Rules (fail toward the old record, never toward dropping a bet):
  * Only rows of a lane in the record (src 'props') are touched; nothing else in the bet log changes.
  * A decision stamped AFTER the game started is ignored.
  * Unreadable file / bad entry -> ignored (the row keeps its old record call).
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SD = os.path.join(ROOT, 'data', 'state')
OUTCOMES = os.path.join(SD, 'record_off.json')
KINDS = ('scratched', 'not_fillable')
SCRATCH_WORDS = "scratched: Kalshi moved against this player's own line before the bet"
UNFILL_WORDS = 'not fillable: limited market'


def load(path=None):
    """pick -> {off, t}. Entries that are not a props pick, an unknown kind or without a time are skipped. No file or a damaged one = none."""
    try: R = json.load(open(path or OUTCOMES))['rows']
    except (OSError, ValueError, KeyError, TypeError): return {}
    if not isinstance(R, dict): return {}
    return {p: o for p, o in R.items() if p.startswith('pr:') and isinstance(o, dict) and o.get('off') in KINDS and isinstance(o.get('t'), str) and o['t']}


def _norm_t(t):
    """'2026-12-20T01:11:37.345+00:00' / '...Z' -> comparable 'YYYY-MM-DDTHH:MM:SS' (UTC assumed)."""
    return str(t).replace('Z', '').split('+')[0].split('.')[0][:19]


def verdict(rid, start, O):
    """(off, kind, why) for one row id. off=False keeps the row as it is."""
    o = O.get(rid)
    if not o or not start or _norm_t(o['t']) >= _norm_t(start): return False, None, None    # decided after the start (or no start): ignored
    return True, o['off'], SCRATCH_WORDS if o['off'] == 'scratched' else UNFILL_WORDS


def stamp_all(bets, outcomes_path=None):
    """Stamp record_off ('scratched' / 'not_fillable') + record_off_why on props rows; returns how many were stamped. Never raises."""
    try:
        O = load(outcomes_path)
    except Exception as e:
        print(f'[record_outcomes] unreadable, nothing stamped: {e!r}'); return 0
    n = 0
    for b in bets:
        b.pop('record_off', None); b.pop('record_off_why', None)
        if b.get('src') != 'props': continue
        try: off, kind, why = verdict(b.get('id'), b.get('start'), O)
        except Exception: continue
        if off:
            b['record_off'] = kind; b['record_off_why'] = why; n += 1
    return n


def board_override(b):
    """After board_status: a scratched row leaves the live bet list (status 'dropped'); a not-fillable row keeps its status
    with the reason as the note. Call only on rows stamp_all() marked."""
    k = b.get('record_off')
    if k == 'scratched':
        b['board_status'] = 'dropped'; b['board_why'] = b.get('record_off_why'); b.pop('held', None)
    elif k == 'not_fillable':
        b['board_why'] = b.get('record_off_why')


def board_rows(rows, outcomes_path=None):
    """props_live board copy: a row scratched on Kalshi goes off the live list: live False, tier
    'paper', scratched True + scratch_why. Not-fillable rows stay live with not_fillable + why. Never raises."""
    try:
        O = load(outcomes_path)
    except Exception as e:
        print(f'[record_outcomes] board: unreadable, board unchanged: {e!r}'); return rows
    out = []
    for r in rows:
        try: off, kind, why = verdict('pr:' + str(r.get('key')), r.get('start'), O)
        except Exception: off = False
        if off and kind == 'scratched':
            r = dict(r, live=False, tier='paper', scratched=True, scratch_why=why)
        elif off and kind == 'not_fillable':
            r = dict(r, not_fillable=True, not_fillable_why=why)
        out.append(r)
    return out
