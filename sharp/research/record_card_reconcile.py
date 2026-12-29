#!/usr/bin/env python3
"""Outside check for sharp/record_card.py (12/9): recompute every card's n / W-L / units / ROI / z for All, Held out and Baseline straight
from bet_log.json with an independent loop (no shared helpers except lane_of), and print the diffs. 0 diffs = the card reconciles.
Usage: python3 sharp/research/record_card_reconcile.py bet_log.json record_card.json"""
import json, math, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from sharp.lane_tiers import lane_of


def one(p, won):
    fav = p > 0.5
    if won == 0.5: return 0.0, 0.0, 0.0
    w = 1.0 if fav else (1 - p) / p; k = p / (1 - p) if fav else 1.0
    return (w if won == 1 else -k), k, p * w * w + (1 - p) * k * k


def agg(rows):
    U = R = V = 0.0; n = w = l = 0
    for r in rows:
        u, k, v = one(r['price'], r['won']); U += u; R += k; V += v; n += 1; w += r['won'] == 1; l += r['won'] == 0
    return dict(n=n, w=w, l=l, units=round(U, 2), roi=round(100 * U / R, 1) if R else None, z=round(U / math.sqrt(V), 2) if V else None)


def ok(r): return r.get('won') in (0, 1, 0.5) and isinstance(r.get('price'), (int, float)) and 0 < r['price'] < 1


def main(bl, rc):
    rows = json.load(open(bl))['rows']; cards = json.load(open(rc))['cards']; diffs = 0; checked = 0
    for c in cards:
        lane = c['lane']; since = c['held_out']['since']
        mine = [r for r in rows if r.get('src') != 'watch' and r.get('cat') != 'watch' and lane_of(r) == lane]
        held = [r for r in mine if (r.get('start') or '') >= since]
        kinds = {(r.get('sport'), r.get('bet_type') or r.get('market')) for r in held}
        taken = {(r.get('event_id'), r.get('market'), r.get('side')) for r in held}; base = []
        for r in rows:
            k = (r.get('event_id'), r.get('market'), r.get('side'))
            if lane_of(r) != lane and ok(r) and (r.get('start') or '') >= since and (r.get('sport'), r.get('bet_type') or r.get('market')) in kinds and k not in taken:
                taken.add(k); base.append(r)
        for name, L in (('all', [r for r in mine if ok(r)]), ('held_out', [r for r in held if ok(r)]), ('baseline', base)):
            a = agg(L); b = c[name]; checked += 1
            for f in ('n', 'w', 'l', 'units', 'roi', 'z'):
                if a[f] != b.get(f) and not (isinstance(a[f], float) and isinstance(b.get(f), float) and abs(a[f] - b[f]) <= 0.011):
                    diffs += 1; print(f'DIFF {lane} {name} {f}: recomputed {a[f]} vs card {b.get(f)}')
    print(f'[reconcile] {len(cards)} lanes, {checked} rows (all / held out / baseline) x 6 fields: {diffs} diffs')
    return diffs


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], sys.argv[2]) else 0)
