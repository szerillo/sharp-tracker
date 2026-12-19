"""12/19 (Sean, [records paper fix]): the tracker record before vs after 'only lanes that are LIVE NOW count' (lane_tiers section 17).
Reads a bet_log.json (default data/state/bet_log.json), re-stamps every row with lane_tiers.stamp_record, and prints, per lane, the
Bet tracker headline record (Bets tab, bets per the board, 1u flat) and the Sharp tab record (flat 1u at the logged price), old vs new.
Usage: python3 -m sharp.research.record_paper_1219 [bet_log.json] [--md out.md]"""
import collections, json, os, sys
from sharp import lane_tiers as LT

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SYS_CATS = ('system A', 'system B', 'lean C', 'tennis')


def group(b):
    """Same as index.html blGroup (before the 12/19 change)."""
    c = b.get('cat') or ''
    if b.get('sport') == 'tennis': return 'systems' if (b.get('rule') == 'tennis_serve_dog' and c not in ('paper P', 'paper')) else 'paper'
    if c == 'paper P': return 'paper'
    if c.startswith('sharp'): return 'sharp'
    return 'systems' if c in SYS_CATS else 'watch'


def flat1(b):
    p, w = b.get('price'), b.get('won')
    if b.get('counted') is False or w is None or not (p and 0 < p < 1): return None
    if w == 0.5: return 0.0
    return (1.0 if w else -p / (1 - p)) if p > 0.5 else ((1 - p) / p if w else -1.0)


def risk1(b):
    p = b.get('price'); return p / (1 - p) if p > 0.5 else 1.0


class Rec:
    def __init__(s): s.w = s.l = s.p = 0; s.u = 0.0; s.r = 0.0; s.n = 0
    def add(s, b, u, r):
        s.n += 1
        if b.get('won') is None or u is None: return
        if b['won'] == 1: s.w += 1
        elif b['won'] == 0: s.l += 1
        else: s.p += 1
        s.u += u; s.r += r
    def txt(s):
        if not (s.w + s.l + s.p): return f'no graded ({s.n} open)' if s.n else '-'
        roi = f', {100 * s.u / s.r:+.1f}%' if s.r else ''
        return f"{s.w}-{s.l}{'-' + str(s.p) if s.p else ''}, {s.u:+.2f}u{roi}"


def compare(rows):
    """{tab: {lane: (old Rec, new Rec)}} plus totals under lane '__total__'."""
    out = {'bets': collections.defaultdict(lambda: (Rec(), Rec())), 'sharp': collections.defaultdict(lambda: (Rec(), Rec()))}
    for b in rows:
        g = group(b)
        if g == 'systems' and not b.get('held') and b.get('counted') is not False:
            u = flat1(b); r = risk1(b) if b.get('price') and 0 < b['price'] < 1 and b.get('won') in (0, 1) else 0.0
            lane = LT.record_lane(b) or '?'
            for k in (lane, '__total__'):
                out['bets'][k][0].add(b, u, r)
                if b.get('in_record'): out['bets'][k][1].add(b, u, r)
        elif g == 'sharp' and b.get('cat') != 'sharp watch' and b.get('counted') is not False:
            p = b.get('price'); w = b.get('won')
            u = None if w not in (0, 1) or not (p and 0 < p < 1) else (1 / p - 1 if w == 1 else -1.0)
            if w == 0.5: u = 0.0
            lane = LT.record_lane(b) or '?'
            for k in (lane, '__total__'):
                out['sharp'][k][0].add(b, u, 1.0 if w in (0, 1) else 0.0)
                if b.get('in_record'): out['sharp'][k][1].add(b, u, 1.0 if w in (0, 1) else 0.0)
    return out


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    path = a[0] if a else os.path.join(ROOT, 'data', 'state', 'bet_log.json')
    d = json.load(open(path)); rows = d['rows']
    for b in rows: LT.stamp_record(b)
    C = compare(rows)
    lines = [f"# Record before vs after: only lanes live now (Sean 12/19)\n\nbet_log built {d.get('built')}, {len(rows)} rows. Old = what the page showed; new = rows with in_record.\n"]
    for tab, title, note in (('bets', 'Bet tracker, Bets tab (bets per the board, 1u flat)', 'units: favourite to win 1u, plus money risks 1u'),
                             ('sharp', 'Sharp flags tab', 'flat 1u a flag at the logged price')):
        T = C[tab]; lines.append(f'\n## {title}\n\n{note}\n\n| Lane | Live now? | Before | After |\n|---|---|---|---|')
        for k in sorted((k for k in T if k != '__total__'), key=lambda k: (k not in LT.LIVE_LANES, k)):
            o, n = T[k]
            if not o.n: continue
            lines.append(f"| {k} | {'yes, from ' + LT.record_from(k)[:10] if k in LT.LIVE_LANES and LT.record_from(k) else 'yes' if k in LT.LIVE_LANES else 'NO (paper/retired): dropped'} | {o.txt()} | {n.txt()} |")
        o, n = T['__total__']; lines.append(f'| **Total** | | **{o.txt()}** | **{n.txt()}** |')
    txt = '\n'.join(lines) + '\n'
    if '--md' in sys.argv:
        p = sys.argv[sys.argv.index('--md') + 1]; open(p, 'w').write(txt)
    print(txt)


if __name__ == '__main__':
    main()
