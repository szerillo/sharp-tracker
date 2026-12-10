#!/usr/bin/env python3
"""Props data audit 12/9: completeness and freshness of the stored Odds API prop snapshots.

For each league x snapshot file x market x book: first / last game date, games quoted, share of the league's box-score games covered,
in-season months with box-score games but no quote (gaps), share of player lines that grade (box score found, stat mapped), and Pinnacle
two-way availability at the same snapshot (the close the CLV checks need).
Usage: python3 sharp/research/props_data_audit.py <data_root> > out.md   (data_root: derivs/*.jsonl.gz and box/*.jsonl.gz copied from data/)"""
import os, sys, json, glob, collections, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
from sharp.gzlines import _member_lines as lines
from sharp.props_test import nm, stat

BOOKS = ('pinnacle', 'fanduel', 'draftkings', 'williamhill_us', 'betmgm', 'betrivers', 'bovada', 'betonlineag', 'lowvig', 'circasports')
NICK = dict(pinnacle='PIN', fanduel='FD', draftkings='DK', williamhill_us='CZR', betmgm='MGM', betrivers='BR', bovada='BOV', betonlineag='BOL', lowvig='LV', circasports='CIR')


def stat_x(sp, mk, p):
    if sp == 'nhl' and mk == 'player_goal_scorer_anytime':
        v = p.get('forwards.goals', p.get('defenses.goals'))
        try: return float(v)
        except Exception: return None
    return stat(sp, mk, p)


def box_days(sp, root):
    p = os.path.join(root, 'box', f'{sp}.jsonl.gz'); M = collections.Counter(); B = {}; last = None
    if not os.path.exists(p): return M, B, None
    for l in lines(p):
        try: d = json.loads(l)
        except Exception: continue
        if not d.get('start') or not d.get('players'): continue
        day = d['start'][:10]; M[day[:7]] += 1; last = max(last or day, day)
        B.setdefault(day, []).append({nm(k): v for k, v in d['players'].items()})
    return M, B, last


def main():
    root = sys.argv[1]; out = []
    out.append('| League | File | Market | Games | First | Last | Box games covered | Gap months (box games, no quote) | Lines grade | PIN two-way | Books (games) |')
    out.append('|---|---|---|---|---|---|---|---|---|---|---|')
    summ = []
    for f in sorted(glob.glob(os.path.join(root, 'derivs', '*_props*.jsonl.gz'))):
        name = os.path.basename(f).replace('.jsonl.gz', ''); sp = name.split('_')[0]
        BM, BD, blast = box_days(sp, root)
        G = collections.defaultdict(set); BK = collections.defaultdict(collections.Counter); D = collections.defaultdict(list)
        PIN2 = collections.Counter(); TOT = collections.Counter(); GR = collections.Counter(); GT = collections.Counter(); snaps = []; months = collections.Counter()
        empty = 0
        for l in lines(f):
            try: d = json.loads(l)
            except Exception: continue
            day = d['start'][:10]; months[day[:7]] += 1
            if not d.get('bookmakers'): empty += 1; continue
            if d.get('snap'): snaps.append(d['snap'])
            boxes = BD.get(day, []) + BD.get((dt.date.fromisoformat(day) - dt.timedelta(days=1)).isoformat(), [])
            seen = collections.defaultdict(dict)
            for b in d['bookmakers']:
                for m in b['markets']:
                    G[m['key']].add(d['game_id']); BK[m['key']][b['key']] += 1; D[m['key']].append(day)
                    for o in m['outcomes']:
                        pl = nm(o.get('description'))
                        seen[(m['key'], pl)].setdefault(b['key'], set()).add((o['name'], o.get('point')))
            for (mk, pl), bb in seen.items():
                TOT[mk] += 1
                P = bb.get('pinnacle') or set()
                pts = {pt for (n, pt) in P}
                if any(('Over', pt) in P and ('Under', pt) in P for pt in pts) or (('Yes', None) in P): PIN2[mk] += 1
                if pl:
                    p = next((bx[pl] for bx in boxes if pl in bx), None)
                    GT[mk] += 1
                    if p is not None and stat_x(sp, mk, p) is not None: GR[mk] += 1
        for mk in sorted(G, key=lambda k: -len(G[k])):
            ds = sorted(D[mk]); first, last = ds[0], ds[-1]
            qm = {x[:7] for x in ds}
            gaps = sorted(m for m, n in BM.items() if n >= 20 and first[:7] <= m <= (blast or last)[:7] and m not in qm)
            cov = len(G[mk]) / max(1, sum(n for m, n in BM.items() if first[:7] <= m <= last[:7]))
            books = ' '.join(f"{NICK.get(b, b)} {n}" for b, n in BK[mk].most_common())
            gs = (f"{len(gaps)}: {gaps[0]}..{gaps[-1]}" if len(gaps) > 2 else ', '.join(gaps)) if gaps else '0'
            out.append(f"| {sp} | {name} | {mk} | {len(G[mk])} | {first} | {last} | {100 * cov:.0f}% | {gs} | {100 * GR[mk] / max(1, GT[mk]):.0f}% | {100 * PIN2[mk] / max(1, TOT[mk]):.0f}% | {books} |")
        summ.append(f"- {name}: {sum(months.values())} games ({empty} with no books), snapshots {min(snaps)[:10] if snaps else '-'} .. {max(snaps)[:16] if snaps else '-'}; box scores to {blast}")
    print('\n'.join(summ)); print(); print('\n'.join(out))


if __name__ == '__main__':
    main()
