#!/usr/bin/env python3
"""Bet latch (12/8, research branch; NOT wired into the bet_log build until Sean says so).

Problem: board_status is recomputed from scratch on every build. A row the board showed as a real-money bet can later be recomputed to
paper / pass / held when a signal arrives after the auto-bettor already placed it. 12/7: Pacers ML (NBA sharp B) was a live 0.25u bet for
31 hours, then big money arrived, the flag left the live B test, and the record now says paper with 0 units on a bet that won. Twelve days of
twice-daily bet_log snapshots hold 10 such bet -> not-bet flips (docs/research/FABLE_REVIEW_2026-12-08.md).

The latch is an append-only log of every row the board has shown as a bet (id, first seen, size, category, price). `relabels` compares a
build with the latch and returns every latched row that is no longer a bet, with how long it was shown as one. It never changes a row.
What the record should do with those rows (keep them as bets at the latched size) is Sean's call.

Wired into sharp/bet_log.py on 12/8 (branch fable-apply-1208) as a report: data/state/bet_latch.jsonl (append-only) and
data/state/bet_flips.json, plus one count line in the build log.
Usage: python3 sharp/bet_latch.py check OLD_BET_LOG.json NEW_BET_LOG.json      (lists rows that were bets in OLD and are not in NEW)
       python3 sharp/bet_latch.py replay OUT.json SNAPSHOT.json [...]          (feeds snapshots through the latch in build order)"""
import datetime as dt, json, os, sys


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def load(path):
    L = {}
    try:
        for l in open(path):
            if l.strip(): r = json.loads(l); L.setdefault(r['id'], r)          # first sighting wins
    except FileNotFoundError: pass
    return L


def update(rows, built, path):
    """Append rows seen as a bet for the first time; refresh nothing else. Returns the latch (id -> first sighting)."""
    L = load(path); new = []
    for r in rows:
        if r.get('board_status') == 'bet' and r['id'] not in L:
            rec = dict(id=r['id'], first_bet=built, size=r.get('size'), cat=r.get('cat'), price=r.get('price'), start=r.get('start'), rule=r.get('rule'))
            L[r['id']] = rec; new.append(rec)
    if new:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'a') as f:
            for rec in new: f.write(json.dumps(rec) + '\n')
    return L


def relabels(rows, built, latch, min_minutes=0):
    """Latched rows that are no longer a bet in this build. min_minutes: only rows first shown as a bet at least that long ago."""
    out = []
    for r in rows:
        l = latch.get(r['id'])
        if not l or r.get('board_status') == 'bet': continue
        shown = (ts(built) - ts(l['first_bet'])).total_seconds() / 60
        if shown < min_minutes: continue
        out.append(dict(id=r['id'], now=r.get('board_status'), why=r.get('board_why'), first_bet=l['first_bet'], shown_as_bet_min=round(shown), size_was=l.get('size'), size_now=r.get('size'),
                        cat_was=l.get('cat'), cat_now=r.get('cat'), start=r.get('start'), game=r.get('game'), bet=r.get('bet'), won=r.get('won'),
                        after_start=bool(r.get('start')) and built > r['start']))
    return out


def report(rows, built, latch_path, flips_path):
    """The build hook: update the latch, write the current flips, return them. Reads rows, never writes to them."""
    L = update(rows, built, latch_path)
    F = relabels(rows, built, L)
    json.dump(dict(built=built, latched=len(L), flips=F), open(flips_path, 'w'), indent=1, sort_keys=True)
    return F


def check(old, new):
    A, B = json.load(open(old)), json.load(open(new))
    latch = {r['id']: dict(id=r['id'], first_bet=A['built'], size=r.get('size'), cat=r.get('cat')) for r in A['rows'] if r.get('board_status') == 'bet'}
    return relabels(B['rows'], B['built'], latch)


def replay(paths):
    """Build-order replay of bet_log snapshots through update + relabels. Returns each row's first flip (as the build log would report it)."""
    S = sorted((json.load(open(p)) for p in paths), key=lambda D: D['built'])
    L, first = {}, {}
    for D in S:
        rows = [r for r in D['rows'] if 'board_status' in r]
        if not rows: continue
        for r in rows:
            if r.get('board_status') == 'bet' and r['id'] not in L:
                L[r['id']] = dict(id=r['id'], first_bet=D['built'], size=r.get('size'), cat=r.get('cat'), price=r.get('price'), start=r.get('start'), rule=r.get('rule'))
        for f in relabels(rows, D['built'], L): first.setdefault(f['id'], dict(f, seen_at=D['built']))
    return sorted(first.values(), key=lambda f: f['seen_at'])


if __name__ == '__main__':
    if len(sys.argv) >= 4 and sys.argv[1] == 'replay':
        R = replay(sys.argv[3:]); json.dump(R, open(sys.argv[2], 'w'), indent=1, sort_keys=True); print(len(R), 'rows flipped from bet'); sys.exit(0)
    if len(sys.argv) == 4 and sys.argv[1] == 'check':
        R = check(sys.argv[2], sys.argv[3]); print(json.dumps(R, indent=1)); sys.exit(1 if R else 0)
    print(__doc__); sys.exit(2)
