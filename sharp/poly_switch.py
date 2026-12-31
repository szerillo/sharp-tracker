#!/usr/bin/env python3
"""Switch the sharp account list to the saved proposal, or undo that switch. Only on Sean's OK: --ref takes his words.
Plain Python 3.9+, nothing to install. Run it through Kirk's tools/betting/sharp_list_switch.sh, which makes a fresh copy of main, commits, pushes
and reads back; on its own it only changes files here.

  switch   list, then record <- the proposal (sharp/poly_agg.py --propose). The files in use are first kept as *.previous.*
  undo     list, then record <- *.previous.*

Both can be stopped anywhere and run again, and a half-finished switch can be undone: each step looks at what is on disk, the kept files are only
deleted once both files in use are right, and every write replaces a whole file at once.
An account that was not on the list a moment ago (new after a switch, returning after an undo) gets `since` = now, which loggers/poly_sharps.py
reads as its first "last seen" time. Without it, its last 100 bets would all count as new and flag at today's prices.
Usage: python3 sharp/poly_switch.py switch|undo --ref "<Sean's words>"   |   status"""
import hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
LIST = os.path.join(ROOT, 'data', 'state', 'poly_sharps_list.json'); AGG = os.path.join(ROOT, 'data', 'research', 'poly_agg.json.gz')
P_LIST = LIST.replace('.json', '.proposed.json'); P_AGG = AGG.replace('.json.gz', '.proposed.json.gz')
O_LIST = LIST.replace('.json', '.previous.json'); O_AGG = AGG.replace('.json.gz', '.previous.json.gz')


class No(RuntimeError):
    """Refused: nothing was changed by this run."""


def data(p): return open(p, 'rb').read() if os.path.exists(p) else None
def sha(p): b = data(p); return hashlib.sha256(b).hexdigest() if b is not None else None
def everyone(L): return {x['w']: x for x in L['accounts'] + (L.get('specialists') or [])}


def put(p, b):
    with open(p + '.tmp', 'wb') as f: f.write(b); f.flush(); os.fsync(f.fileno())
    os.replace(p + '.tmp', p)


def drop(*ps):
    for p in ps:
        if os.path.exists(p): os.remove(p)


def checks(ref):
    if len((ref or '').split()) < 2: raise No("--ref needs Sean's words")
    if "get('since')" not in (data(os.path.join(ROOT, 'loggers', 'poly_sharps.py')) or b'').decode(): raise No("loggers/poly_sharps.py does not read 'since' yet (patch A1 first): old bets would all flag at once")


def stamped(L, before, why, ref, **mark):
    """List L with since = now for every account that is not on the list `before`."""
    now = int(time.time()); had = everyone(before); L = json.loads(json.dumps(L))
    for x in L['accounts'] + (L.get('specialists') or []):
        if x['w'] not in had: x['since'] = now
        elif had[x['w']].get('since'): x['since'] = max(had[x['w']]['since'], x.get('since') or 0)
    L['last_change'] = dict(what=why, at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now)), ref_sha256=hashlib.sha256(ref.encode()).hexdigest()[:16], **mark)      # public repo: his words go in the private log
    return json.dumps(L, indent=0).encode()


def last(what):
    c = (json.loads(data(LIST) or b'{}')).get('last_change') or {}; return c if c.get('what') == what else {}


def switch(ref):
    checks(ref); done = last('switch')
    if done and sha(AGG) == done['record_to'] and not os.path.exists(P_LIST): drop(P_AGG); return 'already switched'
    if not (os.path.exists(P_LIST) and os.path.exists(P_AGG)): raise No('there is no proposal to switch to')
    new = json.loads(data(P_LIST)); base = (new.pop('proposal', None) or {}).get('made_from') or {}; pid = sha(P_LIST)
    ours = done.get('proposal') == pid          # this list is already in place from a run that was stopped
    if not (ours or sha(LIST) == base.get('list')) or sha(AGG) not in (base.get('record'), sha(P_AGG) if ours else None): raise No('the list or record in use changed since this proposal was made. Make a new proposal')
    if not ours:
        put(O_AGG, data(AGG)); put(O_LIST, data(LIST))
        put(LIST, stamped(new, json.loads(data(LIST)), 'switch', ref, proposal=pid, list_from=base['list'], record_from=base['record'], record_to=sha(P_AGG)))
    put(AGG, data(P_AGG)); drop(P_LIST, P_AGG)
    return 'switched'


def undo(ref):
    checks(ref); back = last('undo'); done = last('switch')
    if back and sha(AGG) == back['record_to']: drop(O_LIST, O_AGG); return 'already undone'
    if not (os.path.exists(O_LIST) and os.path.exists(O_AGG)): raise No('there is nothing kept to go back to')
    if not back:
        if not done or sha(O_LIST) != done['list_from'] or sha(O_AGG) != done['record_from']: raise No('the kept files do not belong to the switch in use')
        put(LIST, stamped(json.loads(data(O_LIST)), json.loads(data(LIST)), 'undo', ref, record_to=done['record_from']))
    put(AGG, data(O_AGG)); drop(O_LIST, O_AGG, P_LIST, P_AGG)
    return 'undone'


def status():
    L = json.loads(data(LIST)); return json.dumps(dict(built=L.get('built'), accounts=len(L['accounts']), last_change=L.get('last_change'), list=sha(LIST), record=sha(AGG), proposal=os.path.exists(P_LIST), kept=os.path.exists(O_LIST)))


if __name__ == '__main__':
    a = sys.argv[1:]; ref = a[a.index('--ref') + 1] if '--ref' in a and a.index('--ref') + 1 < len(a) else ''
    try:
        if a[:1] == ['status']: print(status())
        elif a[:1] in (['switch'], ['undo']): print({'switch': switch, 'undo': undo}[a[0]](ref)); print(status())
        else: print(__doc__); sys.exit(2)
    except No as e: print(f'NOT DONE: {e}'); sys.exit(1)
