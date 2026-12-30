"""12/30: the state of every betting lane, published from Sean's Mac (tools/betting/lane_settings.py public). sharp/lane_settings.json is a copy: never edit it here.

mode  auto = our code bets it, hand = a bet placed by hand, alerts = worth a look, paper = tracked only, off = not on the board.
The page shows it and uses it for the call (portal/act_now.js); the build uses one thing: a lane set to paper or off is never the board's 'bet' for games from effective_from.
Rows keep being logged and graded, and the record follows sharp/lane_tiers.py as before. A missing or damaged file changes nothing and is said in the build log."""
import json, os
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lane_settings.json')
MODES = ('auto', 'hand', 'alerts', 'paper', 'off')
WHY = {'paper': 'paper lane: tracked, not a bet', 'off': 'this lane is off the board: tracked, not a bet'}


def load(path=None):
    """The file, or None (with a line in the log)."""
    try:
        with open(path or PATH) as f: j = json.load(f)
        if not j['lanes'] or not all(x['mode'] in MODES and x['words'] for x in j['lanes'].values()): raise ValueError('a lane without a mode or a name')
        return j
    except Exception as e:
        print(f'::warning::lane settings not used ({type(e).__name__}: {e}); every lane keeps the call of lane_tiers'); return None


def find(j, lane, sport=None, side=None):
    """Narrowest line first: 'lane@sport', 'lane#over' / 'lane#under', 'lane'. None = not in the file."""
    L = (j or {}).get('lanes') or {}
    return next((L[k] for k in (f'{lane}@{sport}', f'{lane}#{side}', lane) if k in L), None)


def apply(bets, j, lane_of, now):
    """A row of a paper or off lane that the board would call a bet: 'paper'. Games not started yet and from effective_from on. Returns how many."""
    n, since = 0, (j or {}).get('effective_from') or ''
    for b in bets if j else ():
        if b.get('board_status') != 'bet' or b.get('holding') or (b.get('start') or '') <= now or (b.get('start') or '') < since: continue
        x = find(j, lane_of(b), b.get('sport'), b.get('side'))
        if x and x['mode'] in WHY: b['board_status'], b['board_why'] = 'paper', WHY[x['mode']]; n += 1
    return n
