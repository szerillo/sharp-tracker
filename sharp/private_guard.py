"""12/26: nothing about what Sean bets, or about Action experts' picks, may be in this public repository, its published page or its job logs.
The bets live on his Mac only; tools/betting/tracker_private.py there lays them over this board for his own view and for the bet checks.

  clean_why(w)      a board note written by an older build ("we hold this (...)") -> None
  check_board(out)  raises Leak when a bet_log dict carries a private field. sharp/bet_log.py calls it right before it writes.
  python3 sharp/private_guard.py [ROOT ...]   exit 1 when a private file exists under ROOT or its bet log carries a private field.
Messages name the field or the file, never a value (job logs are public)."""
import json, os, re, sys

FILES = ('data/state/placed.jsonl', 'data/state/placer_outcomes.jsonl', 'data/state/expert_agree.json', 'data/experts', 'data/state/exchange_fills.jsonl', 'sharp/exchange_fills.py', 'tests/fixtures/placed_1208_held.jsonl')
ROW_KEYS = ('holding', 'bet_on', 'order', 'contracts', 'cost', 'requested_cost', 'to_win', 'placed', 'fill', 'topup', 'leg_orders')
WORDS = 'we hold this'


class Leak(Exception): pass


HOLD = re.compile(r'^we hold this \(.*?\)(?:; would (\w+) today: (.*)|; (.*))?$', re.S)


def clean_why(w):
    """The note the row would have had. Never None: rows of ours would be the only ones without text."""
    m = HOLD.match(w) if isinstance(w, str) else None
    return w if not m else m.group(2) or m.group(3) or ''


def check_board(out):
    if 'placed' in out: raise Leak("private field in the bet log: 'placed'")
    for r in out.get('rows') or []:
        k = next((k for k in ROW_KEYS if k in r), None)
        if k: raise Leak(f'private field in a bet log row: {k!r}')
        if WORDS in str(r.get('board_why') or ''): raise Leak('a board note says we hold a bet')


def scrub_board(out):
    """For the first upload only: the last board of the old repository as it would read had it never known our bets. The upload is then the output of a
    real build on top of this (workspace: first_board.py), so the next build changes nothing on a row of ours only."""
    out = {k: v for k, v in out.items() if k != 'placed'}; R = []
    for r in out.get('rows') or []:
        w = r.get('board_why'); q = dict({k: v for k, v in r.items() if k not in ROW_KEYS}, board_why=clean_why(w)); m = HOLD.match(w) if isinstance(w, str) else None
        if m and m.group(1):
            q['board_status'] = m.group(1)
            if m.group(1) == 'held': q['held'] = True
        if r.get('holding') and r.get('excluded'): q.update(board_status='dropped', board_why=r['excluded'], size=0)
        R.append(q)
    out['rows'] = R; check_board(out); return out


def problems(root):
    P = [f'private file: {f}' for f in FILES if os.path.exists(os.path.join(root, f))]
    p = os.path.join(root, 'data/state/fills.jsonl')
    if os.path.exists(p) and any('"real:' in l for l in open(p)): P.append('a real fill in data/state/fills.jsonl')
    p = os.path.join(root, 'data/state/bet_log.json')
    if os.path.exists(p):
        try: check_board(json.load(open(p)))
        except Leak as e: P.append(str(e))
    return P


if __name__ == '__main__':
    bad = [x for r in (sys.argv[1:] or ['.']) for x in problems(r)]
    for x in bad: print(f'::error::{x}')
    if not bad: print('private guard: clean')
    sys.exit(1 if bad else 0)
